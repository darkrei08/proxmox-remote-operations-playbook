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
| B. Bounded zswap in front of the same disk swap | Start `max_pool_percent=5` (3.11 GiB cap on 62.22 GiB), ceiling 10 (6.22 GiB) for the benchmark; current configured-but-disabled value is 20 (12.44 GiB), too large against the budget above. Compressor `lzo` is the verified current value; `lz4`/`zstd` module files exist but zswap compressor availability is NOT VERIFIED, so the approved window must confirm the compressor name before relying on it. No `zpool` parameter exists on this kernel. | Kernel cmdline: `zswap.enabled=1 zswap.max_pool_percent=5 zswap.compressor=lzo`, then add them to `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub` and regenerate with `update-grub` into `/boot/grub/grub.cfg` (classic GRUB persistence VERIFIED 2026-12-11; see the conditional candidate below), and reboot with guests stopped in the documented order. Runtime toggling via `/sys/module/zswap/parameters/enabled` is NOT VERIFIED on 7.0.x and is not relied on. Disable/rollback: remove the three parameters from `GRUB_CMDLINE_LINUX_DEFAULT`, run `update-grub`, reboot; previous state `enabled=N`, compressor `lzo`, pool 20. | yes, for the deterministic path | zswap compresses new swap-outs in RAM before touching disk; it does not evacuate pages already on the full disk swap, and disk slots still free only via swap-in. Hibernation unaffected (none configured; a future resume area would bypass zswap). | pool RAM competes with guests (cap is the control); CPU cost of compression under agent load; `MemAvailable` falls by the compressed amount plus overhead. |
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
  parameters from `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub` and run
  `update-grub` (or set `zswap.enabled=0` there), reboot with guests stopped in the
  documented order, confirm `enabled=N` and values back to the pre-trial record.
  C - `swapoff` the zram device only after its `SwapUsed` reaches 0 (reduce
  consumers first if needed), reset/remove zram, restore `vm.swappiness=10`,
  confirm `swapon --show` matches the pre-trial state. D - restore the previous guest memory/balloon values with `qm set`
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
  compressors other than the current `lzo` value, and the exact sysfs paths for
  live zswap pool size. (Bootloader persistence was removed from this list on
  2026-12-11: classic GRUB via `/etc/default/grub`, VERIFIED - see the
  conditional candidate below.)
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

## Wave F measurements and swap decision (issue #23, 2026-12-10)

Read-only measurement only. No kernel, sysctl, module, swap, or guest change was
made for this section: no module load, no `sysctl` write, no `swapoff`/`swapon`,
no cache forcing, no guest probe. The host was under active agent load for both
samples (labelled honestly below; neither sample is an idle sample). Values are
aggregates and rounded classes; no address, guest identifier, or serial appears
here. Guest-side figures are reused from Wave E
([guest-rightsizing.md](guest-rightsizing.md), 2026-12-10 21:19 +01:00); no guest
was re-probed or started for Wave F.

### Sample shape

Two samples 127 s apart (2026-12-10 21:29:28 +01:00 and 21:31:35 +01:00; uptime
1,313,202 s and 1,313,329 s, about 15.2 days) on kernel 7.0.14-30-pve, plus short
`vmstat 1` live windows inside each sample using only pre-existing tools
(`vmstat`, `/proc` reads, `sysctl` reads, `swapon --show`). This is the widest
separation practical inside one run; it is a short window, not a day profile.

### 1. Swap inventory (both samples agree)

| Field | Value (rounded) | Notes |
|---|---|---|
| Swap devices | one disk-backed partition, priority -1 | no swap file, no second device, no zram device |
| `SwapTotal` / used / free | 16.00 GiB / 15.97 GiB / about 31 MiB | 99.8% occupied; free barely moved between samples |
| `vm.swappiness` | 10 | live value, unchanged |
| `vm.overcommit_memory` / `vm.overcommit_ratio` | 1 / 50 | ratio inactive while mode is 1; not treated as evidence for a change |
| `vm.min_free_kbytes` / `vm.vfs_cache_pressure` | 67584 / 100 | read-only values, recorded only |
| `MemTotal` / `MemAvailable` | 62.22 GiB / 11.48 GiB, then 11.39 GiB | `MemAvailable` class is flat (about 11.4 GiB); it already assumes reclaimable cache |
| `AnonPages` / `Cached` / `SwapCached` | 43.25 / 9.45 / 0.29 GiB (sample 1) | large anonymous resident set, small swap cache |
| `Committed_AS` / `CommitLimit` | 133.0 / 47.1 GiB | committed far above RAM is expected under heuristic `overcommit_memory=1`; no new conclusion drawn |

### 2. Swap activity: lifetime counters, 127 s delta, live `vmstat`

Counters are in 4 KiB pages since boot (`/proc/vmstat`).

| Counter | Since boot (15.2 d) | Lifetime rate | Delta over the 127 s between samples | Delta rate |
|---|---|---|---|---|
| `pswpin` | 21,395,044 pages (81.6 GiB) | 16.3 pages/s = 65 KiB/s (5.4 GiB/day) | +84 pages | 0.66 pages/s in |
| `pswpout` | 33,610,307 pages (128.2 GiB) | 25.6 pages/s = 102 KiB/s (8.4 GiB/day) | 0 pages | 0 pages/s out |
| `pgmajfault` | 37,372,237 | 28.5/s lifetime average | +72 | 0.57/s |
| `oom_kill` | 0 | - | 0 | - |

Live `vmstat 1` (workload state: active agent load in both windows, load average
7.6-10.3 on 16 CPUs; not idle):

| Window | `si` (KiB/s in) | `so` (KiB/s out) | Reading |
|---|---|---|---|
| Sample 1, intervals 2-5 (first row is the since-boot average) | 0, 0, 32, 0 (mean 8) | 0 throughout | intermittent single-second swap-in of at most 32 KiB/s, no swap-out |
| Sample 2, intervals 2-10 | mostly 0, at most 16 KiB/s in isolated seconds (mean about 4) | 0 throughout | no sustained swap traffic in either window |

Interpretation: lifetime swap volume is modest (about 13.8 GiB/day combined
in+out) and the current window is near zero. The lifetime `pgmajfault` average
(28.5/s) versus the current 0.57/s shows major-fault churn is concentrated
earlier in the boot (guest starts and past bursts); it is not a current rate.
Swap occupancy, not swap traffic, is the present condition.

### 3. PSI (`/proc/pressure`)

| Signal | avg10 / avg60 / avg300 (sample 1, then sample 2) | Cumulative total since boot | Delta over 127 s |
|---|---|---|---|
| Memory `some` | 0.00 / 0.00 / 0.00, then 0.00 / 0.00 / 0.00 | 9,467,620,256 us = 2.63 h | +1 us |
| Memory `full` | 0.00 / 0.00 / 0.00, then 0.00 / 0.00 / 0.00 | 8,515,184,483 us = 2.37 h | 0 us |
| IO `some` | 0.03 / 0.02 / 0.00, then 0.00 / 0.00 / 0.00 | 8,103,196,849 us = 2.25 h | +185,635 us |
| IO `full` | 0.03 / 0.02 / 0.00, then 0.00 / 0.00 / 0.00 | 6,579,506,898 us = 1.83 h | +142,681 us (0.14 s) |
| CPU `some` | 4.04 / 3.55 / 3.92, then 3.37 / 2.50 / 3.30 | 30.0e9 us = 8.34 h | about +34 s of CPU-some time |

The cumulative memory `full` total (2.37 h, 0.65% of the 15.2-day uptime) proves
past full-stall episodes exist, but this section does not timestamp them: they
cannot be attributed to the current window, and the current averages are exactly
0.00 with a zero memory-`full` delta under active agent load. IO `full` likewise
shows only 0.14 s over the window.

### 4. Kernel support for zswap / zram (read-only)

| Surface | Observed state |
|---|---|
| Build config (`/proc/config.gz`) | `CONFIG_ZSWAP=y`, `CONFIG_ZSMALLOC=y`, default-on not set, default compressor `lzo`; `CONFIG_ZRAM=m` with built-in backends configured (`LZ4`, `LZ4HC`, `ZSTD`, `DEFLATE`, `842`, `LZO`) and default algorithm `lzo-rle`; `CONFIG_CRYPTO_LZO=y`, `CONFIG_CRYPTO_LZ4=m`, `CONFIG_CRYPTO_LZ4HC=m`, `CONFIG_CRYPTO_ZSTD=m` |
| Kernel cmdline | no `zswap.*` parameters present; no `resume=` parameter (no hibernation resume device configured) |
| zswap sysfs (`/sys/module/zswap/parameters/`) | `enabled=N`, `compressor=lzo`, `max_pool_percent=20`, `accept_threshold_percent=90`, `shrinker_enabled=Y`; there is no `zpool` parameter and no `/sys/kernel/zswap/` stats directory on this kernel |
| zswap live stats | `Zswap: 0 kB` and `Zswapped: 0 kB` in `/proc/meminfo` (zswap disabled); compressed pool size, stored pages, and compression-failure counters are NOT exposed at the paths checked here, so no pool-efficiency number can be read before a trial |
| Compressors visible | `lzo` is the configured zswap compressor and is built in (`lzo-scomp` present in `/proc/crypto`); `lzo-rle` and `deflate` also appear in `/proc/crypto`. `lz4`/`lz4hc`/`zstd` are config `=m` and no such module was loaded at sample time, so their availability to zswap is NOT VERIFIED and must not be assumed in a trial design; using them would need a module load under the trial's own gate |
| zram presence | module not loaded (`lsmod` has no zram/zsmalloc entry), no zram block device, no `/dev/zram*`, no `/sys/class/zram`. Module files on disk were not re-checked in Wave F, and no load was attempted |

### 5. CPU headroom class for compression (recorded only; Wave H owns tuning)

16 CPUs. Load average 7.74 / 9.29 / 10.32 (sample 1) and 7.57 / 8.56 / 9.90
(sample 2). Governor is `performance` on all 16 CPUs in both samples. CPU PSI
`some` avg300 is 3.3-3.9%. `vmstat` idle time ranged about 31-69% per second.
Class: the host is busy but not saturated outside agent bursts; compression CPU
would be affordable in quiet periods and would compete directly with agent bursts
at peak, which is why CPU PSI is a guard metric in the benchmark below. No
frequency or governor conclusion is drawn here.

### 6. Guest-side aggregates (reused from Wave E, not re-probed)

From Wave E (2026-12-10 21:19 +01:00, read-only): 13 running guests (11
containers + 2 VMs); configured RAM sum 99.42 GiB (159.8% of `MemTotal`); leaf
cgroup resident sum 54.44 GiB; leaf swapped sum 14.99 GiB; resident+swapped
demand estimate 69.43 GiB. The largest swapped shares sit in the agent-pool
guest class (9.59 GiB swapped of 29.91 GiB resident) and the NAS VM class
(2.59 GiB swapped host-side), with the registry container class at 1.62 GiB;
most small containers swap little. Stopped guests hold no resident RAM and were
not started. Wave F adds no guest measurement to this picture.

### Decision from evidence

There is no current swap-related I/O stall in the measured window: memory PSI
averages are 0.00 at avg10/60/300, the memory-`full` cumulative delta is 0 us
over 127 s under active agent load, live `si`/`so` are 0 in almost every second,
and major faults run at 0.57/s. What is present is high occupancy of cold pages:
a 99.8%-full disk swap whose traffic has fallen to near zero, i.e. pages parked
on disk that nobody is currently demanding back. The cumulative lifetime PSI
totals show the host has stalled in the past, but with no timestamps they do not
justify a mechanism change now. Compressed swap treats swap traffic; occupancy
is treated by shrinking or admitting the consumers (Wave E), which is also the
only path that drains the already-full disk swap naturally: parked pages leave
only by being swapped in and not re-evicted, never by `swapoff` at 99.8%
occupancy (about 16.0 GiB would have to fault back against about 11.4 GiB
`MemAvailable`, an OOM risk - see "Never remove occupied swap" above).

Recommendation: **option 4 first - Wave E right-sizing with the status-quo disk
swap (option 1) kept unchanged. No compressed-swap candidate is justified by
the Wave F measurements.** `vm.swappiness` stays 10 and `vm.overcommit_memory`
stays 1: neither has evidence behind a change, and overcommit stays unchanged
without evidence. The smallest reversible zswap candidate is nevertheless
recorded below as text shape, so it can be approved quickly if the trigger
metrics fire; recording it is not approval to apply it.

### Option comparison

| Option | Expected benefit on this evidence | Main risks / costs | Verdict |
|---|---|---|---|
| 1. Status quo disk swap | zero change risk; matches a near-zero current swap rate | 31 MiB free is a thin margin: the next burst forces swap-in/reclaim before new swap-outs can land; latency under burst unproven either way | keep as the base state while option 4 runs |
| 2. Bounded zswap + same disk swap | future benefit only if swap traffic returns: hot pages compress in RAM instead of waiting for a disk slot | pool RAM (cap 3.11 GiB at 5%) taken from guests; CPU cost lands on agent bursts; does not drain pages already on the full disk; pool/compressor stats are not exposed on this kernel, so the trial flies blind on pool efficiency | smallest future candidate, ONLY on trigger metrics (below); never combined with zram |
| 3. zram primary + emergency disk swap | fastest swap path if swap traffic returns | module is unloaded and persistence is unverified on this host; worst case consumes close to the device size of RAM and competes with guests directly; usually paired with `swappiness=100`, which can swap actively used pages | not justified now; rejected until disk-swap latency is measured as the dominant cost and a persistence path is verified |
| 4. Right-sizing first (Wave E), no compressed swap | attacks the cause: 99.42 GiB configured against 62.22 GiB RAM and 69.43 GiB resident+swapped demand; lets the full swap drain as consumers shrink | slow and per-guest: admission gate first, then gated ceiling cuts; undersizing trades host pressure for guest-internal OOM, so Wave E conservative rows only | **recommended now, with option 1 unchanged** |

Never stack compression layers blindly: zswap and zram are alternatives, and a
trial enables exactly one of them. Never disable or shrink the occupied disk
swap to make room for either: the disk partition and its priority stay as they
are under every option above.

### Conditional smallest candidate (text shape only, NOT applied, NOT approved)

If the trigger metrics below fire and a separate gate approves a trial, the
smallest reversible candidate for this host is bounded zswap in front of the
unchanged disk swap. Exact configuration shape, as text only:

- kernel cmdline parameters: `zswap.enabled=1 zswap.max_pool_percent=5 zswap.compressor=lzo`
  (pool cap 5% of 62.22 GiB = 3.11 GiB; `lzo` is the only compressor verified
  built-in here; this kernel has no `zpool` parameter, so none is sent);
- unchanged: disk swap 16.00 GiB at priority -1, `vm.swappiness=10`,
  `vm.overcommit_memory=1`, `accept_threshold_percent` default 90;
- persistence via the host bootloader VERIFIED 2026-12-11 (read-only host
  probes, no kernel parameter changed): classic GRUB layout -
  `/boot/grub/grub.cfg` exists and `/etc/default/grub` carries
  `GRUB_CMDLINE_LINUX_DEFAULT="quiet amd_iommu=on iommu=pt"` and
  `GRUB_CMDLINE_LINUX=""`, with no `zswap.*` parameters today; the running
  cmdline matches that default. Regeneration is `update-grub` into
  `/boot/grub/grub.cfg`. `proxmox-boot-tool status` errors because
  `/etc/kernel/proxmox-boot-uuids` does not exist, so the proxmox-boot-tool
  ESP/UKI path is not in use on this host. Enabling therefore means adding
  the three `zswap.*` parameters to `GRUB_CMDLINE_LINUX_DEFAULT`, running
  `update-grub`, and rebooting in the guest-stop window; zram is not enabled
  at the same time.

Rollback (recorded now, executed only inside that gate): remove the three
`zswap.*` parameters from `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub`,
run `update-grub`, and reboot with guests stopped in the documented order, then
confirm `enabled=N` with compressor `lzo` and pool percent 20 restored, `swapon`
showing the single 16.00 GiB disk partition at priority -1, and
`vm.swappiness=10`. Deterministic reboot-bound path only: runtime toggling via
sysfs is NOT VERIFIED on the current kernel and is not relied on in either
direction. Reboot note: zswap is a boot-time-or-gate
parameter path here, so both enabling and rollback need the guest-stop reboot
window; there is no live toggle assumed in either direction.

### Trigger metrics that would reopen the zswap candidate

Any one of these, measured at normal load (not during a one-off spike), reopens
the conditional candidate above under its own approval gate:

| Trigger | Threshold | Why it counts |
|---|---|---|
| Memory PSI `full` | avg300 at or above 1% sustained for 10 min, in at least two distinct windows | Wave F current value is 0.00 with a zero 127 s delta; sustained full stall is the stall zswap could actually relieve |
| Swap rate | `pswpin`+`pswpout` delta above 100 pages/s sustained over 5 min (Wave F current delta: 0.66 pages/s) | at that rate disk swap traffic is a real I/O cost, not parked occupancy |
| Major faults | `pgmajfault` delta above 10/s sustained over 10 min with rising IO PSI `full` avg60 | links faults to current stalls instead of lifetime averages |
| Headroom collapse | `MemAvailable` below 4 GiB for 5 min while memory PSI `full` avg300 is above 0 | shows reclaim, not cache accounting, is failing |

Preconditions before any trial even on trigger: Wave E admission/right-sizing
underway (the full disk swap must be draining, not growing), a fresh backup
check, and the 1 h baseline sampler from the benchmark design below. If triggers
never fire, the candidate stays on paper.

### A/B benchmark design (not executed)

Shape: same sampler for every trial, sampling every 60 s; 30 min settle plus 4 h
soak per arm, at least one full burst cycle per arm.

- Arms: A = status quo (also the Wave F baseline shape); B = conditional zswap
  candidate above, only if a trigger fired and the gate approved. Arm C (zram) is
  omitted unless B fails on measured disk-latency grounds; never B and C together.
- Workload profiles, in order: (1) normal load - NAS client traffic plus services,
  no induced agent burst; (2) defined agent burst at the fixed concurrency from
  the admission-gate design; (3) second pass only - representative load plus a
  backup window, only if pass 2 passes clean. Each arm gets the same profile shape.
- Metrics per 60 s sample: `MemAvailable` and `SwapFree`; `pswpin`/`pswpout`
  deltas (pages/s over 5 min, and live `vmstat` `si`/`so`); major-fault delta;
  `/proc/pressure/memory` and `/proc/pressure/io` avg10/60/300 plus total deltas;
  CPU PSI and load average as the compression-cost guard; latency class for NAS
  client operations and one application response class (bucketed fast/normal/
  degraded, no endpoint or address recorded); zswap state if exposed
  (`Zswap`/`Zswapped` meminfo fields; pool counters are NOT VERIFIED paths on
  this kernel).
- Pass bar: B replaces A only if, in the same profile, memory PSI `full` avg300
  and the 5 min swap rate both fall versus A, minimum `MemAvailable` does not
  fall by more than the 3.11 GiB pool cap, and CPU PSI avg300 rises by no more
  than 1 percentage point. `SwapFree` still under 100 MiB after 30 min of B is a
  fail for B, not an abort: zswap does not drain already-swapped disk pages.
- Abort conditions (any one aborts and starts rollback): memory PSI `full`
  avg10 above 5% for 3 consecutive samples, or avg300 above 2%; swap rate above
  100 pages/s sustained over 5 min; `MemAvailable` below 4 GiB for 5 min or below
  2 GiB at any sample; load average above 24.0 for 10 min on 16 CPUs; any OOM
  kill, guest stall report, or NAS client latency complaint in the window.
- Rollback: for B, remove the three parameters from `GRUB_CMDLINE_LINUX_DEFAULT`
  in `/etc/default/grub`, run `update-grub`, and reboot with guests stopped in
  the documented order, then confirm the pre-trial record
  (`enabled=N`, compressor `lzo`, pool 20, `vm.swappiness=10`,
  `vm.overcommit_memory=1`, single disk swap at priority -1). No `swapoff` of
  the occupied disk device is part of any rollback.
- Approval gate: B needs its own written approval naming the trigger evidence,
  the bootloader persistence step, the reboot window, and the rollback above.
  Wave F itself approves nothing beyond measurement.

Explicitly unchanged by this section: `vm.overcommit_memory` stays 1 (no
evidence for a mode change; heuristic-refusal benefits were not measured),
`vm.swappiness` stays 10 (100 was the old zram proposal and is not adopted),
the occupied disk swap is never displaced, and no two compression layers are
enabled together.

### Wave F status

Measurements: PASS as read-only samples at the stated times under active agent
load, with the 127 s separation and non-exposed zswap counters as stated
caveats. Recommendation: option 4 (Wave E right-sizing) with option 1
(status quo) now; bounded zswap recorded as a conditional, trigger-gated
candidate only. NOT RUN: any sysctl/module/swap/guest change, any benchmark
arm, any idle-window sample, any zram or zswap enablement test, and any
bootloader inspection. NOT VERIFIED: zswap pool-size, stored-page, and
compression-failure counters on the current kernel; `lz4`/`zstd` availability
to zswap; zram persistence; and the timing of the historical cumulative PSI
stalls. The bootloader persistence mechanism, NOT VERIFIED at Wave F time, was
VERIFIED on 2026-12-11 as classic GRUB (see the conditional candidate above);
no kernel parameter was changed by that probe.


## Busy-window measurement addendum (issue #23, 2026-12-11)

The 2026-12-11 busy-window measurements and the four trigger verdicts (all NOT FIRED) are recorded in the separate evidence record [memory-swap-measurement-2026-12-11.md](memory-swap-measurement-2026-12-11.md). Current policy unchanged: status-quo disk swap plus Wave E right-sizing; zswap candidate stays on paper. The bootloader persistence item is VERIFIED 2026-12-11 (classic GRUB via `/etc/default/grub`; see the conditional candidate above) - enabling and rollback both have an exact, reboot-bound path, and no kernel parameter was changed by that probe.
