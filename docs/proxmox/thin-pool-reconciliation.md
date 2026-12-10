# Thin-pool reconciliation: design and measurement only (OPS-21)

Fresh hypervisor-side measurements of the LVM-thin pool, reconciled against
the two earlier readings, plus a threshold and options proposal aligned with
[host-optimization-audit.md](host-optimization-audit.md) and
[agent-admission-control.md](agent-admission-control.md). This document
records measurements and designs approval gates. It authorizes no storage
change: no pool or volume was resized, no snapshot was created or removed,
no guest was entered, and nothing was written on the host.

Issue #25 ([H05: LVM-thin and NVMe I/O health and tuning](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25))
is the parent evidence thread. Its earlier readings are reconciled here,
not repeated as new evidence.

## Method and provenance

| Item | Value |
|---|---|
| Sample window | 2026-12-10, 17:01-17:02 host local time (CET, UTC+1) |
| Access | Read-only SSH to the hypervisor, hypervisor side only. No guest-internal access |
| Commands | `lvs` pool and per-volume fields, `vgs`, `pvesm status`, `df -h` on the host root filesystem |
| Aggregation | Per-volume rows were aggregated on the host. Only counts, sums and one percentage share left the host; no volume name, device path, guest identifier or storage name is recorded in this document |
| Rounding | Sizes are rounded to the nearest GiB. Percentages keep the two-decimal instrument resolution of `lvs` so that deltas and threshold headroom remain computable |
| Exit status | All measurement commands exited 0 in the sample window |

## 1. Fresh measurements

| Quantity | Fresh value |
|---|---|
| Thin-pool capacity | 816 GiB |
| Thin-pool data usage | 75.06% |
| Thin-pool data allocated (physical) | 613 GiB |
| Thin-pool data unallocated inside the pool | 204 GiB |
| Thin-pool metadata usage | 2.66% |
| VG total size | 953 GiB |
| VG free extents | 8 GiB |
| Host root filesystem (`df -h` on `/`) | 94 GiB total, 18 GiB used, 72 GiB available, 20% used |
| `pvesm status` for the thin storage type | 75.06% used, matching the `lvs` pool row |

Per-volume figures, aggregated by role and count only. "Allocated" for a
thin volume is estimated as virtual size times that volume's own
`data_percent`, read from `lvs`. The estimate cross-checks against the pool
figure: the per-volume estimates sum to the same 613 GiB as the pool-level
allocation (816 GiB at 75.06%), within rounding.

| Aggregate | Value |
|---|---|
| Top-level thin volumes | 34 |
| Sum of their virtual sizes | 864 GiB |
| Sum of their estimated allocations | 613 GiB |
| Sum virtual as a share of pool capacity | 106% (864 GiB against an 816 GiB pool) |
| Allocated as a share of sum virtual | 71% |
| Largest single allocation | 229 GiB estimated allocated, 37% of the pool's physical allocation (share only; the volume is not identified here) |
| Largest single virtual size | 237 GiB |
| Thin volumes with a snapshot origin | 0 at sample time |
| Linear volumes (host root, swap and similar) | 3 volumes, 128 GiB summed |
| Total logical volumes by segment type | 34 thin, 1 thin pool, 3 linear |

Two accounting notes:

- Summed virtual size (864 GiB) exceeds pool capacity (816 GiB). That is
  normal thin overcommit: the pool fails only when physical allocation
  reaches 100%, not when the sum of virtual sizes does. The binding
  quantities are the 613 GiB allocated and the 204 GiB still unallocated
  inside the pool.
- `pvesm status` listed the thin storage reporting the same 75.06% figure
  more than once at identical values. It is counted once here; identical
  alias lines must never be added together.

## 2. Reconciliation against the prior readings

| Reading | When | Data% | Metadata% | VG free |
|---|---|---|---|---|
| [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md) | 2026-12-08, time of day not recorded there | 81.95% | not recorded there | not recorded there |
| [host-optimization-audit.md](host-optimization-audit.md) audit batch | Timestamp for the pool figure not stated in that document | 75.02% | 2.66% | 8 GiB (2049 extents) |
| Issue #25 fresh baseline comment | 2026-12-10, 12:45-12:50 CET, one measurement window | 75.05% | 2.66% | 8 GiB |
| This ticket (fresh sample) | 2026-12-10, 17:01-17:02 CET | 75.06% | 2.66% | 8 GiB |

Verdict:

- The 81.95% reading was not reproduced. Every later source, including two
  independent `lvs` reads and `pvesm status` in the issue #25 baseline
  window and again in this sample, puts the same 816 GiB pool at
  75.02-75.06%. The 81.95% figure stays `NOT VERIFIED`: a transient
  allocation since released, a different metric, and a recording error are
  all still possible, and no surviving evidence distinguishes them. It is
  excluded from any growth-rate calculation. If it were treated as real,
  the pool would have shed about 56 GiB (6.89 points) between 2026-12-08
  and this sample with no recorded deletion to explain it, which is
  itself evidence against using it as a trend point.
- Between the reproduced readings there is no measurable growth. From
  75.05% at 12:45-12:50 CET to 75.06% at 17:01 CET the change is 0.01
  points, exactly one step of `lvs` reporting resolution (0.01 points of
  this pool is about 0.08 GiB). That is measurement resolution, not a
  growth signal. The audit batch value of 75.02% differs by only 0.04
  points in total, and its exact timestamp is not recorded, so no rate can
  be computed from it either.
- Metadata is unchanged at 2.66% across the audit batch, the issue #25
  baseline and this sample. VG free extents are unchanged at 8 GiB across
  all three reproduced readings.

Days-to-full estimate: **NOT ESTIMABLE from two points.** The only
reproduced pair of points is one same-day pair whose delta sits at
instrument resolution. Extrapolating it (0.01 points in about 4.2 hours
would give roughly 350 days to the 95% Stop row, about 436 days to
100%) is rejected: guest writes on this
host are bursty (backups, updates, large writes), a same-day delta at
resolution captures none of that cycle, and a linear extrapolation would
present noise as a forecast. A defensible rate needs repeated samples over
weeks, spanning backup and update cycles, at a cadence such as the one
proposed in section 4.

## 3. Five quantities that must not be conflated

| Quantity | What it is | Fresh value | What it is not |
|---|---|---|---|
| Thin-pool physical allocation | GiB actually written into the pool's data area, shared blocks counted once | 613 GiB of 816 GiB (75.06%) | Not a sum of virtual sizes, and not guest filesystem usage |
| Thin-pool metadata usage | Share of the pool metadata area mapping allocated chunks | 2.66% | Not data usage. Metadata exhaustion is a separate failure mode with its own thresholds |
| VG free extents | Unallocated extents in the volume group, usable for new volumes, snapshots of linear volumes, or growing the pool | 8 GiB of 953 GiB | Not pool headroom. The pool holds 204 GiB unallocated internally, but the pool itself can grow by at most these 8 GiB without freeing extents elsewhere |
| Per-volume virtual size | The size presented to each guest, summed here in aggregate | 864 GiB summed over 34 top-level thin volumes (106% of pool capacity) | Not physical consumption. A volume's estimated allocation is its virtual size times its own allocation share (71% summed) |
| Guest filesystem usage | Bytes used inside each guest's own filesystem | `NOT VERIFIED`: needs guest authorization and guest-side reads, which this ticket forbids | Not derivable from `lvs`. A thin volume allocated at 99% of its virtual size proves the guest wrote blocks across nearly all of its virtual disk; it does not prove the guest filesystem is 99% full, and it is not a pool problem by itself |

The host root filesystem line (`df -h` on `/`: 18 GiB used of 94 GiB) is a
sixth, separate figure: it measures the linear root volume on the same VG,
not the thin pool.

## 4. Thresholds, headroom and the cheapest monitoring set

The thresholds below are the thin-pool rows already defined in
[agent-admission-control.md](agent-admission-control.md), the H07/OPS-20
admission spec. They are not re-derived here. Admission gates new agent
starts only; it never terminates running work, and the spec is not
activated by this document.

| Signal | Throttle (>=) | Stop (>=) | Fresh | Headroom to Throttle | Headroom to Stop |
|---|---|---|---|---|---|
| Thin-pool data | 85% | 95% | 75.06% | 9.94 points, about 81 GiB of physical allocation | 19.94 points, about 163 GiB |
| Thin-pool metadata | 60% | 80% | 2.66% | 57.34 points | 77.34 points |

Metadata headroom is stated in points only: the metadata area size in GiB
was not recorded in this sample (`NOT VERIFIED`), so a GiB headroom for
metadata must not be invented from the data percentage.

Current state on these signals alone: below Throttle on both data and
metadata, so the thin-pool rows would not constrain admission today. Note
that 81 GiB to Throttle is the pool-internal budget. The VG constraint is
tighter for expansion: only 8 GiB of VG extents are free, so the pool
cannot be grown by more than 8 GiB unless extents are freed elsewhere in
the VG. Those are different limits and must be alarmed separately.

Cheapest monitoring proposal (design only, no deployment in this ticket):

- Sample with the existing collector cadence: the daily host collector
  that already runs `/usr/local/bin/disk-health.sh` from cron at 06:17
  (see [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md)). Add
  two read-only reads to that same run, producing one log line per day:
  `lvs --noheadings -o data_percent,metadata_percent -S "segtype=thin-pool"`
  and `vgs --noheadings -o vg_free`. Measured cost in this session: both
  commands together took 0.11 s wall time on the host. No new daemon, no
  new timer.
- Daily samples are the right cadence for the trend and days-to-full
  question in section 2: they span backup and update cycles in about a
  week of points, which the current two same-day points do not. Alarm on
  the admission rows only: a daily line at or above 85% data (or 60%
  metadata) is the Throttle proposal, at or above 95% data (or 80%
  metadata) the Stop proposal. No new threshold values are introduced.
- The admission spec's 10-second telemetry cadence is a separate,
  scheduler-side proposal in its own repository and is not deployed. If
  it is ever activated under its own approval gate, the cheapest correct
  input is the same single `lvs` thin-pool read, taken inside the
  admission check. It must not be layered onto the daily collector, and
  the daily collector must not be presented as satisfying the 10-second
  freshness rule.

## 5. Options if growth continues

Each option is a separate approval gate. None is approved by this
document, and none was executed for OPS-21.

### Option A: Expand the thin pool into VG free extents

- Gate: a dedicated storage-change ticket with the current pool size,
  allocation and VG free recorded immediately before the change, plus a
  maintenance window decision. The resize operation itself is out of
  scope here and was not run.
- Value limit on today's numbers: only 8 GiB of VG extents are free, so
  this option buys at most about 8 GiB (roughly 1% of pool capacity)
  unless extents are first freed elsewhere in the VG. On its own it does
  not materially change the 81 GiB budget to Throttle; it mainly removes
  the expansion ceiling slightly.
- Rollback: a grown pool can be shrunk back only if physical allocation
  is below the target size at shrink time. If guests allocate into the
  added space first, the shrink becomes impossible without deleting
  data. The rollback value to record before any growth is therefore the
  pre-change pool size (816 GiB), and growth should not be treated as
  freely reversible.

### Option B: Thin snapshot cleanup audit

- Gate: an audit-only ticket first, authorized to enumerate snapshot
  volumes by role, age and owning guest pattern. Deletion, if the audit
  proposes any, is a second ticket. No snapshot is deleted on the basis
  of this document.
- Today's evidence for scope: at sample time, 0 of the 34 thin volumes
  carried a snapshot origin, so no thin-snapshot allocation was visible
  in this sample. That does not prove snapshots never exist on this host:
  backup-time snapshots are transient by design and would not appear in
  this sample. Guest-internal snapshots (for example on network-backed
  storage) are outside hypervisor `lvs` visibility and outside this
  option entirely.
- Rollback: a deleted snapshot is not recoverable. The rollback for the
  audit stage is "no change made"; for any later deletion stage the
  pre-condition must be a verified backup of the affected guest taken
  before deletion, recorded in that later ticket.

### Option C: Guest right-sizing

- Gate: guest-by-guest authorization. Reducing a guest's virtual disk
  requires shrinking the guest filesystem first, from inside the guest,
  under a ticket naming that guest. This ticket authorizes no
  guest-internal access, so no candidate guest is named here.
- Scope reasoning, aggregate only: summed virtual size is 106% of pool
  capacity and the largest single virtual disk is 237 GiB with an
  estimated 229 GiB allocated (37% of all physical allocation). Where a
  guest's filesystem usage (not yet verified, section 3) is far below
  its virtual size, right-sizing reduces future allocation claims, not
  current physical use, because unallocated virtual space consumes no
  pool space today. Trim or discard behaviour inside guests determines
  whether freed guest blocks return to the pool; that is `NOT VERIFIED`
  per guest.
- Rollback: a shrunk virtual disk cannot be regrown into guest-visible
  free space unless the guest filesystem is grown again from inside, and
  capacity cut before data is moved is unrecoverable without a backup
  restore. Each guest change therefore needs its own pre-change backup
  verification in its own ticket.

## 6. NOT VERIFIED list

- The 2026-12-08 reading of 81.95%: not reproduced by any later source;
  cause (transient allocation, different metric, or recording error)
  `NOT VERIFIED`. Excluded from trend and rate calculations.
- Days-to-full: `NOT ESTIMABLE` from the two reproduced same-day points.
  No defensible allocation growth rate exists yet.
- Guest filesystem usage for every guest: `NOT VERIFIED`. Needs explicit
  guest authorization and guest-side reads; hypervisor `lvs` data cannot
  substitute for it.
- Per-guest discard/trim behaviour and whether freed guest blocks return
  to the pool: `NOT VERIFIED`.
- Metadata area size in GiB, and therefore metadata headroom in GiB:
  `NOT VERIFIED` (headroom is stated in percentage points only).
- That no thin snapshots exist outside this sample instant: only the
  sample-time count (0 by origin) is verified. Transient backup-time
  snapshots and guest-internal snapshots are `NOT VERIFIED` by this
  method.
- The exact timestamp of the audit batch pool reading (75.02%) and of the
  2026-12-08 reading (81.95%): not recorded in their documents, so no
  interval or rate involving them is verified.
- Whether the monitoring addition proposed in section 4 (two reads in
  the daily collector run) is installed or alerting on the host:
  `NOT RUN` by design. This ticket is measurement and design only.
- I/O latency effect of pool occupancy, and any scheduler or queue
  tuning: not measured here, `NOT RUN`. Issue #25 keeps that question
  open separately.

## Verification for this document

Run from the repository root:

```bash
git diff --check
bash scripts/checks/privacy-scan.sh docs/proxmox/thin-pool-reconciliation.md docs/proxmox/README.md
```

Plus the Markdown relative-link check from
[CONTRIBUTING.md](../../CONTRIBUTING.md): every relative link in every
Markdown file must resolve to an existing file. Results are reported in
the ticket summary, not asserted here before they are run.
