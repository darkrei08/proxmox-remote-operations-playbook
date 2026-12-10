# Memory and swap policy (proposal)

Decisions for the node `pve.example` that are *not yet applied*. Each item carries its
baseline, the reason, and the exact rollback value. Live changes need their own
approved unit.

Baseline evidence is in [host-optimization-audit.md](host-optimization-audit.md).

## The problem in one paragraph

62 GiB of RAM, a 16 GiB swap device that is already 100% full at rest, `zswap`
configured but disabled, no `zram`, KSM off, and `overcommit_memory=1`. Kernel PSI
records 8.5e9 microseconds of full memory stalls since boot. The host has not OOM-killed
anything yet, but it is one agent burst away from doing so, and overcommit=1 means the
kernel decides the victim by `oom_score`, not the host.

## Proposed memory budget

| Owner | Proposal | Baseline today |
|---|---|---|
| Host (kernel, ZFS ARC cap with no pool, services, page cache reserve) | 6 GiB | ARC default `c_max` 65 GB, unmanaged |
| <truenas-vm> (TrueNAS, ARC + services) | 20 GiB fixed, no balloon | 17.4 GiB in its cgroup |
| <windows-vm> (Windows) | 8 GiB, balloon enabled | 6.7 GiB in its cgroup |
| Containers (10 guests) | sum of current configured values, reviewed per guest | 12 guests total |
| Pi/Herdr agent pool | 8 GiB | unbounded, 15+ processes observed |
| Reserve for bursts | remainder | none defined |

The sum must stay at or below 62 GiB with an explicit reserve. A budget that exactly
equals physical RAM is not a budget.

Counting rule: only guest cgroup `memory.current` values are summed. The `kvm` process
RSS and any nested QEMU process are the same pages seen at a different level, so they
are never added on top. A page has exactly one owner in this budget.

## Swap strategy: three options

| Option | Config | Strength | Cost |
|---|---|---|---|
| A. Disk swap only | current 16 GiB, `swappiness=10` | simplest, survives anything | high I/O latency once full (today) |
| B. Disk swap + bounded zswap | `zswap.enabled=1`, `zpool=zsmalloc`, `zswap.max_pool_percent=10`, `lz4`, same swap device | compresses the hot pages, cuts I/O | pool competes with guests for RAM |
| C. zram primary + small disk emergency | `zram` 8 GiB, priority 100; keep 4 GiB disk at priority 10, `swappiness=100` | fastest swap path | worst case it steals RAM from guests |

Recommendation to evaluate first: **B**, because `zswap` is already configured, it is
bounded, and it does not create a second memory pool that guests cannot see. C is the
better fit only if benchmarks show swap I/O is the dominant stall source.

### Never remove occupied swap

The 16 GiB swap device is 100% occupied. `swapoff` at that level faults every swapped
page back into RAM; with roughly 15 GiB available that is an OOM event, not a cleanup.
Any change that drops, shrinks or reconfigures the swap device (including zram/zswap
changes that unbind it) needs an explicit migration procedure:

1. Reduce the memory consumers first (stop or shrink guests and agents) and watch
   `SwapUsed` fall; `drop_caches` does not reclaim swap.
2. Confirm `SwapUsed` is below the target with a margin, and `MemAvailable` can hold it.
3. Make the change with an abort threshold, or reboot into the new configuration with
   guests shut down in a documented order.

Until then the current swap device stays as it is.

## Overcommit

| Parameter | Current | Proposal | Rollback |
|---|---|---|---|
| `vm.overcommit_memory` | 1 | 0 (heuristic) after the budget exists | `sysctl -w vm.overcommit_memory=1` |
| `vm.swappiness` | 10 | 10 for A/B; 100 for C only | `sysctl -w vm.swappiness=10` |
| `vm.min_free_kbytes` | 67584 | keep, re-evaluate after the budget | same value |

`overcommit_memory=0` makes an allocation that cannot plausibly be backed fail at
`malloc`, which is a controlled failure, instead of a later OOM kill. Do not change it
before the budget and the guest resizing exist, or a legitimate workload may start
failing allocations.

The three overcommit modes differ in kind, and only one is a guarantee:

- `0` is a heuristic: obviously impossible allocations are refused, but an accepted
  allocation is not promised to be backable.
- `1` accepts everything; failure moves to the OOM killer.
- `2` with `overcommit_ratio`/`CommitLimit` is strict accounting. It is the only mode
  that guarantees, and it can reject legitimate workloads (guest RAM plus agent heap).

So moving from `1` to `0` turns some overcommits into a clean `malloc` failure instead
of a later OOM kill; it is a middle ground, not a guarantee.

## KSM

KSM is off while `ksmtuned` runs, and 1.5M pages were shared in the past. Proposal:
measure `pages_sharing`, `pages_skipped` and the CPU cost over one quiet hour before
deciding. Do not enable it by default on a host whose CPU PSI is already under agent
load.

## What would make this policy wrong

- TrueNAS NFS latency rises when ARC is capped: then ARC gets more, agents less.
- Agent concurrency is inherently bursty beyond 8 GiB: then the admission gate in
  [agent-admission-control.md](agent-admission-control.md) is the release valve, not
  more RAM.
- `zswap` pool churn shows up as CPU time: prefer A over B.

## Verification

Every value above is checked by the H16 benchmark
([benchmark-plan.md](benchmark-plan.md)) before it is called an improvement.
