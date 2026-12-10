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

> Historical proposal (pre-2026-12-10), kept for traceability. The current
> recommendation is the dated section below: evaluate guest right-sizing first,
> then bounded zswap at a 5% pool cap with the verified `lzo` compressor; this
> kernel has no `zpool` parameter. Where this table and the dated section
> differ, the dated section wins.

| Option | Config | Strength | Cost |
|---|---|---|---|
| A. Disk swap only | current 16 GiB, `swappiness=10` | simplest, survives anything | high I/O latency once full (today) |
| B. Disk swap + bounded zswap | `zswap.enabled=1`, `zpool=zsmalloc`, `zswap.max_pool_percent=10`, `lz4`, same swap device | compresses the hot pages, cuts I/O | pool competes with guests for RAM |
| C. zram primary + small disk emergency | `zram` 8 GiB, priority 100; keep 4 GiB disk at priority 10, `swappiness=100` | fastest swap path | worst case it steals RAM from guests |

Historical recommendation (superseded by the dated section): evaluate **B** first.
The current order is D (right-sizing), then B at a 5% cap, then C only if benchmarks
show disk swap-in latency dominates.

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

## Dated measurements, capacity budget and swap design (OPS-18/19, 2026-12-10)

Design only. Nothing in this section was applied on the host: no `sysctl` write, no
`swapoff`, no guest resize, no cache drop. Measurements are read-only single samples
unless a repeated read is stated. Guests are referred to by role/class and size only.
The governing decisions are tracked in GitHub issues #22, #23 and #24; this section is
the evidence and policy record for them, not a separate spec.

### Fresh measurements, 2026-12-10 16:14-16:16 +01:00

Method: one read-only SSH session per batch. Kernel `7.0.14-30-pve`, 16 CPUs, uptime
14 days 23 h at first sample. All GiB values are single samples at the stated time.

| Field (`/proc/meminfo` unless noted) | Value at 16:14:36 +01:00 | Notes |
|---|---|---|
| `MemTotal` | 62.22 GiB (65,245,112 kB) | physical RAM |
| `MemAvailable` | 16.83 GiB | 16.69 GiB again at 16:15:30; already reflects resident and reclaimable cache |
| `MemFree` | 2.82 GiB | small free list is normal under cache pressure |
| `AnonPages` | 40.18 GiB | anonymous (non-file) memory in RAM |
| `Cached` | 10.69 GiB | page cache, largely reclaimable |
| `Buffers` | 1.40 GiB | |
| `Shmem` | 0.82 GiB | shared memory / tmpfs in RAM |
| `Slab` | 5.04 GiB (`SReclaimable` 3.41 GiB) | kernel slab; the reclaimable part is not a guest budget line |
| `SwapTotal` / `SwapFree` | 16.00 GiB / 2.2 MiB | used 15.998 GiB = 99.99% of one 16 GiB swap partition, priority -1 |
| `Committed_AS` | 124.29 GiB (124.70 GiB at 16:15:30) | far above RAM; mode 1 does not enforce `CommitLimit` |
| `CommitLimit` | 47.11 GiB | informational only while `overcommit_memory=1` |
| `SwapCached` | 0.24 GiB (16:16:09) | |
| Host ZFS ARC (`arcstats`, single read) | `c_max` 61.22 GiB, `c_min` 1.94 GiB, `size` ~48 KiB | ceiling is unmanaged but no host pool usage showed at this sample; this is host ARC, not the ARC inside the NAS VM |

Swap churn, measured on the host: `/proc/vmstat` `pswpin`/`pswpout` read at 16:14:36
and again at 16:14:46 +01:00 inside one SSH command with a 10 second host-side interval.
`pswpin` rose by 3 pages (12 KiB) and `pswpout` did not change: 0.3 pages/s in, 0 out,
for that single 10 second window. A later read at 16:15:30 showed `pswpin` up a further
20 pages over about 44 seconds. Treat both as single short samples, not a rate profile.

Pressure (`/proc/pressure`, 16:14:36 +01:00 unless noted):

| Signal | avg10 / avg60 / avg300 | Cumulative total since boot |
|---|---|---|
| Memory `some` | 0.00 / 0.00 / 0.00 | 9,455,191,698 us = 2.63 h over 14d23h uptime |
| Memory `full` | 0.00 / 0.00 / 0.00 | 8,505,036,408 us = 2.36 h |
| IO `some` | 0.08 / 0.02 / 0.00 | 8,017,852,455 us |
| IO `full` | 0.00 / 0.00 / 0.00 | 6,544,824,506 us |
| CPU `some` (16:15:25) | 2.19 / 2.53 / 2.54 | 27,887,426,606 us |

Load average at 16:14:36 was 8.42 / 7.51 / 7.77 on 16 CPUs. Current memory PSI is 0.00
while the cumulative totals show the host has spent 2.36 h in full memory stalls since
boot: historical evidence of past saturation, not a stall at sample time.

Kernel/sysctl state (read-only):

| Parameter | Live value | File value where read |
|---|---|---|
| `vm.swappiness` | 10 | `99-swap.conf`: `vm.swappiness = 10`, `vm.vfs_cache_pressure = 100`; `99-memory.conf` also sets `vm.swappiness = 10`, `vm.dirty_ratio = 15`, `vm.dirty_background_ratio = 5`, `vm.max_map_count = 262144`, `vm.compaction_proactiveness = 20` |
| `vm.vfs_cache_pressure` | 100 | as above |
| `vm.overcommit_memory` | 1 | no file value quoted beyond the two files above |
| `vm.overcommit_ratio` | 50 | inactive in mode 1 |
| `vm.min_free_kbytes` | 67584 | keep per the table above |

zswap, zram, KSM, tmpfs (read-only, 16:14-16:16 +01:00):

| Mechanism | Observed state |
|---|---|
| zswap sysfs | `enabled=N`, `compressor=lzo`, `max_pool_percent=20`, `accept_threshold_percent=90`, `shrinker_enabled=Y`. There is no `zpool` parameter on this kernel (parameters directory listed in full), so the `zpool=zsmalloc` cell in Option B above is superseded: do not send that parameter on kernel 7.0.x. |
| zswap kernel build | `CONFIG_ZSWAP=y`, `CONFIG_ZSMALLOC=y`, default-on not set, default compressor `lzo`; no `zbud`/`z3fold` config lines present. `Zswap: 0 kB` / `Zswapped: 0 kB` in meminfo. Kernel cmdline carries no `zswap.*` entries. |
| zram | `CONFIG_ZRAM=m` and the `zram.ko` module file exists, but the module is not loaded: no `/dev/zram*`, no loaded module, no `systemd-zram-setup` service files at the standard paths. `zramctl` is installed and reported no devices. LZ4/ZSTD crypto module files are present on disk; zswap compressor availability beyond the current `lzo` value is NOT VERIFIED. |
| KSM | `run=0` (off), `pages_shared=349897`, `pages_sharing=2100315` at 16:14:36. Counts only; no byte interpretation is claimed from these two counters alone. |
| tmpfs | `/dev/shm` 32G total, 46M used (1%); `/run` 6.3G total, 9.2M used (1%) |

### Guests: configured vs resident, by class (single samples, 16:15:10-16:16:09 +01:00)

Running guests only: 2 VMs and 11 containers. Configured memory is the cgroup/VM
ceiling. Resident is cgroup `memory.current` (VMs cross-checked against `qm status
--verbose` `memhost`); swapped is `memory.swap.current`. Resident and swapped were
read about a minute apart, so resident+swapped is a demand estimate, not one snapshot.
`memory.peak` is a since-boot cgroup peak, not a simultaneous sum.

| Class | Running | Configured total | Resident (cgroup current) | Swapped (swap.current) | Notes |
|---|---:|---:|---:|---:|---|
| NAS VM | 1 | 23.44 GiB (24000 MiB) | 14.42 GiB (`memhost` 14.41 GiB) | 1.93 GiB | balloon disabled (`balloon: 0`); cgroup peak 23.27 GiB |
| Windows VM | 1 | 8.00 GiB (8192 MiB) | 6.69 GiB (`memhost` 6.69 GiB) | 0.69 GiB | balloon enabled, actual 8 GiB, guest free 4.69 GiB at sample; cgroup peak 8.14 GiB |
| Containers, <=512 MiB each | 3 | 1.50 GiB | 0.22 GiB | 0.04 GiB | |
| Containers, 1 GiB each | 1 | 1.00 GiB | 0.18 GiB | 0.02 GiB | |
| Containers, 2 GiB each | 4 | 8.00 GiB | 0.58 GiB | 0.19 GiB | |
| Containers, 4 GiB each | 1 | 4.00 GiB | 1.08 GiB | 1.61 GiB | swapped exceeds resident in this band |
| Containers, 16 GiB band (16256 MiB) | 1 | 15.88 GiB | 2.76 GiB | 0.35 GiB | cgroup peak 7.28 GiB |
| Agent-pool container (largest, 38512 MiB) | 1 | 37.60 GiB | 28.30 GiB | 10.20 GiB | resident+swapped 38.50 GiB; cgroup peak 32.73 GiB |
| **Total running** | **13** | **99.42 GiB** | **54.23 GiB** | **15.03 GiB** | configured is 159.8% of the 62.22 GiB RAM |

Headroom arithmetic, with the counting rules that prevent double-counting:

- Configured running total 99.42 GiB exceeds `MemTotal` 62.22 GiB by 37.20 GiB. That is
  a ceiling sum, not usage: most small containers sit far below their limit.
- Resident guest cgroup sum 54.23 GiB + swapped 15.03 GiB = 69.26 GiB of guest demand
  if every swapped page were demanded back, already 7.04 GiB above physical RAM before
  host services. The host bridges the gap with reclaimable cache (`Cached` 10.69 GiB +
  `SReclaimable` 3.41 GiB at first sample) and by keeping pages on disk swap.
- `MemAvailable` (16.83 GiB) already reflects resident guests and reclaimable cache.
  Never add `MemAvailable` to resident totals, and never add a QEMU process RSS on top
  of its cgroup `memory.current`: same pages, different view.
- Container configured limits are ceilings enforced by cgroup maximums, not
  reservations. The agent-pool container alone is configured at 37.60 GiB but resident
  at 28.30 GiB with a 32.73 GiB peak; budget against resident/peaks, watch the ceiling.
- The NAS VM allocation (23.44 GiB configured, balloon off) already contains the
  TrueNAS ARC inside the VM. Host-side resident 14.42 GiB is all that can be seen from
  here; ARC size inside the VM is NOT VERIFIED (see list below). Counting both a
  separate host-side ARC line and the NAS VM allocation would double-count.
- QEMU overhead (device emulation, page tables, kernel slab for the guest cgroup) is
  inside or beside the guest cgroup numbers above (guest cgroup kernel memory was
  ~0.10 GiB NAS, ~0.08 GiB Windows at sample); it is not a separate budget line, but
  it is why cgroup peaks can slightly exceed the configured VM RAM.
- Swapped pages are not in `memory.current`. A class footprint is resident + swapped;
  configured memory does not include the swap a cgroup is allowed to use.

Budget headline: on the 62.22 GiB host, today's running configuration only works
because 15.03 GiB sits in a 99.99%-full swap and page cache is reclaimable. A budget
that sums today's configured ceilings (99.42 GiB) is not a budget, and the agent-pool
container's current footprint (38.50 GiB resident+swapped) cannot coexist with the
NAS VM at full allocation plus a host reserve.

### Capacity budget proposal (design only, not applied)

Target reserves sum to at most `MemTotal`; the remainder is an explicit burst reserve.
Reserves are amounts to defend, not commands to execute.

| Owner | Today configured | Resident+swapped (sample) | Proposed reserve | Condition |
|---|---:|---:|---:|---|
| Host (kernel, slab, services, host tooling) | - | - (`MemAvailable` 16.83 GiB is the snapshot headroom, not a reserve) | 6.00 GiB | keep `vm.min_free_kbytes=67584`; re-evaluate if slab grows |
| NAS VM | 23.44 GiB, balloon off | 16.35 GiB (peak resident 23.27 GiB) | 20.00 GiB | only after ARC-inside-VM is measured under separate approval and an approved guest resize; if ARC needs more, take it from burst reserve/agent, not from host |
| Windows VM | 8.00 GiB, balloon on | 7.38 GiB | 8.00 GiB | reserve the balloon maximum; no change proposed |
| Small containers (<=4 GiB each, 9 guests) | 14.50 GiB | 3.92 GiB | 6.00 GiB | reserve above current footprint; per-guest lifetime peaks are not printed here and are not simultaneous |
| Mid-band container (16 GiB band, 1 guest) | 15.88 GiB | 3.11 GiB (peak resident 7.28 GiB) | 4.00 GiB | reserve above snapshot footprint, below peak; review if peak recurs |
| Agent-pool container | 37.60 GiB | 38.50 GiB (peak resident 32.73 GiB) | 8.00 GiB | the existing agent-pool proposal; requires the admission gate in [agent-admission-control.md](agent-admission-control.md), not a cgroup edit alone |
| Burst reserve | - | - | remainder: 62.22 - 52.00 = **10.22 GiB** | unallocated by design; absorbs coincident peaks and any decision to keep the NAS VM above 20 GiB |
| **Total** | | | **62.22 GiB** | 52.00 GiB allocated + 10.22 GiB reserve |

Feasibility gap to close before any swap change: at snapshot footprint the agent-pool
container (38.50 GiB) plus NAS VM at config (23.44 GiB) plus Windows (8.00 GiB) plus
the remaining containers (about 7.0 GiB) plus a 6.00 GiB host reserve equals about 83 GiB,
about 21 GiB over RAM. The budget above is reachable only with, in order: (1) the agent
admission gate capping concurrent agents, (2) a measured ARC decision inside the NAS
VM, and (3) per-container limit reviews for the two large bands. Swap mechanism
changes do not substitute for any of these.

### Swap options for this host (kernel 7.0.14-30-pve, design only)

Common facts: single 16.00 GiB disk swap partition at 99.99% used (`SwapFree` 2.2 MiB),
`vm.swappiness=10` live and in both sysctl.d files, no hibernation configured (no
`resume=` on the kernel cmdline; `/sys/power/state` also lists `disk`, so kernel support
exists but no resume device is configured). zswap/zram pages live in RAM and cannot
serve as a hibernation image store; any future hibernation would still need a disk
swap resume area, which is out of scope here. No option below frees the already-full
disk swap: pages already swapped out stay there until swapped in, and `swapoff` at
99.99% occupancy would need ~16.00 GiB of RAM against a 16.83 GiB `MemAvailable`
snapshot, a margin of ~0.8 GiB before any new allocation. That is an OOM risk, not a
procedure (see "Never remove occupied swap" above).

| Option | Parameters for this host | How it would be enabled (NOT executed) | Reboot? | Interaction with the full swap and hibernation | Main risks |
|---|---|---|---|---|---|
| A. Status quo disk swap | 16 GiB disk, `swappiness=10` (already live and persisted) | none; verify with `sysctl vm.swappiness vm.vfs_cache_pressure` and `swapon --show` | no | disk swap stays 99.99% full; further swap-outs have ~2 MiB of slots until pages are swapped in or consumers shrink. No hibernation impact. | every new swap-out waits for a slot or fails into reclaim; latency under burst. Rollback is the current state itself. |
| B. Bounded zswap in front of the same disk swap | Start `max_pool_percent=5` (3.11 GiB cap on 62.22 GiB), ceiling 10 (6.22 GiB) for the benchmark; current configured-but-disabled value is 20 (12.44 GiB), too large against the budget above. Compressor `lzo` is the verified current value; `lz4`/`zstd` module files exist but zswap compressor availability is NOT VERIFIED, so the approved window must confirm the compressor name before relying on it. No `zpool` parameter exists on this kernel. | Kernel cmdline: `zswap.enabled=1 zswap.max_pool_percent=5 zswap.compressor=lzo`, then update bootloader config with the host's normal mechanism (exact bootloader path NOT VERIFIED here) and reboot with guests stopped in the documented order. Runtime toggling via `/sys/module/zswap/parameters/enabled` is NOT VERIFIED on 7.0.x and is not relied on. Disable/rollback: remove the three parameters (or set `zswap.enabled=0`), reboot; previous state `enabled=N`, compressor `lzo`, pool 20. | yes, for the deterministic path | zswap compresses new swap-outs in RAM before touching disk; it does not evacuate pages already on the full disk swap, and disk slots still free only via swap-in. Hibernation unaffected (none configured; a future resume area would bypass zswap). | pool RAM competes with guests (cap is the control); CPU cost of compression under agent load; `MemAvailable` falls by the compressed amount plus overhead. |
| C. zram primary + disk fallback | zram 8 GiB at priority 100, disk swap smaller at priority 10 (existing proposal kept 4 GiB disk; shrinking the live 16 GiB device is a separate migration, see below), `swappiness=100` was the earlier proposal and must be benchmarked, not assumed. 8 GiB is 12.9% of RAM as a device size; actual RAM consumed is the compressed size, workload-dependent and NOT VERIFIED on this host. | Runtime trial (not executed): `modprobe zram`, then `zramctl --find --size 8G --algorithm lz4`, `mkswap /dev/zram0`, `swapon --priority 100 /dev/zram0`; if the trial tests the earlier swappiness proposal, also set it at runtime only: `sysctl -w vm.swappiness=100` (reverted by the rollback below). `lz4` backend is built (`CONFIG_ZRAM_BACKEND_LZ4=y`) but runtime load is NOT VERIFIED. Persistence: no `systemd-zram-setup` service exists on this host, so a unit/config must be created and verified in the approved window; do not assume a drop-in exists. Disable/rollback: `swapoff /dev/zram0`, `zramctl --reset /dev/zram0`, `rmmod zram` (only when `SwapUsed` on zram is 0); restore `vm.swappiness=10`. | no for a runtime trial; yes to shrink/recreate the disk swap or to make zram persistent via boot config | new swap-outs prefer zram, relieving disk pressure going forward, but the 99.99%-full disk swap is not drained by this either. Reducing disk swap to 4 GiB requires first bringing disk `SwapUsed` below 4 GiB by shrinking consumers (see migration steps above), then recreating the partition in a reboot window. Hibernation: zram cannot hold a hibernation image; keep a disk resume area if hibernation is ever adopted (currently none). | worst case zram fills with incompressible pages and consumes close to its 8 GiB device size of RAM, taken from the same pool as guests; priority-100 + `swappiness=100` can also swap actively-used pages. |
| D. Guest right-sizing only (no swap mechanism change) | Keep A (disk swap, `swappiness=10`); shrink consumers toward the budget reserves above: agent admission first, NAS ARC cap inside the VM after measurement, then the two large container bands | NOT executed examples: `qm set <vmid> memory=<MiB> balloon=<MiB>` for the NAS VM (guest restart required for a memory change; balloon changes apply at runtime where the guest driver supports them), `pct set <ctid> memory=<MiB>` for containers (applies to the cgroup limit; guest process OOM inside the container is the failure mode) | guest restart for VM memory changes; host reboot not required | reduces swap-out pressure at the source so the full disk swap can drain naturally as pages swap in and are not re-evicted; does not endanger the occupied swap. No hibernation impact. | undersizing a guest trades host PSI for guest-internal OOM/stalls (NAS ARC shrink can raise NFS latency); requires the per-guest peak time series listed as NOT VERIFIED below. |

Evaluation order: evaluate **D first** (it is a
prerequisite for draining the full swap under any option), then **B at a 5% pool cap**
with the verified `lzo` compressor unless the window verifies another. **C** only if
benchmarks show disk swap-in latency dominates and the zram persistence path has been
verified on this host. On this kernel the Option B cell above (`zpool=zsmalloc`,
`max_pool_percent=10`, `lz4`) is superseded by the observed sysfs surface: no `zpool`
parameter, pool cap sized from the budget, compressor to be verified before use.

### Benchmark design (not executed)

Purpose: decide among A/B/C on this host with D in progress. No benchmark step below
was run as part of this design ticket; the 16:14-16:16 samples above are the baseline
snapshot only.

- Baseline: 1 h at normal load before any change, sampling every 60 s: `MemAvailable`,
  `SwapFree`, `pswpin`/`pswpout` deltas, `/proc/pressure/memory` and `/proc/pressure/io`
  (avg10/60/300 and total deltas), load average, per-class cgroup `memory.current` and
  `memory.swap.current`. Use the same sampler for every trial so rates are comparable.
- Workload window: one operator-approved representative window per trial: normal NAS
  client load plus a defined agent burst (fixed concurrency from the admission gate
  design), no backup job in the first pass; a second pass may include the backup window
  only if the first pass passes. Duration per trial: 4 h soak after a 30 min settle,
  covering at least one full burst cycle; A/B/C each get the same window shape.
- Metrics that decide: memory PSI `full` avg300 (primary), `pswpin`+`pswpout` rate in
  pages/s (4 KiB pages) averaged over 5 min, minimum `MemAvailable` in the window, and
  zswap pool size / zram consumed size where the kernel exposes it (exact sysfs path
  to be confirmed in the window; `Zswap`/`Zswapped` meminfo fields were 0 with zswap
  disabled). CPU PSI is a guard metric for compression cost.
- Abort thresholds (any one aborts the trial and starts rollback): memory PSI `full`
  avg10 > 5% for 3 consecutive 1-minute samples, or avg300 > 2%; swap rate
  (`pswpin`+`pswpout` delta) > 100 pages/s sustained over 5 min (baseline single sample:
  0.3 pages/s in, 0 out); `MemAvailable` < 4 GiB for 5 min, or < 2 GiB at any sample
  (baseline snapshot: 16.83 GiB); load average > 24.0 for 10 min on 16 CPUs (baseline
  snapshot: 8.42); any OOM kill, guest stall report, or NAS client latency complaint in
  the window. `SwapFree` still < 100 MiB after 30 min of B or C is a fail criterion for
  that option, not an abort, since neither option drains already-swapped pages.
- Rollback per option: A - none (current state). B - remove the `zswap.*` cmdline
  parameters (or set `zswap.enabled=0`), reboot with guests stopped in the documented
  order, confirm `enabled=N` and values back to the pre-trial record. C - `swapoff` the
  zram device only after its `SwapUsed` reaches 0 (reduce consumers first if needed),
  reset/remove zram, restore `vm.swappiness=10`, confirm `swapon --show` matches the
  pre-trial state. D - restore the previous guest memory/balloon values with `qm set`
  / `pct set` and restart affected guests in the documented order.
- Pass bar: an option replaces A only if, in the same workload window, memory PSI
  `full` avg300 and the 5-minute swap rate both fall versus the A baseline, minimum
  `MemAvailable` does not fall by more than the option's own RAM cap (5% pool for B,
  compressed zram size for C), and CPU PSI avg300 rises by no more than 1 percentage
  point. Anything else keeps A and reopens the budget side (D) first.

### Explicit NOT VERIFIED

- TrueNAS ARC size and `c_max` inside the NAS VM, and therefore whether a 20 GiB NAS
  allocation is safe. Measuring it needs separate approval to run a read-only command
  inside the NAS VM (for example its shell reading the ZFS ARC stats surface, the
  guest-side equivalent of the host `arcstats` read above); the exact TrueNAS-side
  invocation is NOT VERIFIED from the host.
- Per-guest memory and swap peaks over time. Only since-boot cgroup `memory.peak`
  single reads and one resident/swap snapshot exist; no time series, no coincident-peak
  analysis.
- Guest-internal pressure: NAS VM internal memory pressure and ARC hit behaviour,
  Windows guest paging beyond the balloon `freemem` sample (4.69 GiB free at sample),
  and container-internal pressure beyond cgroup peaks.
- zswap runtime toggling (`/sys/module/zswap/parameters/enabled` writes), zswap
  compressors other than the current `lzo` value, the exact bootloader mechanism for
  persisting cmdline parameters, and the exact sysfs paths for live zswap pool size.
- zram runtime load and backends on this host, actual compressed RAM consumed at any
  device size, and a persistence unit path (no `systemd-zram-setup` service was found
  at the standard locations).
- Hibernation: no resume device is configured on the current cmdline; whether any
  operator workflow uses suspend-to-disk manually is NOT VERIFIED and no option here
  assumes it.
- Active Pi agent count and per-agent memory on this host: not measured from inside a
  guest for this ticket. The recorded host load (8.42/7.51/7.77) and PSI above are the
  baseline used instead.
- KSM benefit: counters were read once (`run=0`); `pages_skipped`, sharing stability
  over time, and CPU cost over a quiet hour were not measured.

## Verification

Every value above is checked by the H16 benchmark
([benchmark-plan.md](benchmark-plan.md)) before it is called an improvement.

Dated-section evidence status (2026-12-10): measurements PASS as read-only single
samples with the stated caveats; capacity budget and swap options are design only;
benchmark NOT RUN; host changes NOT RUN by design.
