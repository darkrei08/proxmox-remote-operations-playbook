# TrueNAS ARC/L2ARC analysis and candidate configurations (issue #24)

Read-only analysis only. No tunable was set, no pool or dataset property was
changed, no benchmark write was issued, and no guest or hypervisor state was
mutated for this document. Sampling was done on 2026-12-10 between
20:06:33Z and 20:08:08Z through the hypervisor guest agent (role
`<truenas-vm>` only; no guest ID, hostname, address, serial, or pool name is
recorded here). Four guest samples were taken 26-94 seconds apart, not the
roughly 10 minutes originally hoped for; a 10-minute spaced re-sample was
`NOT RUN` in this 2026-12-10 pass (executed 2026-12-11; see the dated
section at the end of this document). Rates below therefore come from the
since-boot ARC counters divided by the guest uptime at sample time, plus
the short sample deltas, and are labelled as such.

Prior context: [guest-inventory.md](guest-inventory.md) (ARC size/max and
L2ARC presence), [gate3-readonly-inventory.md](gate3-readonly-inventory.md)
(pool capacity), and [memory-and-swap-policy.md](memory-and-swap-policy.md)
(host budget proposal, which reserves 20 GiB for the NAS VM pending this
measurement).

## Baseline: ARC inside the NAS guest

Guest uptime at first sample: 1,311,744 s (15.18 days). Kernel build class:
6.12.x `production+truenas`. ARC counters are cumulative since ARC start
(approximately since guest boot); the guest was not rebooted for this pass.

| Metric (`arcstats` field) | Value | Class / note |
|---|---|---|
| ARC current size (`size`) | 17.69 GiB | 93.8% of target `c`, 81.0% of `c_max` |
| ARC target (`c`) | 18.86 GiB | dynamic target, below the ceiling |
| ARC maximum (`c_max`) | 21.85 GiB | arcstats ceiling; module parameter below is higher |
| ARC minimum (`c_min`) | 0.71 GiB | |
| Module parameter `zfs_arc_max` | 24.00 GiB (25,769,803,776 bytes) | `/sys/module/zfs/parameters/zfs_arc_max`, see mechanism section |
| Module parameter `zfs_arc_min` | 0 bytes | same surface |
| Data size (`data_size`) | 14.37 GiB | of which MRU data 4.47 GiB, MFU data 9.89 GiB |
| Metadata size (`metadata_size`) | 2.56 GiB | MRU metadata 1.26 GiB, MFU metadata 1.29 GiB |
| Overhead (`overhead_size`) | 0.77 GiB | hash/header/dbuf/dnode accounting class |
| Compressed / uncompressed size | 16.16 GiB / 29.77 GiB | physical/logical ratio 1.84; compressed is 91% of `size` |
| MRU / MFU size | 5.74 GiB / 11.19 GiB | MFU dominates, consistent with repeated NFS metadata |
| MRU / MFU ghost size | 6.20 GiB / 4.22 GiB | evicted-block lists retained; see ghost hits |
| Overall hit ratio (`hits`/`misses`) | 99.84% | 378,646,648 hits / 618,440 misses (sample 2) |
| Demand data hit ratio | 99.65% | 14,064,008 hits / 50,087 misses |
| Demand metadata hit ratio | 99.997% | 363,721,891 hits / 11,540 misses |
| Prefetch data hit ratio | 40.3% | 229,700 hits / 340,616 misses; prefetch is much weaker than demand |
| Prefetch metadata hit ratio | 61.3% | 342,312 hits / 216,167 misses |
| MRU / MFU hits | 14,203,477 / 364,091,254 | 96.2% of demand hits are metadata/MFU class |
| Ghost hits (MRU / MFU) | 38,106 / 34,823 | 72,918 total, 0.02% of all hits: evicted blocks are rarely re-requested soon |
| Evictions (`deleted`) | 3,184,672 since boot | 2.43/s averaged over 15.18 days (burst-driven, not a steady rate); unchanged across the 94 s sample window |
| Eviction skips (`evict_skip` / `evict_not_enough`) | 7,853 / 0 | no `evict_not_enough` events |
| Evicted-to-L2ARC bytes (`evict_l2_cached`) | 313.9 GiB since boot | eligible 93.0 GiB, ineligible 0.05 GiB |
| Pressure flags | `arc_no_grow` 0, `arc_need_free` 0, `arc_prune` 0, `memory_throttle_count` 0, `memory_direct_count` 51, `memory_indirect_count` 0 | no sustained shrink/throttle pressure at sample |

Sample-to-sample deltas (first to fourth sample, 94 s): demand metadata
hits +1,378,087 with only 4 additional misses (a metadata burst in the
first ~49 s, then near-idle), demand data hits +1,418 / misses +33
(interval data hit ratio 97.7% on a small, noisy count), ARC size
17.69 GiB in both, target and ceiling unchanged, `deleted` unchanged,
L2ARC hits unchanged. Treating any of these 94 s rates as steady-state
would be wrong; the since-boot ratios are the usable baseline.

Eviction counters by MRU/MFU class are not exposed on this arcstats
surface: only evictable sizes (MRU evictable data 4.47 GiB, MFU evictable
data 9.20 GiB class) and the aggregate `deleted` counter above are
available. That gap is recorded, not filled by guessing.

## Baseline: L2ARC and SLOG

| Metric | Value | Note |
|---|---|---|
| L2ARC devices (`l2_ndev`) | 1 | one cache vdev on the data pool |
| L2ARC size (`l2_size` / `l2_asize`) | 68.42 GiB / 62.95 GiB | allocated size on the cache device |
| L2ARC hit ratio | 46.3% | 222,106 hits / 257,945 misses, since boot |
| L2ARC reads (`l2_read_bytes`) | 26.27 GiB since boot | 1.73 GiB/day averaged over guest uptime |
| L2ARC writes (`l2_write_bytes`) | 331.70 GiB since boot | 21.85 GiB/day averaged; 25,171 writes sent, average batch 13.5 MiB |
| Read-back benefit (reads/writes) | 7.9% | 12.6 bytes written to cache per byte read back |
| L2ARC metadata on cache (`l2_bufc_metadata_asize`) | 0.77 GiB | data on cache 62.19 GiB (`l2_bufc_data_asize`) |
| Write errors (`l2_writes_error`, `l2_io_error`) | 0 / 0 | no cache-device errors counted |
| Recent delta (94 s window) | 3 writes, ~0.0001 GiB written, 0 additional reads | sample window was near-idle after the metadata burst |

SLOG: no `log` vdev section on either pool (`PASS` for absence from the
pool vdev listing: the data pool shows one `raidz2` vdev plus one `cache`
vdev, the boot pool shows no cache/log vdev). SLOG presence class: **no**.
Removing or adding a cache/log vdev is a pool configuration change and is
outside this ticket; the verdict below is evidence for a separate gate,
not a change made here. Decision recorded 2026-12-11: do not add a SLOG
now (see the dated section at the end of this document).

## Baseline: pools and datasets

Both pools report `ONLINE`, `zpool status -x` reports all pools healthy,
and both report no known data errors.

| Pool class | Size | Allocated | Free | Capacity | Fragmentation | Dedup ratio | Scrub (last, as displayed) |
|---|---:|---:|---:|---:|---:|---:|---|
| Data pool (`raidz2` + 1 cache vdev) | 50.92 TiB | 3.89 TiB | 47.04 TiB | 7% | 1% | 1.00 | repaired 0B in 02:24:19, 0 errors, Sun 2026-11-29 02:24:22 |
| Boot pool | 31.00 GiB | 22.98 GiB | 8.02 GiB | 74% | 33% | 1.00 | repaired 0B in 00:00:47, 0 errors, Fri 2026-12-04 03:45:49 |

Dataset properties by role (recordsize and sync are uniform: every
filesystem below is `recordsize=128K`, `sync=standard`; there are no
`sync=always`/`disabled` exceptions in the measured set). Used sizes are
the sampled `used` aggregates; several shares are empty at sample time.

| Dataset role (data pool) | Filesystems | Used | Compression |
|---|---:|---:|---|
| Media share | 1 | 1003.94 GiB | lz4 |
| Backup-appliance NFS dataset | 1 | 320.26 GiB | lz4 |
| Hypervisor-backup NFS dataset | 1 | 270.51 GiB | lz4 |
| Per-user photo shares | 3 | 208.70 GiB | lz4 |
| Photo-app dataset | 1 | 65.30 GiB | lz4 |
| Registry cache dataset | 1 | 53.17 GiB | lz4 |
| Media-automation stack dataset | 1 | 2.76 GiB | lz4 |
| System-internal dataset | 1 | 2.20 GiB | lz4 |
| Config-repo dataset | 1 | 0.42 GiB | lz4 |
| Cloud-file, download-client, object-store (2), cloud-office, personal-cloud, network-appliance config, scripts shares | 8 | 0.00 GiB each at sample | lz4 |
| Data-pool total | 26 filesystems (21 top-level incl. system-internal) | pool allocated 3.89 TiB incl. raidz2 parity | lz4 throughout |
| Boot-pool system filesystems (legacy nested root trees) | 115 filesystems | pool allocated 22.98 GiB total, not broken out per tree | on (default) |

Scrub schedule inside the guest (this closes the prior `NOT VERIFIED` in
[pbs-restore-drill.md](pbs-restore-drill.md) for the data pool): exactly
one enabled scrub task, mapped to the data pool, schedule
`minute=00 hour=00 dom=* month=* dow=7`, i.e. weekly on Sunday at
00:00. The last data-pool scrub above ended Sunday 02:24:22 after
02:24:19, consistent with a 00:00 Sunday start. A scrub task for the
boot pool was not mapped in this pass; the boot pool's own schedule
remains `NOT VERIFIED`, while its last completed scrub (2026-12-04,
0 errors) is measured above.

## Baseline: memory inside the guest

| Item | Value at sample | Note |
|---|---|---|
| `MemTotal` | 22.86 GiB | guest-visible RAM (configured 24000 MiB from the hypervisor side) |
| `MemAvailable` | 2.94-3.14 GiB | low because ARC occupies the rest; not pressure, see PSI |
| `MemFree` | 2.32-2.37 GiB | |
| Swap inside guest | none configured (0) | no guest swap to relieve or blame |
| `AnonPages` | 1.17 GiB | largest single non-ARC consumer class is small |
| `Slab` / `SReclaimable` | 2.01 GiB / 1.13 GiB | includes ZFS dbuf/dnode accounting (`arc_meta_used` 3.31 GiB is the ARC-side figure) |
| `Cached` | 0.20 GiB | page cache is minimal; ARC is the cache |
| Memory PSI | avg10/60/300 all 0.00; cumulative `some`/`full` total ~50 ms since boot | no guest memory pressure at sample or historically |
| Top RSS classes | middleware event loop 0.59 GiB, monitoring agent 0.19 GiB, middleware workers ~0.07 GiB each (several), system log daemon 0.03 GiB | process classes only; everything outside ARC is comparatively small |

Non-ARC guest footprint is roughly 4-5 GiB (used minus ARC physical
size), which is the floor any ARC cap must leave headroom above, together
with `arc_meta_used` growth room.

## Baseline: hypervisor side

| Item | Value at sample (2026-12-10T20:06-20:08Z) | Note |
|---|---|---|
| Host `MemTotal` / `MemAvailable` / `MemFree` | 62.22 GiB / 10.28-10.63 GiB / 2.55-2.89 GiB | single samples across the window |
| Host swap | 16.00 GiB total, ~0.01 GiB free | host swap remains effectively full, as in [memory-and-swap-policy.md](memory-and-swap-policy.md); this is a host figure, not NAS-guest swap |
| Host memory PSI | avg10/60/300 `full` = 0.00; cumulative full stalls 2.36 h since boot | no stall during this window |
| Host ARC (no host pool) | size ~48 KiB, `c` 1.94 GiB, `c_max` 61.22 GiB | ceiling unmanaged at sample; host-cap decision taken 2026-12-11: leave the default (see the dated section at the end), not changed here |
| NAS VM configured RAM / balloon | 24000 MiB, `balloon: 0` | 8 cores; balloon disabled, so guest-free pages are not returned dynamically |
| NAS VM host resident | `memhost` ~14.21 GiB, cgroup `memory.current` 14.21-14.23 GiB, `memory.swap.current` 2.59-2.60 GiB, `memory.peak` 23.27 GiB | RSS class and cgroup current are the same pages; never add them together |
| NFS inside guest | versions `+3 +4 +4.1 +4.2`; 20 exports; 8 `nfsd` threads; TCP listener on 2049 (IPv4+IPv6), rpcbind on 111 (TCP+UDP) | version/listener classes only; no client or export path recorded |

## Interpretation

**Is ARC saturated?** Against its dynamic target, yes: size sits at
93.8% of `c`. Against its ceiling, no: 81.0% of `c_max`, and `c` itself
sits 3.00 GiB below `c_max`. No shrink/throttle flags are set
(`arc_no_grow`, `arc_need_free`, `arc_prune`, throttle count all zero),
guest PSI is zero, and there is no guest swap. The correct reading is
"ARC fills its dynamic target", not "the guest is memory-starved". The
low guest `MemAvailable` (2.9-3.1 GiB) is ARC occupancy doing its job,
exactly as recorded in [guest-inventory.md](guest-inventory.md).

**Are hit ratios healthy?** Yes, strongly. Demand data hits 99.65% and
demand metadata hits 99.997% since boot, with only 50,087 data misses and
11,540 metadata misses in 15.18 days. The workload is metadata-dominated:
96% of demand hits are metadata/MFU class, the metadata working set is
only 2.56 GiB (`arc_meta_used` 3.31 GiB), and a 94 s metadata burst
produced 1.38 million metadata hits with 4 misses and zero evictions.
Data cache (14.37 GiB) is the discretionary part. Ghost hits are tiny
(0.02% of hits), meaning blocks evicted from ARC are rarely re-requested
soon after; there is no counter evidence that a larger ARC would be
re-hit. Prefetch is weak (40% data hit ratio) but that is a prefetch
behaviour, not an ARC-size shortage.

**Is L2ARC earning its writes?** By bytes, no. Since boot the cache
device absorbed 331.70 GiB of feed writes (21.85 GiB/day) to return
26.27 GiB of reads (1.73 GiB/day): 7.9% read-back, 12.6 bytes written per
byte read. The 46.3% L2ARC hit ratio counts lookups, not bytes, and most
demand is already served by ARC metadata hits before L2ARC is consulted.
Caveats: the counters include the initial cache fill after boot, and the
94 s sample window was near-idle (3 writes), so the byte ratio is a
long-term average, not a current rate. Even discounting an assumed
one-time fill of up to the 62.95 GiB allocated size, the remaining
writes exceed reads by roughly an order of magnitude. Verdict: L2ARC
write traffic is not justified by read traffic at these counters.
Removing the cache vdev is a pool change needing its own gate and its
own benchmark (cache-device wear and read latency on backup/media
workloads); it is deliberately not bundled into the ARC-cap trial below.

**Memory pressure: guest vs host.** Inside the guest there is none
(PSI zero, no swap, pressure flags clear). On the host, `MemAvailable`
was a healthy 10.3-10.6 GiB during the window with zero current PSI, but
host swap is still ~100% occupied in aggregate and the NAS VM cgroup
alone carries 2.60 GiB of host-swapped pages. Capping ARC inside the
guest does not, by itself, return a single physical page to the host
while balloon stays disabled and configured VM RAM stays 24000 MiB:
freed ARC pages become guest `MemAvailable` first. Any host relief
requires the follow-on, separately gated VM RAM resize. Conflating
"freed inside the guest" with "returned to the hypervisor" is the main
error this analysis is meant to prevent.

## Mechanism research (read-only, inside guest)

This is a Linux-based TrueNAS (kernel 6.12.x `production+truenas`), not
the FreeBSD-derived line. Observed surfaces:

| Surface | Present? | Value / note |
|---|---|---|
| `vfs.zfs.arc_max` sysctl | No | `/proc/sys/vfs/zfs/arc_max` does not exist; the FreeBSD name has no effect here |
| `/sys/module/zfs/parameters/zfs_arc_max` | Yes | 25,769,803,776 bytes, mode 0644; `zfs_arc_min` = 0. `modinfo zfs` documents both parameters as ARC size bounds in bytes |
| Module L2ARC parameters | Yes | e.g. `l2arc_write_max`/`l2arc_write_boost` present at 33,554,432; not changed here, listed only to show the surface exists |
| `/etc/modprobe.d/zfs.conf` | No | no module-options file persists a parameter today; the directory contains no zfs entry |
| zfs/arc lines in `/etc/sysctl.d/*` | No | 0 matches in the TrueNAS sysctl drop-in |
| `/etc/loader.conf*` | No | Linux guest; loader tunables are not the mechanism on this build |
| TrueNAS tunable API (`system.tunable.query`) | Method does not exist | returned an error on this build; the exact supported persistence path for a module parameter in the 25.10 series is therefore `NOT VERIFIED` from read-only probing alone |

Consequence: the kernel-side knob is unambiguous
(`zfs.zfs_arc_max` module parameter, currently 25,769,803,776), and
`arcstats` exposes the resulting effective ceiling (`c_max` 21.85 GiB,
2.15 GiB below the parameter at sample; the exact reserve formula is
`NOT VERIFIED`, so trial results must record param, `c`, and `c_max`
together). The **persistence** mechanism for an approved change must be
confirmed in the approval window before anything is set: either the
supported TrueNAS tunable path for module parameters on this version
(exact UI/API entry `NOT VERIFIED` here), or a reviewed
`/etc/modprobe.d/zfs.conf` with `options zfs zfs_arc_max=<bytes>` plus
the documented reload/reboot step. Writing the sysfs parameter at
runtime alone was not tested and is not relied on for persistence.
Nothing was set during this ticket.

## Candidate configurations, ranked

Candidates are values for the `zfs_arc_max` module parameter, expressed
in GiB (bytes in parentheses). "Freed guest RAM" is measured against the
current ARC `size` of 17.69 GiB and is an estimate at the `size` metric;
on a physical (compressed) basis the freed amount is about 91% of the
`size` figure (observed compressed/size ratio). Effective `c_max` may
land below the parameter (observed delta 2.15 GiB today), which would
shrink ARC further; the trial must recalibrate from the recorded
`c`/`c_max` after the first step before any smaller candidate is tried.
Host effect is **0 GiB returned** for every candidate while balloon
stays disabled and VM RAM stays 24000 MiB (see interpretation). A
follow-on resize to 20480 MiB configured RAM (separate gate, guest
reboot) would return 3520 MiB (3.44 GiB) of configured host RAM.

| Rank | Config (`zfs_arc_max`) | Expected freed guest RAM vs current size | Physical-basis estimate | Host effect alone | Justification from the data |
|---:|---|---:|---:|---:|---|
| 1 (trial first) | 16 GiB (17,179,869,184) | ~1.69 GiB | ~1.55 GiB | 0 GiB until VM resize gate | Metadata working set (2.56 GiB, `arc_meta_used` 3.31 GiB) fits with wide margin even if effective `c_max` lands ~13.9 GiB; demand hit ratios have huge headroom (99.65%/99.997%); ghost hits show evicted data is rarely re-hit. Smallest step that proves the mechanism and recalibrates param-to-`c_max` mapping |
| 2 (only after rank 1 passes) | 12 GiB (12,884,901,888) | ~5.69 GiB | ~5.20 GiB | 0 GiB until VM resize gate | Frees roughly the MFU-data excess: MFU size is 11.19 GiB total, so a 12 GiB parameter forces real MFU eviction; justified only if the 16 GiB trial shows hit-ratio and latency headroom under the representative workload, not from counters alone |
| 3 (only after rank 2 passes) | 10 GiB (10,737,418,240) | ~7.69 GiB | ~7.03 GiB | 0 GiB until VM resize gate | Leaves ~7.9 GiB effective ceiling class for 2.56 GiB metadata + hot data; plausible on counters, but backup-verification and scrub windows (metadata bursts, 2.4 h scrub) are exactly the periods a small ARC could thrash in. Needs a soak covering those windows |
| 4 (not recommended now) | 8 GiB (8,589,934,592) | ~9.69 GiB | ~8.86 GiB | 0 GiB until VM resize gate | Effective ceiling class ~5.9 GiB would sit close to metadata + `arc_meta_used` (3.31 GiB) plus dnode/dbuf overhead (0.77 GiB), leaving little MFU data room; counters do not justify skipping the intermediate steps. Revisit only with trial data from ranks 1-3 |
| 0 (baseline) | Current: 24.00 GiB parameter (25,769,803,776), `c_max` 21.85 GiB | 0 GiB | 0 GiB | 0 GiB | Healthy hit ratios and zero guest pressure; the cost is host-side: the VM pins a 24000 MiB allocation (peak cgroup 23.27 GiB) inside a 62.22 GiB host whose swap is full |

Ranking logic in one line: metadata is small and almost perfectly
cached, data cache is large and rarely re-hit after eviction (ghost
hits 0.02%), so there is room to shrink — but the only candidate the
evidence supports trying *first* is 16 GiB, because the
param-to-effective-ceiling mapping and the persistence mechanism both
still need one measured, reversible step.

## Benchmark design (future approved window, NOT RUN here)

This ticket ran no benchmark and issued no workload writes. The design
below is for the follow-on gated trial.

- **One-variable rule.** Change exactly one thing per trial:
  `zfs_arc_max`. No VM resize, no balloon change, no L2ARC removal, no
  dataset property (recordsize/compression/sync) change, no NFS server
  change in the same step. The VM RAM resize is a later, separate gate
  after a passed ARC trial.
- **Workload.** From a hypervisor-side or docker-host NFS client over
  the existing exports, in this order: (a) metadata-heavy walk
  (`stat`/`readdir` over a fixed subtree of the media and photo shares,
  fixed file count, repeated), representing the observed
  metadata-dominated demand; (b) sequential read of a fixed multi-GiB
  file set from the media share; (c) mixed small-file read/write
  (fio `randrw`, read/write 70/30, block sizes 4K and 128K) against a
  designated scratch file on a dataset approved for the trial — creating
  that scratch target is part of the trial gate, not done here;
  (d) one backup-appliance NFS read/write pass against its dataset if
  the normal backup window coincides, otherwise explicitly absent from
  the trial record. No scrub is started for the benchmark; if a
  scheduled Sunday scrub or backup verification falls inside the soak,
  it is logged as a covariate, not induced.
- **Duration.** 30 min settle after the change, then two 60 min measured
  runs (baseline shape repeated back-to-back), on two different
  dayparts. Trial 16 GiB then soaks for 7 days of normal operation
  (including one Sunday 00:00 scrub) before any decision to step down
  or resize the VM.
- **Metrics.** Throughput (MiB/s per phase), NFS latency p50/p95 class
  from the client (fio + nfsstat retrans/timeout counts), ARC counter
  deltas over each run (demand data/metadata hits and misses, ghost
  hits, `deleted`, `size`/`c`/`c_max`), L2ARC reads/writes delta, pool
  disk utilisation (`zpool iostat`), guest `MemAvailable` and PSI,
  host `MemAvailable` and NAS cgroup current/swap. Same sampler and
  same client for baseline and trial.
- **Acceptance thresholds (trial 16 GiB).** Interval demand data hit
  ratio degradation ≤ 0.5 percentage points vs the baseline run and
  ≥ 99.0% absolute; demand metadata hit ratio ≥ 99.9%; ghost-hit rate
  stays below 1% of demand hits; p95 latency increase ≤ 20% per phase
  with zero NFS timeouts or retransmit storms; throughput ≥ 90% of
  baseline per phase; guest memory PSI `full` avg60 stays 0.00;
  `arc_no_grow`/`arc_need_free`/throttle counts do not grow. ARC
  `size` must actually settle at/below the new target (a trial that
  changes nothing measurable is a failed trial, not a pass).
- **Abort conditions (any one aborts and rolls back).** Any NFS client
  timeout or client-visible stall; p95 latency regression > 20% in two
  consecutive runs; demand data hit ratio < 99.0% or metadata < 99.9%
  over a full run; guest `MemAvailable` < 1 GiB sustained 5 min or
  guest PSI `full` avg10 > 1% sustained; pool errors, checksum errors,
  or a scrub/backup job failure attributable to the window; host
  `MemAvailable` < 4 GiB sustained (the cap must not be "paid for" by
  host pressure elsewhere).
- **Rollback (exact).** Restore the module parameter to its recorded
  prior value, 25,769,803,776 bytes, through the same persistence
  mechanism used for the trial (remove the trial tunable entry, or
  restore the prior `options zfs zfs_arc_max=` line), apply the
  documented reload/reboot step for that mechanism, then verify:
  parameter reads back 25,769,803,776, arcstats `c_max` returns to the
  ~21.85 GiB class, `size` regrows toward the 18.86 GiB target class,
  and one metadata-walk + one read phase match baseline shape. No VM
  resize is rolled back because none was made in the same step; if a
  later resize gate exists, its rollback is restoring the prior
  configured RAM (24000 MiB) under its own guest-reboot gate.

## Approval gate text (for the follow-on change)

> Approve a one-variable trial setting the NAS-guest ZFS module
> parameter `zfs_arc_max` from 25,769,803,776 bytes to 17,179,869,184
> bytes (16 GiB) via the persistence mechanism confirmed in-window
> (recorded here before setting), followed by the benchmark above.
> No VM RAM resize, balloon change, L2ARC removal, dataset change, or
> host change is approved by this gate. Rollback restores
> 25,769,803,776 bytes exactly as specified. Abort conditions above
> authorise rollback without re-approval. A smaller cap (12/10/8 GiB),
> a VM resize, or any L2ARC change each need a new gate with the
> 16 GiB trial data attached.

## Recommendation

**Trial 16 GiB (`zfs_arc_max` = 17,179,869,184) as a single gated,
reversible step; do not jump to 12/10/8 GiB, and do not resize the VM
in the same step.** Numbers behind it: current size 17.69 GiB / target
18.86 GiB / ceiling 21.85 GiB; demand hit ratios 99.65% (data) and
99.997% (metadata) over 15.18 days; metadata working set 2.56 GiB;
ghost hits 0.02% of hits; zero guest pressure flags and zero guest PSI.
Expected effect of the 16 GiB step: ~1.69 GiB freed inside the guest
(~1.55 GiB physical), **0 GiB returned to the hypervisor** until a
separate resize gate (e.g. 24000 -> 20480 MiB would return 3.44 GiB of
configured RAM and is the point at which the 20 GiB NAS reserve in
[memory-and-swap-policy.md](memory-and-swap-policy.md) becomes
reachable). L2ARC byte return (7.9% read-back on 331.70 GiB written) is
poor and should be benchmarked under its own gate; it is not part of
this trial. If the approval window cannot confirm a supported,
persistent way to set the parameter on this build, the recommendation
downgrades to **NOT ENOUGH EVIDENCE to change anything** until that
mechanism is verified read-only.

## NOT VERIFIED / NOT RUN

- `NOT RUN`: any ARC/L2ARC tuning change, any benchmark write, any pool
  or dataset change, any VM resize or balloon change, any host change.
- `NOT RUN` in the 2026-12-10 pass: a second sample ~10 minutes after the
  first; samples were 26-94 s apart, and Dec-10 rates rely on since-boot
  counters. Superseded by the executed 2026-12-11 re-sample (10 samples,
  60 s apart); its counters reset at the intervening guest reboot and are
  not comparable to the Dec-10 since-boot totals (see the dated section).
- `NOT VERIFIED`: the persistence mechanism for `zfs_arc_max` on this
  TrueNAS build (supported tunable path in the 25.10 series; the probed
  API method does not exist here), and the formula mapping the module
  parameter to arcstats `c_max` (observed delta 2.15 GiB at sample).
- `NOT VERIFIED`: boot-pool scrub schedule (data-pool schedule and last
  scrubs for both pools are measured above); per-dataset used for the
  boot pool's nested legacy trees; MRU/MFU-class eviction counters
  (not exposed on this arcstats surface); NFS per-export or per-client
  latency percentiles (no workload was issued); whether ballooning
  would be honoured by this guest if ever enabled (balloon is disabled
  and was not tested).
- Host ARC cap decision: **decided 2026-12-11, leave the default**
  (`zfs_arc_max=0` on the host). The host runs no ZFS pools and its ARC is
  near-empty, so a cap becomes relevant only if a host pool is created;
  revisit then (see the dated section). No tunable was set.
- SLOG decision: **decided 2026-12-11, do not add a SLOG now**. No SLOG
  device exists and the 9-minute busy-window interval shows near-zero
  demand misses and zero evictions; revisit only on measured NFS
  sync-write latency, which remains `NOT VERIFIED` (carried as fog in
  [optimization-benchmark.md](optimization-benchmark.md), issue #36).
  No pool change was made.

---

## Re-sample 2026-12-11 and decisions (issue #24, H04)

**Counter-reset warning (read first).** The guest rebooted on
2026-12-11 (booted ~08:33 CET) and its uptime at sampling was 1h37m.
ARC counters reset at boot, so the 2026-12-11 cumulative totals are
**not comparable** to the Dec-10 since-boot totals above (378,646,648
hits over 15.18 days then, versus ~6.9M hits in the ~1h37m since the
Dec-11 boot). Only interval deltas inside the Dec-11 window are used
below; no cross-pass since-boot comparison is made.

Method: read-only, 10 samples 60 s apart via the hypervisor guest agent
on `<truenas-vm>`, 09:59:56-10:09 CET (sample 1 to sample 10 spans
9 minutes). No tunable was set and no pool, dataset, guest, or
hypervisor state was changed for this pass; the two items below are
assessment-level decisions recorded against this evidence.

Interval deltas, sample 1 to sample 10:

| Metric (`arcstats` field) | Sample 1 -> sample 10 | Note |
|---|---|---|
| ARC current size (`size`) | 1,046,123,736 -> 1,048,929,800 bytes (0.97 -> 0.98 GiB) | +2,806,064 bytes (+2.8 MB) over the interval |
| ARC target (`c`) | 1,556,060,160 bytes (1.45 GiB) | stable across the window |
| ARC maximum (`c_max`) | 23,466,278,912 bytes (21.85 GiB) | stable across the window |
| Hits (`hits`) | +422,512 | interval delta only; see counter-reset warning |
| Misses (`misses`) | +39 | |
| Demand data (`demand_data_hits` / `demand_data_misses`) | +7,573 / +19 | interval hit ratio 99.75% |
| Demand metadata (`demand_metadata_hits` / `demand_metadata_misses`) | +414,891 / +11 | interval hit ratio 99.997% |
| L2ARC hits (`l2_hits`) | +10 | |
| Evictions (`deleted`) | +0 | no evictions in the window |
| Module parameter `zfs_arc_max` | 25,769,803,776 bytes (24 GiB) | unchanged |
| Guest `MemAvailable` | ~21 GiB of 24 GiB at sample start | ARC still small (~0.97 GiB) ~1.5 h after boot |

Host side, same window: host `zfs_arc_max=0` (default); host ARC size
~49 KiB, `c` 2,087,843,584 bytes (~1.94 GiB), hits ~13k cumulative. The
host ARC stays near-empty because no ZFS pools live on the host (the
host pool list is empty); the NAS pool is inside `<truenas-vm>`.

Decisions recorded 2026-12-11 (assessment-level; no tunable was set):

1. **Host ARC cap: leave the default (`zfs_arc_max=0`).** Rationale: the
   host runs no pools today and its ARC is near-empty (~49 KiB), so a cap
   has nothing to bound. A cap becomes relevant only if a host pool is
   created; revisit the decision then. This closes the Dec-10
   "deliberately not decided" item above.
2. **SLOG: do not add a SLOG now.** Rationale: no SLOG device exists and
   none is justified by current evidence - the 9-minute busy-window
   interval shows near-zero demand misses (+19 data, +11 metadata) and
   zero evictions. Condition to revisit: measured NFS sync-write
   latency, which is still `NOT VERIFIED` and is carried as fog in
   [optimization-benchmark.md](optimization-benchmark.md) (issue #36).
3. **NFS latency percentiles: still `NOT VERIFIED`.** No latency
   instrumentation was run in this pass. This section records the spaced
   re-sample and the two decisions above only; it does not claim
   benchmark completion beyond the re-sample.
