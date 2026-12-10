# Agent admission control on a shared Proxmox host

How Pi/Herdr should decide whether a new agent may start on `pve.example`, using
signals the host already exposes. This is a policy specification, not a new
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

The audit snapshot cannot be replayed. It recorded swap at 100% and the *cumulative*
PSI totals since boot (9.4e9 us some, 8.5e9 us full). Cumulative totals prove that
stalls happened; they do not yield an instantaneous `avg10`, so they cannot say which
state the policy would have been in at a given moment.

What the recorded snapshot does say: `MemAvailable` was 15.7 GiB, above both memory
thresholds, and swap fullness alone is not a Stop signal. On those signals the state
was **Normal**. The earlier claim that it would have entered Stop is withdrawn.

To settle it, sample the signals once per 10 s for an hour and replay them (H07).

## Acceptance

- Deterministic unit tests for each state and the hysteresis transitions.
- A recorded log of one real Stop, one Throttle and one recovery on the host.
- No agent killed by the policy, ever.
- Cross-linked implementation ticket in the orchestration repository
  ([H07](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27)).
