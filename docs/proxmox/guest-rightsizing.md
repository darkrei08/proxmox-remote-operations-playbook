# Guest memory right-sizing proposal (issue #22, Wave E)

Proposal only. No guest or host configuration was changed for this document:
no resize, no balloon change, no start, stop, snapshot, or reboot. Every
change below is `WAITING APPROVAL` and needs its own gated unit with a fresh
backup check before execution. Roles and size classes only; no guest ID,
hostname, address, or serial appears here (labels reuse
[guest-inventory.md](guest-inventory.md) and
[gate3-readonly-inventory.md](gate3-readonly-inventory.md)).

Sources, date-stamped:

- **Dec 10 Gate 3** (daytime, 2026-12-10): in-guest filesystem, memory and
  swap shares, Docker presence, pool and ARC state in
  [guest-inventory.md](guest-inventory.md).
- **Dec 10 host samples** (16:14-16:16 +01:00, 2026-12-10): cgroup
  configured/resident/swapped by class in
  [memory-and-swap-policy.md](memory-and-swap-policy.md).
- **Wave D** (20:06:33Z-20:08:08Z, 2026-12-10): NAS ARC counters and ranked
  ARC candidates in [truenas-arc-analysis.md](truenas-arc-analysis.md).
- **Wave E fresh snapshot** (21:19 +01:00, 2026-12-10, read-only SSH):
  per-guest configured RAM, swap config, cores, balloon, protection flag,
  state, leaf cgroup `memory.current` / `memory.peak` /
  `memory.swap.current`, and host aggregates below. Same calendar day as
  Gate 3, hours later; differences are sample-time differences, not a
  day-to-day trend. No in-guest exec was added in this pass beyond the
  already-documented read-only Docker stats on the Docker host.

## Fresh host snapshot (Wave E, 2026-12-10 21:19 +01:00)

| Field | Value | Status |
|---|---|---|
| `MemTotal` | 62.22 GiB | `PASS` |
| `MemAvailable` | 11.04 GiB (11.07 GiB on the next read) | `PASS` single sample |
| Swap used | 15.99 of 16.00 GiB (free about 14 MiB) | `PASS` |
| Memory PSI now | `some`/`full` avg10/60/300 = 0.00; cumulative `full` 2.37 h since boot | `PASS` |
| Load average | 9.50 / 9.86 / 11.06 on 16 CPUs | `PASS` |
| Running guests | 11 containers + 2 VMs; 17 containers stopped | `PASS` |
| Running configured RAM sum | 99.42 GiB (159.8% of `MemTotal`) | ceiling sum, not usage |
| Running leaf cgroup resident sum | 54.44 GiB | leaf cgroups only, no parent sums |
| Running leaf cgroup swapped sum | 14.99 GiB | resident + swapped = 69.43 GiB demand estimate |

Top host RSS classes at the same sample (single sample; RSS double-counts
shared pages and is never added to cgroup figures): two `kvm` processes at
about 20.7 GiB and 7.4 GiB RSS (the two VM monitor processes), one
windows-named process class at about 6.4 GiB RSS, the registry application
class at about 0.74 GiB, and many `pi` agent processes (0.29-0.74 GiB RSS
each in the top list, all inside the protected agent-pool guest leaf
below). The cgroup leaf figures govern; RSS is a class view only.

Protection flag (host config, Wave E): no running guest carries a
protection flag in its host configuration. The protected Herdr guest and
the Forge stack are boundary labels from the repository docs, not a config
flag: they are preserved below as `DO NOT TOUCH` rows.

## Semantics per guest type

- **LXC container**: `memory` is a cgroup ceiling (`memory.max`), changed
  live with `pct set` and no guest restart. There is no balloon and no
  minimum guarantee. Lowering the ceiling below in-guest working set plus
  page cache makes the guest OOM-kill its own processes first; the host
  sees cgroup reclaim before that. `swap` is the cgroup swap ceiling.
  `memory.peak` counts cache, so a peak near the ceiling is weaker shrink
  evidence than an anonymous-memory peak, which this pass did not read
  per guest (`NOT VERIFIED` split).
- **QEMU VM**: `memory` is allocated at VM start; changing it needs a
  guest restart. `balloon` is the within-allocation target the hypervisor
  can inflate/deflate at runtime when the guest driver cooperates:
  lowering balloon returns host RAM with no restart, raising it needs
  free host RAM. `balloon: 0` means a fixed allocation with no runtime
  return path. No QEMU VM has a separate cgroup RAM ceiling here; the
  leaf cgroup `memory.max` reads `max` and the configured RAM is the cap.

## Nested workload accounting

Pages have exactly one owner: the leaf cgroup of the outermost guest.
Nested workloads are already inside that leaf and are never a second
proposal line.

- `<docker-host>` container: 16 running nested Docker containers (fresh
  `docker stats` sum about 1.6 GiB, one browser-automation class container
  about 0.9 GiB of it; service classes only). All of it is inside the
  parent LXC leaf (15.88 GiB RAM ceiling). The Forge stack runs as nested
  containers inside this same parent: shrinking the parent is therefore
  gated on separate authorization for that nested stack, and no nested
  container gets its own memory proposal from this table.
- `<truenas-vm>` NAS VM: Docker binary present, 0 running containers
  (Gate 3). The ARC is inside the VM allocation and counted there; the
  host ARC is idle. No separate ARC-memory line is proposed here; the
  Wave D ARC trial is linked, not duplicated.
- Protected Herdr guest: agent processes run inside its leaf (host RSS
  classes above are the visible part). Counted once, at the leaf. Any
  nested workload inside it is `NOT VERIFIED` by boundary and is not
  entered, measured inside, or proposed.
- All other running containers: no Docker binary (Gate 3). No nested
  QEMU leaf was measured in this pass on any guest (`NOT VERIFIED` as a
  separate class; if one existed inside a parent leaf, its pages would
  already be in that leaf).

## Proposal table (all rows WAITING APPROVAL)

`Observed` is Gate 3 in-guest state (2026-12-10 daytime) where a guest was
exec'd; `cur`/`peak` are Wave E leaf cgroup reads (2026-12-10 21:19 +01:00)
unless noted. Benefit is configured GiB returned; for LXC ceiling cuts the
resident returned today is 0 where current use is already below the new
ceiling (the benefit is budget headroom, not instant reclaim).

| Role | Type | Config RAM | Min/balloon | Observed (source + date) | Peak | Swap in guest | Nested included? | Criticality (evidence) | PROPOSED allocation | Benefit (GiB, caveat) | Risk | Rollback value |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `<dns-primary>` container | LXC, 2 cores | 1.00 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 91%, FS 53%; Wave E cur 0.15 GiB | 0.53 GiB | Gate 3 free 97% of 0.50 GiB | no | critical infra: only answering resolver in Gate 3 probe | keep 1.00 GiB | 0 | shrink risks the single resolver | 1024 MiB (unchanged) |
| Overlay/tunnel container A | LXC, 2 cores | 2.00 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 98%, FS 48%; Wave E cur 0.12 GiB | 0.57 GiB | Gate 3 free 95% of 0.50 GiB | no | non-critical tunnel class, low in-guest use | 1.00 GiB, no restart (LXC) | 1.00 config; 0 resident today | low-medium: reconnect bursts not time-series verified | 2048 MiB |
| Application container A | LXC, 2 cores | 2.00 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 97%, FS 29%; Wave E cur 0.09 GiB | 0.47 GiB | Gate 3 free 86% of 0.50 GiB | no | non-critical application class, low in-guest use | 1.00 GiB, no restart (LXC) | 1.00 config; 0 resident today | low-medium: peak is cache-inclusive | 2048 MiB |
| `<pbs-ct>` backup appliance container | LXC, 2 cores | 2.00 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 98%, FS 12%; Wave E cur 0.32 GiB | 1.99 GiB (at ceiling) | Gate 3 free 97% of 0.50 GiB | no | critical: backup appliance | keep 2.00 GiB; do not shrink | 0 | peak at ceiling says shrink is unsafe; a raise is a separate gate, not proposed | 2048 MiB (unchanged) |
| Overlay/tunnel container B | LXC, 1 core | 0.50 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 94%, FS 47%; Wave E cur 0.06 GiB | 0.50 GiB (at ceiling) | Gate 3 free 98% of 0.50 GiB | no | non-critical tunnel class | keep 0.50 GiB | 0 | peak at ceiling rejects a cut | 512 MiB (unchanged) |
| `<docker-host>` container | LXC, 12 cores | 15.88 GiB | none; swap cfg 15.88 GiB | Gate 3: MemAvailable 95%, FS 33%, 16 nested containers; Wave E cur 1.43 GiB, fresh nested stats sum about 1.6 GiB | 7.28 GiB | Gate 3 free 98% of 15.88 GiB; Wave E swapped 0.39 GiB | yes: nested Docker, inside parent leaf | service stack: medium-high (16 services; Forge stack nested inside, separate authorization required) | conservative 12.00 GiB; extended 8.00 GiB, no restart (LXC) | 3.88 config conservative; 7.88 extended; 0 resident today (cur below both) | medium: 7.28 GiB cache-inclusive peak leaves 0.72 GiB margin at 8.00 GiB; docker build/backup spikes unverified as time series | 16256 MiB |
| Application container B | LXC, 1 core | 0.50 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 94%, FS 39%; Wave E cur 0.06 GiB | 0.17 GiB | Gate 3 free 96% of 0.50 GiB | no | non-critical application class | keep 0.50 GiB | 0 | a 384 MiB cut (+0.13 GiB) is not worth the OOM risk | 512 MiB (unchanged) |
| Package-cache container | LXC, 1 core | 0.50 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 96%, FS 34%; Wave E cur 0.05 GiB | 0.46 GiB | Gate 3 free 97% of 0.50 GiB | no | low: cache class | keep 0.50 GiB | 0 | peak near ceiling rejects a cut | 512 MiB (unchanged) |
| Registry container | LXC, 4 cores | 4.00 GiB | none; swap cfg 23.54 GiB | Gate 3: MemAvailable 82%, FS 4%; Wave E cur 1.54 GiB | 2.92 GiB | Gate 3 free 90% of 16.38 GiB guest-visible; Wave E swapped 1.62 GiB | no | medium-low: registry cache class, FS 4% | extended only: 3.00 GiB, no restart (LXC) | 1.00 config (extended only); 0 resident today | medium: cur+swapped 3.16 GiB already exceeds 3.00 GiB RAM (swap allowance separate); peak 2.92 GiB leaves almost no margin | 4096 MiB |
| Protected Herdr guest (agent pool) | LXC, 16 cores | 37.61 GiB | none; swap cfg 15.88 GiB | inside `NOT VERIFIED` by boundary; Wave E host-level cur 29.91 GiB | 34.04 GiB | Wave E swapped 9.59 GiB (host-level leaf) | agent processes inside leaf; any nested class `NOT VERIFIED` | orchestration pool itself | **DO NOT TOUCH**; unchanged; see Wave C admission below | 0 counted | any cut starves the running agents; admission must come first | 38512 MiB (unchanged, recorded only) |
| Disposable test container | LXC, 2 cores | 2.00 GiB | none; swap cfg 0.50 GiB | Gate 3: MemAvailable 99%, FS 71%; Wave E cur 0.05 GiB | 1.99 GiB (at ceiling) | Gate 3 free 82% of 0.50 GiB | no | non-critical, disposable | keep 2.00 GiB | 0 | idle now, but peak at ceiling during test bursts rejects a cut | 2048 MiB (unchanged) |
| `<truenas-vm>` NAS VM | QEMU, 8 cores | 23.44 GiB | balloon 0 (fixed); no swap cfg | Gate 3: MemAvailable 10.3% (ARC resident), boot FS 2%; Wave D: ARC size 17.69 GiB, target 18.86 GiB; Wave E cur 14.10 GiB (`memhost` 14.12 GiB) | 23.27 GiB | none in guest; Wave E host swapped 2.59 GiB | ARC inside VM allocation; Docker 0 running | critical NAS/NFS | linked only, no standalone proposal: after Wave D rank-1 ARC trial (16 GiB `zfs_arc_max`) passes, a separate gate may set 20.00 GiB | 3.44 config (extended cumulative only, after restart; 0 while balloon stays off and RAM stays 24000 MiB) | high if done first: ARC shrink before VM resize can raise NFS latency; resize without ARC trial is not proposed | 24000 MiB |
| Windows test VM | QEMU, 8 cores (1 socket) | 8.00 GiB | no explicit balloon line; balloon actual = maximum = 8.00 GiB (Wave E) | inside `NOT VERIFIED` (guest-exec disabled, Gate 3); Wave E balloon `freemem` 4.77 GiB host-side | 8.14 GiB (cgroup) | inside `NOT VERIFIED`; Wave E host swapped 0.56 GiB | no | test VM, inside state unknown | **DO NOT TOUCH**; unchanged | 0 counted (balloon could return RAM at runtime in principle, unverified inside) | unknown inside pressure; any balloon cut is blind | 8192 MiB (unchanged) |
| Stopped containers (17: 16 application/service + `<dns-secondary>` candidate) | LXC, 1-8 cores each | 58.91 GiB total (0.50-10.00 GiB each) | none; swap cfg 0.50-2.00 GiB each | config only; inside `NOT VERIFIED` (stopped, not started); resident 0 | n/a (stopped) | `NOT VERIFIED` | `NOT VERIFIED` | mixed; includes the stopped secondary resolver candidate | no change proposed; per-guest review only under a future start gate | 0 (stopped guests hold no resident RAM) | starting one to measure it is a separate mutation gate | per-guest recorded config (unchanged) |

## Aggregate scenarios

Ceiling accounting only. LXC cuts return budget headroom, not resident RAM,
today; the NAS VM cut returns configured RAM only after the Wave D trial and
a guest restart. Balloon caveat: the NAS VM (`balloon: 0`) returns nothing at
runtime at any size, and the Windows VM is the only balloon-adjustable guest
but is `DO NOT TOUCH` with inside state `NOT VERIFIED`, so no balloon
benefit is counted anywhere.

| Scenario | Rows | Configured GiB returned | Restart required |
|---|---|---:|---|
| Conservative | Overlay/tunnel A 2.00->1.00 (+1.00), Application A 2.00->1.00 (+1.00), `<docker-host>` 15.88->12.00 (+3.88) | **5.88 GiB** | no (all LXC ceiling changes) |
| Extended (cumulative) | conservative, plus `<docker-host>` ->8.00 (+4.00 more), Registry 4.00->3.00 (+1.00), `<truenas-vm>` 23.44->20.00 after Wave D rank 1 (+3.44) | **14.32 GiB** | LXC rows no; NAS VM yes (guest restart) |

Rejected on current evidence (0 counted): `<dns-primary>`,
`<pbs-ct>`, Overlay/tunnel B, Application B, Package-cache, Disposable test,
stopped containers, Windows test VM, Protected Herdr guest. Several idle-now
guests (`<pbs-ct>`, Disposable test, Overlay/tunnel B, Package-cache) have
since-boot peaks at or near their ceilings, which is exactly the evidence
that rejects cutting them from a single idle sample.

## Wave C / Wave D links (no activation, no double proposal)

- **Orchestration (Wave C)**: the admission spec in
  [agent-admission-control.md](agent-admission-control.md) (OPS-20) is
  design only, not activated. The Protected Herdr guest row stays
  `DO NOT TOUCH` until that admission gate exists and is proven; a future
  pool ceiling (the spec ties an 8 GiB agent-pool reserve to the host
  budget) is a separate decision after admission, not a cut proposed here.
- **TrueNAS (Wave D)**: [truenas-arc-analysis.md](truenas-arc-analysis.md)
  ranks a 16 GiB `zfs_arc_max` trial first (~1.69 GiB freed inside the
  guest, 0 GiB to the host) and states a follow-on resize to 20480 MiB
  would return 3.44 GiB under its own gate. This table links that sequence
  once, in the extended scenario only. Nothing here re-proposes the ARC
  cap or counts it twice.

## Gated change procedure per proposed row (generic, WAITING APPROVAL)

Preconditions for every row: explicit approval recorded, a current
whole-guest backup verified in PBS coverage, and a fresh cgroup peak read
in the window (a peak above the proposed ceiling cancels that row).
Placeholders are substituted locally, never committed.

| Row | Command shape | Restart? | Verification step | Rollback value |
|---|---|---|---|---|
| Overlay/tunnel A, Application A (`memory: 2048 -> 1024`) | `pct set <ctid> memory=1024` | no | `pct config <ctid>` shows 1024; leaf `memory.max` matches; in-guest `free` healthy for 30 min; no new OOM events in leaf `memory.events` | `pct set <ctid> memory=2048` |
| `<docker-host>` conservative (`16256 -> 12288 MiB`) | `pct set <ctid> memory=12288` | no | as above, plus nested Docker stats sum and a backup window pass with `memory.peak` staying below 12288 MiB; Forge nested stack authorized separately first | `pct set <ctid> memory=16256` |
| `<docker-host>` extended (`12288 -> 8192 MiB`) | `pct set <ctid> memory=8192` | no | only after the conservative step soaks through a docker build and a backup window; cancel if peak exceeds 8192 MiB | `pct set <ctid> memory=16256` |
| Registry, extended only (`4096 -> 3072 MiB`) | `pct set <ctid> memory=3072` | no | leaf `memory.max` matches; registry serves pulls for 30 min with no OOM events; swapped share not rising | `pct set <ctid> memory=4096` |
| `<truenas-vm>`, linked only (`24000 -> 20480 MiB`) | first the Wave D ARC trial in its own gate; then `qm set <vmid> memory=20480` | yes (guest restart; balloon stays 0) | Wave D acceptance thresholds (hit ratios, NFS latency) pass first; after resize, ARC target/ceiling and pool health read back inside the guest under that gate | `qm set <vmid> memory=24000` plus its own restart |

All other rows: no command. Any future Windows balloon change would be
`qm set <vmid> balloon=<MiB>` (runtime, no restart) but is not proposed:
inside state is `NOT VERIFIED` and the row is `DO NOT TOUCH`.

## Explicit NOT VERIFIED / NOT RUN

- In-guest state of the Windows test VM, the Protected Herdr guest inside,
  and all 17 stopped containers: `NOT VERIFIED` (not started, not entered).
- Per-guest anonymous-vs-cache split of `memory.peak`, and any coincident
  peak time series: `NOT VERIFIED`; peaks are since-boot leaf maxima.
- Nested workload classes inside the Protected Herdr guest and any nested
  QEMU beyond the two VMs: `NOT VERIFIED` by boundary / not measured.
- Whether the Docker host peak recurs in backup/build windows: `NOT RUN`
  (no window was induced); the conservative step exists for this reason.
- Wave C admission activation, Wave D ARC trial, every resize and balloon
  change above: `NOT RUN`, `WAITING APPROVAL`.
- Host swap drain and any sysctl/zswap/zram change: untouched, per
  [memory-and-swap-policy.md](memory-and-swap-policy.md).

Status: measurements `PASS` as read-only single samples with the stated
caveats; proposal table design only; host and guest changes `NOT RUN`.
