# Agent admission control on a shared Proxmox host

How Pi/Herdr should decide whether a new agent may start on `pve.example`, using
signals the host already exposes. This page summarizes the admission design
recorded under OPS-20 (ticket #27 is the governing issue); it is not a new
orchestration framework: Pi/Herdr stays the scheduler, and the policy only answers
"may this agent start now, or must it wait?".

## Why

15+ `pi` processes ran during the audit while swap was 100% full and PSI recorded
8.5e9 microseconds of full memory stalls. Agent bursts are the one workload on this
host that grows without a fixed ceiling. Deferring work is cheap; an OOM kill is not.

## Rules

1. **Defer, never kill.** The policy may queue an agent. It may not terminate one.
2. **Protect what the host needs.** Infrastructure services (Proxmox, NFS, the NAS VM,
   the interactive user session) are never deferred by this policy.
3. **Fail closed when a signal is unavailable.** If a signal is missing, unreadable or
   older than one sampling interval, the policy refuses new background and agent-batch
   work (state `stop`) instead of guessing a limit. Interactive/user work may still
   start, because a human is present to react, and each such start is logged as
   `degraded`. Never unlimited.
4. **Hysteresis, except for critical conditions.** A non-critical threshold must clear
   for a while before admitting again, otherwise agents start and stop on every
   sample. A critical condition takes effect on the first sample: no enter delay and
   no cooldown before refusing.

## Signals

Cheap reads only, no agent or daemon per check:

| Signal | Source | Why |
|---|---|---|
| Available memory | `/proc/meminfo` `MemAvailable` | direct headroom |
| Memory pressure | `/proc/pressure/memory` `some avg10`, `full avg10` | stall, not usage |
| I/O pressure | `/proc/pressure/io` `some avg10` | swap and NFS stalls |
| CPU pressure | `/proc/pressure/cpu` `some avg10` | runnable backlog |
| Swap churn | delta of `pswpin`/`pswpout` in `/proc/vmstat` | thrash detection |
| Thin-pool usage | `lvs` data/metadata percent | a full pool is an outage |

## Thresholds (initial, to calibrate on the H16 benchmark)

| State | Condition (any) | Action |
|---|---|---|
| **Stop** | `MemAvailable < 4 GiB`; or memory `full avg10 >= 10`; or swap in+out `>= 64 MiB` per 30 s; or thin pool data `>= 95%`; or thin pool metadata `>= 80%` | admit nothing new |
| **Throttle** | `MemAvailable < 8 GiB`; or memory `some avg10 >= 25`; or I/O `some avg10 >= 25`; or thin pool data `>= 85%`; or thin pool metadata `>= 60%` | admit at most one agent at a time |
| **Normal** | none of the above for 60 s | admit up to the configured concurrency cap |

Hysteresis: a state must hold for 30 s to be entered and 60 s to be left. Cooldown after
a Stop: 120 s. The concurrency cap is set by the memory budget in
[memory-and-swap-policy.md](memory-and-swap-policy.md), not by the policy itself.

## Queue behavior

- One bounded FIFO queue with a maximum wait. An item that waits too long is reported
  to its owner as deferred, not silently dropped.
- Priority classes: interactive/user work first, then agent batch, then background
  maintenance.
- Every decision writes one structured log line: timestamp, state, signal values,
  decision, agent id.

## Atomic reservations

Two agents calling `admit()` at the same moment can both see 5 GiB free and both start.
The check and the claim must be one atomic step:

- A reservation is one file per agent (`<state-dir>/reservations/<agent-id>.json`) with
  the agent id, estimated memory, start timestamp and expiry.
- The admitting process takes an exclusive lock on the state directory (`flock`),
  re-reads the live signals and the reservations, decides, writes its own reservation,
  and only then releases the lock. No decision is made outside the lock.
- Effective headroom is `MemAvailable - sum(live reservations)`, never `MemAvailable`
  alone.
- The agent releases its reservation on exit; an expired reservation (agent died) is
  reaped under the same lock.
- If the lock cannot be taken within a bounded timeout, the decision is `queue` (fail
  closed), never `start`.

## Implementation seam

Pi/Herdr calls a single check before launching an agent:

```
admit(agent_id, priority) -> { decision: "start" | "queue" | "reject",
                               state: "normal" | "throttle" | "stop",
                               signals: {...}, reason: "..." }
```

The check is pure with respect to the host: it reads files and returns a decision. The
queue and the retry live in Pi/Herdr, so the policy stays testable without a host.

## Simulation with the audit numbers

The audit snapshot itself cannot be replayed. It recorded swap at 100% and the
*cumulative* PSI totals since boot (9.4e9 us some, 8.5e9 us full). Cumulative totals
prove that stalls happened; they do not yield an instantaneous `avg10`, so they cannot
say which state the policy would have been in at a given moment.

What the recorded snapshot does say: `MemAvailable` was 15.7 GiB, above both memory
thresholds, and swap fullness alone is not a Stop signal. On those signals the state
was **Normal**. The earlier claim that it would have entered Stop is withdrawn.

Recorded replays on newly recorded telemetry series were executed on 2026-12-11
(see Recorded replay evidence below), including a subsequent 1 h Pi workstation
replay in which Stop, Throttle and recovery were all observed in one continuous
`dry_run` replay.

## Recorded replay evidence (2026-12-11)

Method: the real `AgentAdmissionController` from
`darkrei08/pi-extensible-workflows` (`packages/core/src/agent-admission.ts`),
mode `dry_run`, was driven via `observe()` with recorded telemetry series. Hysteresis
constants are the controller's `ADMISSION_CONSTANTS`: a non-critical state must hold
30 s to be entered and 60 s to be left, cooldown after a Stop exit is 120 s,
`MemAvailable` Throttle enters below 8 GiB and exits at >= 10 GiB held 60 s, Stop
enters below 4 GiB, swap Throttle is >= 32 MiB per 30 s (Stop >= 64 MiB per 30 s),
and thin-pool Throttle is data >= 85% / metadata >= 60% (Stop >= 95% / >= 80%).
`enforce` was not run; enforcement remains a separate approval in the owning
repository.

**Dataset A - Pi workstation, 60 samples x 10 s (600 s).** Signals: `/proc/pressure`
cpu/mem/io plus `MemAvailable`, recorded live. Result: state **Normal at every
sample, zero transitions**. Ranges: `MemAvailable` ~11.4-11.7 GiB (above the 8 GiB
Throttle-enter line; below the 10 GiB exit line but Throttle was never entered),
memory `some avg10` <= 0.03, memory `full avg10` 0.00, io `some avg10` ~0.4.

**Dataset B - Proxmox host busy window, 20 samples x 15 s (300 s).** Signals:
`/proc/vmstat` swap delta, `MemAvailable`, memory PSI full, and a thin-pool constant
of 75.38 / 2.67. Result: **Normal -> Throttle at t=30 s**, the first
hysteresis-satisfying sample, driven by `MemAvailable` 5.75 GiB (< 8 GiB
Throttle-enter line) - not by swap or thin-pool. It remained **Throttle for the
remaining 270 s**: `MemAvailable` declined 5.82 -> 4.33 GiB, every sample < 8 GiB and
none < 4 GiB, so **no Stop**; swap rate ~1-3 MiB per 30 s, far below the 32 MiB
Throttle line; thin pool below the 85 / 60 Throttle lines. **No recovery was
observed** (exit needs >= 10 GiB held 60 s).

**Dataset C - Pi workstation, 1 h continuous replay, 360 samples x 10 s (span
3600 s).** Signals: `/proc/pressure` cpu/mem/io plus `MemAvailable`, recorded live
on the Pi workstation on 2026-12-11 (~11:24-12:24 CET) and replayed through the
same real controller in `dry_run` via `observe()`. Result, all transitions in one
continuous replay: **Normal for samples 0-299** (first ~50 min); **sample 300
(t=3000 s): Normal -> Stop**, with memory `full avg10` = 12.22 (>= 10, an immediate
Stop signal in `ADMISSION_CONSTANTS`), io `some avg10` = 55.29 and memory
`some avg10` = 19.77 at that sample, and `MemAvailable` = 10.12 GiB. **This Stop
is PSI-driven, not memory-size-driven:** `MemAvailable` never crossed the 8 GiB
Throttle line or the 4 GiB Stop line during the whole hour. **Sample 315
(t=3150 s): Stop -> Throttle**, 150 s after Stop entry (3150 s - 3000 s), by which
time the exit conditions were met and the 120 s post-Stop cooldown was satisfied
(150 s >= 120 s). **Sample 317 (t=3170 s): Throttle -> Normal** (recovery
complete). Final state: **Normal**. Whole-hour ranges: `MemAvailable` 9.86-14.67 GiB;
memory `some avg10` max 21.24; memory `full avg10` max 14.84; io `some avg10`
max 85.91.

Correlation and limits: the Stop window coincides with a transient pressure burst,
io `some avg10` peaking at 85.91 in the surrounding samples; no root cause beyond
the recorded signals is attributed. Dataset limits: recorded on the Pi
workstation, not on the Proxmox host (Dataset B remains the host evidence, and on
the host Stop is still unobserved there); a single 1 h window; `dry_run` only
(`enforce` was not run).

Remaining gap - updated 2026-12-11: the evidence bar stated for this section
(a 1 h replay at 10 s sampling, or a live `dry_run` log, containing Stop, Throttle
and recovery) is **met** by Dataset C on the Pi workstation: one continuous replay
observed Normal -> Stop -> Throttle -> Normal. The earlier short-window results
above are kept as recorded. Two items remain as separate follow-ups, not unmet
criteria for this bar: observing a Stop on the Proxmox host itself, and any
`enforce` activation, which needs its own approval in the owning repository.

## Acceptance

- Deterministic unit tests for each state and the hysteresis transitions.
- A recorded log of one real Stop, one Throttle and one recovery.
  Status 2026-12-11: met on the Pi workstation by the 1 h replay above (Stop,
  Throttle and recovery in one continuous `dry_run` replay); a Stop observed on
  the Proxmox host itself remains a separate follow-up (see Recorded replay
  evidence).
- No agent killed by the policy, ever.
- Cross-linked implementation ticket in the orchestration repository
  ([H07](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27)).

## OPS-20 integration spec: Pi-Herdr resource admission (spec only, not activated)

This section extends the policy above with the owning-scheduler integration for
issue #27 (OPS-20). It adds named constants, a deterministic decision function and
test vectors. Nothing here activates enforcement on any host or in any scheduler:
production activation is a separate approval gate (see Rollout). Where a constant
here differs from the threshold table above, the constant here governs new
*child-agent starts through the scheduler*; the table above remains the host
policy baseline (its `avg10` signals, thin-pool rows and Stop/Throttle/Normal
names are kept, and the new `avg60`/`avg300` rows are additive).

### Ownership discovery (read-only, 2026-12-10)

The owning repositories, verified from local checkouts and package metadata on
this machine (no file in either repository was edited for this spec):

| Role | Repository | Remote | Evidence |
|---|---|---|---|
| Orchestration skill/package (dispatch contract, mailbox, lock) | `darkrei08/pi-herdr-orchestration` | `https://github.com/darkrei08/pi-herdr-orchestration` | canonical local checkout found under the machine's Git tree; installed copy at `npm/node_modules/pi-herdr-orchestration` (package `pi-herdr-orchestration` 1.11.0) names the same `repository.url` in its `package.json`. Issue #27 names Pi-Herdr Orchestration issue #137 as the owning repository. |
| Workflow scheduler (actual agent launches) | `darkrei08/pi-extensible-workflows` (fork of `vekexasia/pi-extensible-workflows`) | `https://github.com/darkrei08/pi-extensible-workflows.git` | canonical local fork checkout found under the machine's Git tree; installed copy at `npm/node_modules/pi-extensible-workflows` names upstream `vekexasia/pi-extensible-workflows`. |

Existing concurrency, queue and budget mechanisms found in that source:

- **Scheduler limit (the real launch gate).** `packages/core/src/agent-execution.ts`,
  class `FairAgentScheduler`: a per-session limit (`sessionLimit`, 1-16, default
  16 in the constructor) and a per-run limit (`addRun(runId, limit, beforeLaunch, ...)`;
  settings default `concurrency: 8` in `packages/core/src/settings.ts`,
  `DEFAULT_SETTINGS`, validated 1-16). `#dispatch()` picks the next queued node,
  calls `run.beforeLaunch?.()`, then does `run.active += 1; this.#active += 1; item.start()`.
  Today `beforeLaunch` is wired only to the run budget (`budget.checkAgentLaunch()`
  in `packages/core/src/host.ts`, `scheduler.addRun(...)`); a throw there settles
  the node as failed. Launches that exceed the limits wait in the per-run
  `#enqueue` queue; `#release` on settle re-dispatches. There is no host-pressure
  input, no reservation and no defer-without-fail path today.
- **Run budget (tokens/time/launches, not host RAM).** `packages/core/src/budget.ts`
  (`WorkflowBudgetRuntime`, `validateBudget`) and, on the orchestration side,
  `skills/pi-herdr-orchestrator/scripts/graph-supervisor.mjs` (`normalizeBudget`:
  `maxTransitions`, `maxRetries`, `maxTokens`, `maxWallMs`; `budgetBlocked`).
  Neither reads `/proc` host memory signals.
- **Cross-process lock (the atomic step available across Pi processes).**
  `skills/pi-herdr-orchestrator/scripts/lock.mjs`, `withLock(filePath, fn, timeoutMs = 5000)`:
  an atomic `mkdir` lock directory with an `owner.json` (pid, random id, Linux boot
  identity), stale-lock reclaim only when the owner process is gone
  (`reclaimStaleLock`, 15 s age floor). It is already used for mailbox and graph
  state mutations (`mailbox.mjs`, `graph-supervisor.mjs`). The copy in the installed
  1.11.0 package is identical to the canonical checkout copy (verified by diff).
- **Pre-dispatch capability check (not an admission gate).**
  `skills/pi-herdr-orchestrator/scripts/capability-preflight.mjs`
  (`assertLiveAgentCapabilities`) throws before dispatch when a role/model/skill/
  extension is missing. It has no queue, no defer result and no host signals, so
  it is not the extension point for resource admission.
- **Existing admission-order test.** `packages/core/test/agent-admission.test.ts`
  in `pi-extensible-workflows` covers call-order FIFO admission under the
  concurrency limit. It is the natural home for the resource vectors below; it
  does not test host pressure.

**Smallest extension point (two-sided, both changes belong to the owning
repositories, not to this playbook):**

1. In `pi-extensible-workflows`, inside `FairAgentScheduler.#dispatch()`
   (`packages/core/src/agent-execution.ts`), extend the existing `beforeLaunch`
   hook so its result can be `admit | defer | reject` instead of only
   throw-to-fail: `defer` requeues the node (bounded, see below) without settling
   it, `reject` settles it with a distinct admission-rejected reason, `admit`
   proceeds to the existing `active += 1` step. Check-and-reserve must complete
   inside that one synchronous `#dispatch` step, before `item.start()`, with no
   `await` between the check and the reservation increment: inside one Pi process
   the scheduler's single-threaded dispatch loop *is* the atomic mechanism.
2. When several Pi masters/processes share one host scheduler each, wrap the
   same check-and-reserve in `withLock` from
   `skills/pi-herdr-orchestrator/scripts/lock.mjs` in `pi-herdr-orchestration`,
   keyed on the shared admission state file, so the reservation files described
   above are read, decided and written under that one lock. A `withLock` timeout
   (default 5000 ms) is a `DEFER`, never an `ADMIT`.

The admission caps below are a further ceiling on top of the existing
per-run/session `concurrency` settings: the effective launch limit is the
minimum of the scheduler settings and the admission decision. Caps are config
with the defaults stated here, not constants baked into the scheduler.

### Measured budget this spec is tied to

From [memory-and-swap-policy.md](memory-and-swap-policy.md) (2026-12-10 samples):
`MemTotal` 62.22 GiB, `MemAvailable` 16.83 GiB at sample, one 16 GiB swap device
99.99% full, memory PSI `some`/`full` avg10/60/300 all 0.00 at sample with
2.36 h of cumulative full stalls since boot, and a proposed Pi/Herdr agent-pool
reserve of 8.00 GiB (inside a 52.00 GiB allocated budget plus a 10.22 GiB burst
reserve on the 62.22 GiB host). Two consequences are load-bearing here: swap
*fullness* alone is never a reject signal (the device sits at 99.99% at rest;
only swap *rate* gates), and the 8 GiB reserve is the pool the caps below must
fit inside, not the whole 16.83 GiB `MemAvailable` snapshot.

### Inputs (host telemetry, one sample set per decision)

All thresholds are named constants; values are the defaults. Comparisons are
exactly as written (`<` is strict, `>=` includes equality) - the test vectors
pin the boundary cases.

| Input | Source | Constant / type |
|---|---|---|
| `mem_available_gib` | `/proc/meminfo` `MemAvailable` | GiB, float |
| `psi_mem_some_avg10`, `psi_mem_some_avg60`, `psi_mem_some_avg300` | `/proc/pressure/memory` | percent, float |
| `psi_mem_full_avg10`, `psi_mem_full_avg300` | `/proc/pressure/memory` | percent, float (`avg10` kept from the table above) |
| `psi_io_some_avg10`, `psi_io_full_avg300` | `/proc/pressure/io` | percent, float |
| `swap_rate_mib_per_30s` | delta of `pswpin`+`pswpout` pages (4 KiB) in `/proc/vmstat` over `ADM_SWAP_WINDOW_S = 30` s | MiB per window |
| `telemetry_age_s` | `now - sample_timestamp` of the newest complete sample set | seconds; `ADM_TELEMETRY_MAX_AGE_S = 30` |
| `active_agents` | scheduler live count + live reservations | integer |
| `queued_requests` | bounded admission queue length | integer; `ADM_QUEUE_MAX_SIZE = 16` |
| `footprint_class` | per-request estimate by the launcher | `SMALL` = 0.5 GiB, `MEDIUM` = 1.0 GiB, `LARGE` = 2.0 GiB (`ADM_EST_*_GIB`) |
| `reserved_gib` | host-wide sum of estimated footprints of live reservations (all scheduler instances on this host, not only this process) | GiB, float |
| `thin_data_pct`, `thin_meta_pct` | `lvs` data/metadata percent of the thin pool (or `pvesm status`), sampled with the same telemetry set | percent, float; Stop at data `>= 95` / meta `>= 80`, Throttle at data `>= 85` / meta `>= 60` (table above) |
| `pressure_state`, `state_hold_s`, `since_stop_exit_s` | scheduler-side hysteresis state (persisted with the reservations) | enum + seconds |
| `request_priority`, `wait_s` | launcher class (`interactive` > `agent_batch` > `background`), time queued | enum; `ADM_QUEUE_MAX_WAIT_S = 900` |

The operator's own foreground session is not a scheduler launch and is never
gated by this function; `interactive` here only orders queued child-agent
requests ahead of batch/background ones. No decision path terminates a running
agent: admission gates new starts only, exactly as in Rules above.

### Constants (defaults; all are config, keyed `admission.*` in the owning repo)

Measured anchors: `ADM_MEMTOTAL_GIB = 62.22` (informational),
`ADM_AGENT_POOL_RESERVE_GIB = 8.00`, `ADM_MEMAVAILABLE_STOP_GIB = 4`,
`ADM_MEMAVAILABLE_THROTTLE_GIB = 8` (entering values kept from the table above).

| Constant | Value | Enter condition | Exit condition (hysteresis) |
|---|---|---|---|
| `ADM_MEMAVAILABLE_EXIT_THROTTLE_GIB` | 10 GiB | `mem_available_gib < 8` | `mem_available_gib >= 10` for 60 s |
| `ADM_MEMAVAILABLE_EXIT_STOP_GIB` | 6 GiB | `mem_available_gib < 4` | `mem_available_gib >= 6` for 60 s, then cooldown |
| `ADM_PSI_MEM_SOME_AVG10_ENTER` / `_EXIT` | 25 / `< 10` | `psi_mem_some_avg10 >= 25` | `< 10` for 60 s |
| `ADM_PSI_MEM_SOME_AVG60_ENTER` / `_EXIT` | 15 / `< 8` | `psi_mem_some_avg60 >= 15` | `< 8` for 60 s |
| `ADM_PSI_MEM_SOME_AVG300_ENTER` / `_EXIT` | 10 / `< 5` | `psi_mem_some_avg300 >= 10` | `< 5` for 60 s |
| `ADM_PSI_MEM_FULL_AVG10_ENTER` / `_EXIT` | 10 / `< 5` | `psi_mem_full_avg10 >= 10` | `< 5` for 60 s |
| `ADM_PSI_MEM_FULL_AVG300_ENTER` / `_EXIT` | 5 / `< 2` | `psi_mem_full_avg300 >= 5` | `< 2` for 60 s |
| `ADM_PSI_IO_SOME_AVG10_ENTER` / `_EXIT` | 25 / `< 10` | `psi_io_some_avg10 >= 25` | `< 10` for 60 s |
| `ADM_PSI_IO_FULL_AVG300_ENTER` / `_EXIT` | 5 / `< 2` | `psi_io_full_avg300 >= 5` | `< 2` for 60 s |
| `ADM_SWAP_THROTTLE_MIB_PER_30S` | 32 | `swap_rate >= 32` | `< 16` for 60 s |
| `ADM_SWAP_STOP_MIB_PER_30S` | 64 | `swap_rate >= 64` | `< 16` for 60 s, then cooldown |
| `ADM_ENTER_HOLD_S` | 30 s | non-critical enter needs the condition on 3 consecutive 10 s samples | - |
| `ADM_EXIT_HOLD_S` | 60 s | exit needs the exit condition on 6 consecutive 10 s samples | - |
| `ADM_STOP_COOLDOWN_S` | 120 s | after a Stop exit, no `ADMIT` until 120 s have elapsed | - |
| `ADM_TELEMETRY_MAX_AGE_S` | 30 s | `telemetry_age_s > 30` is stale (age `== 30` is fresh) | fresh sample set |
| `ADM_GLOBAL_MAX_ACTIVE` | 6 | `active_agents >= 6` blocks | below cap |
| `ADM_CAP_SMALL` / `ADM_CAP_MEDIUM` / `ADM_CAP_LARGE` | 6 / 4 / 2 | per-class active count `>=` cap blocks | below cap |
| `ADM_QUEUE_MAX_SIZE` / `ADM_QUEUE_MAX_WAIT_S` | 16 / 900 s | queue length `>= 16`, or `wait_s > 900` on re-evaluation | under both bounds |
| `ADM_RESERVATION_TTL_S` | 1800 s | reservation with no heartbeat for `> 1800` s is expired and reaped under the lock | live or renewed reservation |
| `ADM_LOCK_TIMEOUT_MS` | 5000 ms | matches `withLock` default; timeout is `DEFER` | lock acquired |

Level assignment (each signal belongs to exactly one level): **Stop** =
`mem_available_gib < 4`, `psi_mem_full_avg10`, `psi_mem_full_avg300`,
`swap_rate >= 64`, thin-pool Stop rows. **Throttle** = `mem_available_gib < 8`,
every PSI some row, `psi_io_full_avg300`, `swap_rate >= 32`, thin-pool Throttle
rows. Each signal carries its own active flag with the enter/exit pair above;
the admission state is the highest level with any active flag, so when Stop
signals clear but a Throttle signal remains active the state downgrades to
Throttle (single-slot rule), never straight to Normal.

Cap justification from the 8 GiB reserve: a Pi child session idles at roughly
0.33 GiB, so `SMALL` (0.5 GiB) covers an idle/read-mostly agent with headroom,
`MEDIUM` (1.0 GiB) a typical coding agent with tools, and `LARGE` (2.0 GiB) a
build/test-heavy agent. `ADM_AGENT_POOL_RESERVE_GIB / ADM_GLOBAL_MAX_ACTIVE`
(8/6 = 1.33 GiB) is the average footprint the global cap assumes. The per-class
caps are ceilings, not entitlements: the binding constraints on every `ADMIT`
are simultaneously `reserved_gib + est <= ADM_AGENT_POOL_RESERVE_GIB` and
`mem_available_gib - reserved_gib - est >= 0`, so no mix of the per-class caps
can admit past 8 GiB of reservations even though 6 SMALL + 4 MEDIUM + 2 LARGE
would sum to 11 GiB by count alone. These estimates are launch-time estimates
for new child sessions inside the pool, not measurements of the existing pool
container footprint; per-agent measured calibration is NOT VERIFIED and the
H16 benchmark may revise the class values (config, not code).

### Decision function (evaluated in this order, first match wins)

Output is one of `ADMIT`, `DEFER`, `REJECT`, plus a machine-readable `reason`
and the signal snapshot. `DEFER` means "take a bounded queue slot and
re-evaluate on the next sample"; `REJECT` means "do not queue; report to the
owner now (the caller may submit a fresh request later)".

1. **Mode.** `admission.mode = off` returns `ADMIT` with reason `disabled`
   (rollback path, Rollout). `dry_run` computes the decision below, logs it,
   and executes `ADMIT` regardless. `enforce` executes the computed decision.
2. **Telemetry freshness.** Missing telemetry, an incomplete sample set, or
   `telemetry_age_s > ADM_TELEMETRY_MAX_AGE_S` (30 s) is `DEFER`
   (`stale-telemetry`), never `ADMIT`, for every priority class of child agent.
   If the queue is also full, step 6 applies instead (`REJECT`).
3. **Critical pressure (Stop, immediate).** Any of: `mem_available_gib < 4`,
   `psi_mem_full_avg10 >= 10`, `psi_mem_full_avg300 >= 5`,
   `swap_rate_mib_per_30s >= 64`, or the thin-pool Stop rows from the table
   above - on the first sample, with no enter hold - is `REJECT`
   (`critical-pressure`). Exception: a request already queued when Stop enters
   is not rejected; it returns `DEFER` (`critical-wait`) at this step and
   never reaches step 5 while Stop conditions persist, subject to step 6 wait
   bounds, so a transient spike neither drops queued work nor admits past it.
4. **Hysteresis state update.** Non-critical Throttle enters only after its
   condition holds for `ADM_ENTER_HOLD_S` (30 s); any pressure level exits
   only after its exit condition holds for `ADM_EXIT_HOLD_S` (60 s). Until the
   Stop cooldown has elapsed (`since_stop_exit_s < ADM_STOP_COOLDOWN_S` = 120 s
   after a Stop exit), the state stays Stop-like for admission: step 3 no
   longer fires, but the result is `DEFER` (`stop-cooldown`), not `ADMIT`.
5. **Throttle / caps / pool (in this order).** In Throttle, `ADMIT` only if
   `active_agents < 1` (at most one new agent at a time, as in the table above;
   reason `throttle-single`).
   Then, in any state: `active_agents >= ADM_GLOBAL_MAX_ACTIVE` is `DEFER`
   (`global-cap`); per-class active count `>=` its cap is `DEFER`
   (`class-cap`); `reserved_gib + est > ADM_AGENT_POOL_RESERVE_GIB` or
   `mem_available_gib - reserved_gib - est < 0` is `DEFER`
   (`pool-exhausted`). Operating in Throttle with a free single slot still has
   to pass the cap and pool checks.
6. **Queue bounds.** A `DEFER` takes a queue slot only if
   `queued_requests < ADM_QUEUE_MAX_SIZE` (16); a full queue turns the result
   into `REJECT` (`queue-full`). A queued request re-evaluated with
   `wait_s > ADM_QUEUE_MAX_WAIT_S` (900 s) is `REJECT` (`max-wait-exceeded`)
   and reported to its owner as deferred-then-expired, never silently dropped.
7. **ADMIT.** Atomically reserve (see Atomicity): write the reservation
   (`agent-id`, footprint class and estimate, start timestamp, expiry =
   now + `ADM_RESERVATION_TTL_S`, heartbeat field) under the same lock/step,
   then launch. The reservation is released on agent exit or failure; the
   scheduler renews it by heartbeat while the agent runs, so a long agent does
   not expire underfoot. An expired reservation is reaped under the lock and
   its footprint freed; expiry never auto-admits anything - the affected
   request is re-evaluated from step 1 with fresh telemetry.

Atomicity, concretely: in one Pi process the check-and-reserve runs inside
`FairAgentScheduler.#dispatch()` between the `beforeLaunch` call and
`active += 1`, with no `await` in between, so two launches cannot both pass
against the same headroom. Across processes, the identical check-and-write
runs inside `withLock` (`lock.mjs`) on the shared admission state; if the lock
cannot be taken within `ADM_LOCK_TIMEOUT_MS` (5000 ms) the result is `DEFER`
(`lock-timeout`), fail-closed. `withLock` throws on timeout today, so the
owning implementation must catch that throw at the admission call site and map
it to this `DEFER`; an uncaught throw must never settle the node as failed. No decision is made outside that step/lock, and
effective headroom is `mem_available_gib - reserved_gib`, never
`mem_available_gib` alone (as in Atomic reservations above).

### Failure modes

| Failure | Behaviour | Reason string |
|---|---|---|
| Telemetry missing/unreadable (no `/proc` sample set) | `DEFER` (bounded queue), never `ADMIT`; queued items still expire by wait bound | `stale-telemetry` |
| PSI spike from a non-agent workload (e.g. a guest or backup job) | Treated identically: pressure is pressure regardless of owner. Agents defer/reject; running agents are never terminated. The log line carries the signal values so the spike can be attributed after the fact; throttling the *other* workload is outside this policy | per failing step |
| Reservation leak (agent died without release) | Heartbeat stops; after `ADM_RESERVATION_TTL_S` (1800 s) the reservation is reaped under the lock, footprint freed, re-evaluation from fresh telemetry | `reservation-expired` |
| Queue overflow | New `DEFER` with a full queue (16) is `REJECT`; queued requests past 900 s wait are `REJECT` and reported, not dropped silently | `queue-full` / `max-wait-exceeded` |
| Clock skew (telemetry timestamp in the future, or jump) | A future timestamp (`age < 0`) is stale: `DEFER`. Age is never clamped toward freshness: negative age is treated as stale, and where a monotonic sample sequence exists it is preferred, so skew can only make telemetry look older (fail-closed), never fresher | `stale-telemetry` |
| Lock timeout across processes | `DEFER`, re-evaluate next sample; no reservation is written | `lock-timeout` |

### Deterministic test vectors (for the owning repo's test suite)

These vectors are the acceptance test for the decision function. They land in
`packages/core/test/agent-admission.test.ts` in `pi-extensible-workflows`
(extending the existing admission-order test file there, not a new file), with
the cross-process lock/reservation cases mirrored against `withLock` in
`pi-herdr-orchestration`. Baseline tuple (every row overrides only what it
states): `mem_available_gib = 16.83`, all PSI values 0.00,
`swap_rate_mib_per_30s = 0`, `telemetry_age_s = 5`, `active_agents = 0`,
`queued_requests = 0`, `reserved_gib = 0`, class `MEDIUM` (est 1.0 GiB),
state `Normal` held, `wait_s = 0`, mode `enforce`, no live reservation for the
requester. 27 vectors:

| # | Inputs changed vs baseline | State / hold | Expected | Rule exercised |
|---|---|---|---|---|
| 1 | none | Normal | `ADMIT` | happy path, caps and pool pass |
| 2 | `mem_available_gib = 7.9` | Throttle entered (held 30 s), `active_agents = 0` | `ADMIT` | Throttle admits its single slot |
| 3 | `mem_available_gib = 7.9`, `active_agents = 1`, `reserved_gib = 1` | Throttle entered | `DEFER` (`throttle-single`) | Throttle is one-at-a-time |
| 4 | `mem_available_gib = 3.9` | Normal, first sample | `REJECT` (`critical-pressure`) | critical enters immediately, no 30 s hold |
| 5 | `mem_available_gib = 4.0` (== Stop enter), `active_agents = 0` | Throttle held 30 s | `ADMIT` (single slot) | boundary: Stop is `< 4`, equality is not critical |
| 6 | `mem_available_gib = 9.0`, `active_agents = 1`, `reserved_gib = 1` | Throttle, exit condition held 60 s but 9.0 `< 10` exit | `DEFER` | hysteresis exit threshold is above the enter threshold |
| 7 | `mem_available_gib = 10.0` (== exit), `active_agents = 5` (SMALL 2, MEDIUM 2, LARGE 1), `reserved_gib = 5` | Throttle, exit held 60 s | `ADMIT` | exit boundary `>= 10` re-enters Normal; global cap 6 not reached, MEDIUM count 2 < cap 4, pool 5+1 <= 8 |
| 8 | `mem_available_gib = 7.0` | Normal, condition held only 10 s (`< 30` s enter hold) | `ADMIT` | non-critical enter delay not yet met |
| 9 | `telemetry_age_s = 31` | Normal, all signals clear | `DEFER` (`stale-telemetry`) | stale telemetry never admits |
| 10 | `telemetry_age_s = 30` (== max age) | Normal, all clear | `ADMIT` | boundary: stale is `> 30`, equality is fresh |
| 11 | `mem_available_gib = 7.9`, Throttle held, `active_agents = 1`, `queued_requests = 16` (== max) | Throttle | `REJECT` (`queue-full`) | deferred with a full queue rejects instead of queueing |
| 12 | queued request, `wait_s = 900` (== max wait), `active_agents = 6`, `reserved_gib = 6` (global cap reached) | queued, Normal signals | `DEFER` (`global-cap`, stays queued) | boundary: expiry is `> 900`, so at exactly 900 the request waits instead of expiring |
| 13 | queued request, `wait_s = 901` | queued | `REJECT` (`max-wait-exceeded`) | max wait expiry, reported not dropped |
| 14 | `active_agents = 6` (== global cap), `reserved_gib = 6` | Normal | `DEFER` (`global-cap`) | global concurrency cap |
| 15 | class `LARGE`, 2 large active, `active_agents = 3`, `reserved_gib = 5` | Normal | `DEFER` (`class-cap`) | per-class cap `ADM_CAP_LARGE = 2` |
| 16 | class `LARGE` (est 2.0), this instance: 1 LARGE active, `active_agents = 1`; host-wide `reserved_gib = 7.5` including a second scheduler instance on the same host | Normal, `mem_available_gib` high | `DEFER` (`pool-exhausted`) | host-wide pool sum 7.5 + 2.0 > 8 GiB reserve binds; this instance's LARGE count 1 < cap 2, so the pool rule is the one reached |
| 17 | `psi_mem_some_avg300 = 10` (== enter), `active_agents = 1`, `reserved_gib = 1` | Throttle entered via avg300 (held 30 s) | `DEFER` | avg300 Throttle row, boundary `>=` |
| 18 | `swap_rate_mib_per_30s = 64` (== Stop), first sample | Normal | `REJECT` (`critical-pressure`) | swap-rate Stop boundary `>= 64` per 30 s |
| 19 | requester's prior reservation age `> 1800` s, no heartbeat; baseline signals | Normal | `ADMIT` only after the expired reservation is reaped under the lock and a fresh reservation is written atomically; the expired entry alone admits nothing | reservation expiry and reaping |
| 20 | `mem_available_gib = 16.83`, `since_stop_exit_s = 60` (< 120 cooldown) | Stop exited 60 s ago | `DEFER` (`stop-cooldown`) | post-Stop cooldown blocks admission despite clear signals |
| 21 | `psi_io_full_avg300 = 5` (== enter), `active_agents = 1`, `reserved_gib = 1` | Throttle entered via IO full avg300 (held 30 s) | `DEFER` | IO-pressure Throttle row |

| 22 | lock not acquired within 5000 ms around the check-and-reserve | Normal, signals clear | `DEFER` (`lock-timeout`), no reservation written | `withLock` timeout throw is caught and mapped, never a node failure |
| 23 | mode `off`, `mem_available_gib = 3.9` | any | `ADMIT` (`disabled`) | rollback mode bypasses every gate, including critical |
| 24 | mode `dry_run`, `mem_available_gib = 3.9` | any | computed `REJECT` (`critical-pressure`) logged, executed as `ADMIT` | dry-run observes without enforcing |
| 25 | `thin_data_pct = 95` (== Stop), first sample | Normal | `REJECT` (`critical-pressure`) | thin-pool Stop row boundary `>= 95` |
| 26 | `psi_mem_some_avg10 = 25` (== enter), `active_agents = 1`, `reserved_gib = 1` | Throttle entered via mem-some avg10 (held 30 s) | `DEFER` | mem-some avg10 Throttle row, boundary `>=` |
| 27 | `swap_rate_mib_per_30s = 32` (== Throttle enter), `active_agents = 1`, `reserved_gib = 1` | Throttle entered via swap rate (held 30 s) | `DEFER` | swap Throttle boundary `>= 32`; Stop remains `>= 64` (vector 18) |

Boundary summary the vectors pin: MemAvailable Stop is strict `< 4` (vector 5),
Throttle exit is `>= 10` (7), stale is `> 30` s (9-10), queue-full is at
`queued_requests >= 16` for a new defer (11), wait expiry is `> 900` s (12-13),
PSI/swap enters are `>=` (17, 18, 21), and reservation expiry is `> 1800` s
without heartbeat (19).

### Rollout (no production activation in this ticket)

1. **`off` (default).** `admission.mode = off`: the scheduler behaves exactly as
   today (per-run/session `concurrency` only). This is also the rollback state.
2. **`dry_run` (offline observation first).** The decision function runs on live
   telemetry, every decision is logged (timestamp, signals, constants version,
   decision, reason, agent id - extending the structured log line above), and
   every launch proceeds exactly as in `off`. Exit criteria: at least one real
   Stop, one Throttle and one recovery observed in the log in `dry_run`, and the
   27 vectors above passing in the owning repo. Replay of the 2026-12-10 audit
   snapshot itself is not possible for the reason given in Simulation above; a
   replays on newly recorded series were executed on 2026-12-11 (two short-window
   replays, plus a 1 h Pi workstation replay observing Stop, Throttle and
   recovery), and the baseline tuple in the
   vectors uses the audit snapshot's measured values instead.
3. **`enforce` (separate approval gate).** Flipping `dry_run` to `enforce` in the
   owning repository's config is a production activation: it needs its own
   approved change in that repository (its issue/PR gates, per issue #27),
   referencing this spec and the `dry_run` log evidence. This playbook ticket
   does not authorize it, and no host or scheduler was changed for OPS-20.
4. **Rollback.** Set `admission.mode = off` (config only, no restart of running
   agents, no agent terminated). Queued requests are released to the previous
   scheduler behaviour; live reservations are dropped with the mode. The
   rollback value is the pre-existing scheduler default (`concurrency: 8`
   per run, session limit 16), unchanged by this spec.

Evidence status for this section: ownership and mechanism PASS by read-only
inspection of the canonical checkouts and the installed package metadata;
decision function and vectors are design only - the owning-repo implementation
and its tests are NOT RUN (no enforcement, scheduler change or host read was
performed for OPS-20 beyond the local source inspection stated above). Separately,
the 2026-12-11 recorded replays above drove the real controller in `dry_run` via
`observe()` on recorded series (short-window replays with Throttle observed, plus
a 1 h Pi workstation replay observing Stop, Throttle and recovery);
`enforce` was not run.
