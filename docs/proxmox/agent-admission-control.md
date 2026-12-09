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
3. **Conservative default.** If a signal cannot be read, the policy falls back to a
   bounded limit (one new agent), never to unlimited and never to zero.
4. **Hysteresis.** A condition must clear for a while before admitting again; otherwise
   agents start and stop on every sample.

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
| **Stop** | `MemAvailable < 4 GiB`; or memory `full avg10 >= 10`; or swap in+out `>= 64 MiB` per 30 s; or thin pool `>= 95%` | admit nothing new |
| **Throttle** | `MemAvailable < 8 GiB`; or memory `some avg10 >= 25`; or I/O `some avg10 >= 25` | admit at most one agent at a time |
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

Using the audit snapshot (swap 100% full, memory full avg10 in the Stop range from the
historical PSI totals), the policy would have entered **Stop** immediately and then
**Throttle** as PSI decayed. That is the intended outcome: during the observed stall
window, new agents should have waited.

## Acceptance

- Deterministic unit tests for each state and the hysteresis transitions.
- A recorded log of one real Stop, one Throttle and one recovery on the host.
- No agent killed by the policy, ever.
- Cross-linked implementation ticket in the orchestration repository
  ([H07](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/27)).
