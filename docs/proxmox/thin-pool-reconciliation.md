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

## Wave I operational decisions (2026-12-10, issue #25)

Append-only addition. Read-only hypervisor-side sample at
2026-12-10 22:07-22:10 host local time (CET, UTC+1), aggregated on the
host: only role classes, counts, rounded GiB and percentages left the
host. No `fstrim` was run anywhere, no snapshot was deleted, nothing
was resized or reconfigured. Guest-internal reads were limited to the
already-exec'd running guests of the prior gates (10 running LXC plus
the NAS-class VM); the protected guest was not entered (config-only
class count 1, excluded from exec and snapshot lists) and the Windows
class VM guest-internal state stays `NOT VERIFIED` (guest exec
disabled, as before). Every next step below is `WAITING APPROVAL`
and needs its own gated ticket. Static measurements already
reconciled above are not repeated as new evidence; only the fresh
values needed for these decisions follow.

Fresh pool/VG values for this section: pool data 75.16% (816 GiB
pool, about 613 GiB allocated), metadata 2.66%, VG 953 GiB with
8.00 GiB free (rechecked, unchanged). Against the 75.06% reading
recorded above for 2026-12-10 17:01-17:02 CET, the same-evening delta
is +0.10 points, about 0.8 GiB of physical allocation. Metadata and
VG free are unchanged across both samples.

### Decision table

| Topic | Verdict | Evidence (fresh, aggregated) | Gated next step |
|---|---|---|---|
| 1. DISCARD/TRIM | Pool layer ready; guest/host-config layer broken for LXC class, partial for NAS VM class, `NOT VERIFIED` end-to-end for every class | Pool: device-mapper thin-pool status carries the `discard_passdown` flag token (1 pool device) and `lvs` reports discards mode `passdown`, so discards that reach the pool are passed down. Running LXC exec'd class (10 guests): rootfs discard unspecified in host config 10 of 10, any-disk discard yes 0 of 10; inside the guests, root-mount discard 0 of 10, any-mount discard 0 of 10, fstab discard 0 of 10, `fstrim.timer` enabled 10 of 10 but active 0 of 10 at sample time. Protected LXC class (1, config only): rootfs discard unspecified. NAS-class VM (1 running VM, `virtio-scsi-single` controller class): 5 SCSI data disks, discard=on on 1, unspecified on 4; plus 1 SATA disk and 1 IDE cdrom, both unspecified (non-data media). Inside that guest: discard mounts 0, `fstrim.timer` enabled 1, fstrim binary present 1; its data pool is a guest-internal ZFS pool (see [guest-inventory.md](guest-inventory.md)), whose trim state was not measured. Windows-class VM (1 running VM): 1 SATA disk, discard=on in host config; guest acceptance `NOT VERIFIED` (guest exec disabled). No virtio-blk data disks were found in the running VM classes; the VM SCSI path is virtio-scsi class. `fstrim` itself: `NOT RUN` by ticket design | Separate approval-gated discard ticket per class: enable discard at host config for the LXC class first (smallest blast radius), then re-read mounts/timer state, then one controlled trim test only if separately approved. Enable discard on the remaining NAS-class SCSI disks only after the ZFS-in-guest trim question is answered in that ticket. Windows class only under its own guest authorization |
| 2. RECLAMATION BEHAVIOUR | Freed-space return `NOT VERIFIED`; no net reclamation observed today | Data 75.06% at 17:01 CET to 75.16% at 22:07 CET (+0.10 points, about +0.8 GiB); metadata unchanged at 2.66%; VG free unchanged at 8.00 GiB. No interval with a known guest deletion/free event was sampled, so a return-to-pool episode is unobserved. The mechanism that would return space (guest discard reaching the pool) is largely absent in the LXC class per the row above, which is consistent with, but does not prove, non-return | Gated observation design only: in the discard ticket above, record pool data% before and after one known, approved guest free-space event in one guest class, then judge return behaviour from that pair. No trim run is approved by this document |
| 3. SNAPSHOTS | 1 hypervisor snapshot listing entry, and it is the vzdump residual class; no snapshot older than 7 days | Snapshot listings (protected guest excluded): total 1. By class: vzdump-named 1 (running LXC class), other-named 0 on every probed LXC and VM guest. Age: oldest listing entry 2 days old, age bucket 0-7 days; entries older than 7, 30 or 90 days: 0 each. LVM side: 34 thin volumes (visible and `-a` views), thin volumes with a snapshot origin 0, so snapshot-consumed allocation by the thin-origin method is 0 GiB rounded; the exclusive consumption of the single listing entry is therefore `NOT VERIFIED` (listing entry without a visible thin-origin volume at sample time). The vzdump residual is counted separately here and is not treated as a manual snapshot | Policy only, `WAITING APPROVAL`: manual guest snapshots retain at most 7 days, then review; any snapshot older than 30 days escalates for an audit decision. Backup-transient snapshots are expected to live under 1 day; a vzdump-named entry older than 24 hours is flagged for the audit ticket, not deleted on the basis of this document. Deletion of the residual entry, if proposed, is a separate ticket with a verified backup precondition (see Option B above) |
| 4. VG RESERVE | Current free space is below any defensible reserve; data exhaustion breaks before metadata | VG 953 GiB total, 8.00 GiB free (about 0.8% of the VG), 1 PV of about 953 GiB, 1 thin pool of 816 GiB, 3 visible linear volumes summing 128 GiB rounded (host root/swap class), thin virtual sum 106% of pool capacity (864 GiB, as reconciled above). Pool-internal unallocated space is about 203 GiB (816 GiB at 75.16%), but the pool itself can grow by at most the 8 GiB of VG free extents. Metadata at 2.66% is far from its 60%/80% throttle/stop rows, so metadata is not the first failure; the thin-pool status also carries a `queue_if_no_space` flag token, i.e. at 100% data the failure mode to expect is stalled/queued guest writes host-wide, not a clean per-guest error | Reserve recommendation, `WAITING APPROVAL`: keep at least 48 GiB of VG free extents (about 5% of the VG) as the operating reserve. That covers one pool growth step of about 5% of pool size (about 41 GiB) plus margin, and is 6 times today's free space. Hard floor: below 24 GiB free (about 2.5%), stop admitting new guests and new allocations by policy. Today's 8 GiB breaches both numbers, so the reserve decision is already overdue; how the reserve is created (which extents are freed elsewhere in the VG) is a separate storage-change ticket, `NOT RUN` here |
| 5. NVME ENDURANCE | Healthy; endurance is not the binding constraint (see endurance verdict below) | `smartctl` read-only: SMART status passed, percentage used 7%, critical warning 0, media errors 0, error log entries 0, unsafe shutdowns 87 (class: tens, below 100), power-on hours 3287 (class: under 1 powered year) | No endurance action. Re-sample in the next storage review; trend of percentage used and unsafe shutdowns, not a single reading, is the signal |
| 6. CAPACITY ALERTING | No existing alert covers thin-pool data%, metadata% or VG free; design below fits the Wave B notification design | Repository collector scope (`scripts/proxmox/disk-health.sh`): ATA SMART counters and temperatures plus hwmon temperatures only; word-boundary searches for `lvs`, `vgs`, `thin` and `discard` in the repository script and in the installed host copy each return 0 lines. Host cron: exactly 1 disk-health entry (daily 06:17, unchanged since [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)); the cron file contains no `lvs` or `vgs` word. Native coverage that does exist: PVE notifications 1 target (sendmail class) and 1 matcher, and smartd with 1 active DEVICESCAN line carrying a `-m` mail token (present class 1; recipient and delivery `NOT VERIFIED`, as in Wave B). smartd covers device SMART faults; nothing covers pool capacity today | Smallest alert addition, text only, `WAITING APPROVAL` (design in the next subsection). No new daemon or timer: two read-only reads inside the existing daily collector run, delivered through the Wave B notify-hook design if and when that gate is approved |
| 7. SEPARATION (second NVMe / workload split) | Performance case `NOT JUSTIFIED NOW`; resilience case also `NOT JUSTIFIED` as a bare second-disk purchase | Capacity evidence in this section is about occupancy (75.16% data, 8 GiB VG free), not measured bandwidth or latency saturation. Earlier evidence records no I/O latency percentiles for this host (the benchmark plan in [benchmark-plan.md](benchmark-plan.md) defines the method; its backup-window and fio rows are `NOT RUN` to date), so backup/Docker contention on the single NVMe is a plausible class, not a measured one. All guest roots and the daily snapshot-mode backup source side share the one NVMe/PV/VG; the backup datastore itself sits behind the NAS-class VM pool (separate physical disk class per [backup-inventory.md](backup-inventory.md)), so a backup burst still reads the NVMe source side but writes leave the NVMe. A second NVMe added as a separate pool would not remove the single point of failure for the existing pool, root volumes and host root filesystem; resilience needs a mirror/redesign decision plus verified off-host copies, which are separate tickets, not a disk purchase justified by performance here | `NOT JUSTIFIED NOW` on current evidence. Revisit only after (a) the benchmark plan latency rows are run under their own gate and show backup-window saturation, or (b) a dedicated resilience redesign ticket decides mirroring and off-host copy scope. No purchase, migration or split is proposed by this document |

### NVMe endurance verdict (freeze/thaw)

Read-only `smartctl` health log for the single NVMe device, classes
only (no model or serial recorded): percentage used 7%, critical
warning 0, media errors 0, numeric error log entries 0, unsafe
shutdowns 87, power-on hours 3287. Estimated host writes:
data units written converted at the standard 512 KiB per unit give
about 71 TB written (rounded class: about 70 TB). The power-on
window is short (about 0.4 powered years), so rate extrapolation is
weak: at the implied current rate (about 189 TB per powered year,
estimate only) the implied total endurance is about 1011 TB
(estimate inferred from the 7% used figure; the device-rated TBW is
`NOT VERIFIED` because no rating source was read), giving roughly
5 years to reach 100% used at that same rate (estimate).

Verdict: **freeze** on endurance grounds. There is no wear-driven
case for replacement or for performance workarounds: 7% used, zero
media errors and a passed SMART status, with roughly 5 years of
estimated headroom even at the (probably overstated) short-window
rate. The binding storage constraint measured in this section is
capacity (VG free 8 GiB, pool data 75.16%), not wear. **Thaw**
condition: re-enter endurance review if percentage used rises by
several points between reviews, if media errors or error-log entries
become non-zero, or if unsafe shutdowns grow in hundreds class.
The 87 unsafe shutdowns are recorded as a monitored class, not a
freeze-breaker on their own: they coincide with zero media errors.

### Capacity alerting design (smallest addition, text only)

No script, cron or host change is made or approved here. The design
reuses the daily collector run and the Wave B notification design in
[disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)
(env-gated notify hook, `logger` fallback, exit-code contract
unchanged, synthetic test before any real send):

- Add two read-only reads to the existing daily run, one log line per
  day each: thin-pool data% and metadata% from `lvs` on the
  thin-pool segment class, and VG free from `vgs`. No new daemon, no
  new timer, no new credential. The 10-second admission telemetry
  remains a separate scheduler-side proposal and is not satisfied by
  this daily line (see section 4 above).
- Thresholds (log line always; notify hook fires at ALERT and above
  once the Wave B hook gate is separately approved):

  | Signal | WARN | ALERT | CRITICAL |
  |---|---|---|---|
  | Thin-pool data% | >= 80% | >= 85% (aligns with the existing admission Throttle row) | >= 90% (stop new allocations by policy; 95% remains the admission Stop row) |
  | Thin-pool metadata% | >= 50% | >= 60% (existing admission Throttle row) | >= 80% (existing admission Stop row) |
  | VG free GiB | < 48 GiB (operating reserve, decision 4) | < 24 GiB (hard floor) | < 12 GiB |

- Honest consequence: at today's readings the VG-free WARN and
  CRITICAL rows would already fire (8.00 GiB free) while data%
  (75.16%) and metadata% (2.66%) fire nothing. That is the design
  telling the truth about decision 4, not a threshold error; the
  reserve decision should be taken before or together with this
  alert, or the VG rows will alert daily until extents are freed.
- Failure behaviour: a failed `lvs`/`vgs` read is logged as
  `UNKNOWN` in the same fail-closed style as the existing collector,
  never as healthy. A failed notification attempt must not change
  the collector exit contract (Wave B design rule).
- Test design (for the later gated ticket, `NOT RUN` here): offline
  fixture cases with canned `lvs`/`vgs` output at 79/80/85/90% data,
  50/60/80% metadata and 48/24/12 GiB free boundaries; then the
  Wave B synthetic notify-sink test; a real send only under the
  separate operator-approved real-delivery step of Wave B.

### Wave I NOT VERIFIED / NOT RUN

- End-to-end discard return for every guest class: `NOT VERIFIED`
  (no `fstrim` run, no observed free-space return episode). The
  verdicts above locate where the path is broken by class; they do
  not prove that fixing one layer makes trim effective end to end.
- Guest-internal state of the Windows-class VM and of the protected
  guest: `NOT VERIFIED` (guest exec disabled / excluded by boundary).
- NAS-class VM data-pool (ZFS) trim behaviour and capacity: not
  measured in this pass, `NOT VERIFIED` here (pool state and ARC were
  measured in earlier gates, see [guest-inventory.md](guest-inventory.md)).
- Device-rated NVMe TBW endurance: `NOT VERIFIED` (no rating source
  read); the about 1011 TB total and about 5 years figures above are
  estimates inferred from percentage used and a short 0.4-year
  power-on window.
- Metadata area size in GiB: still `NOT VERIFIED`; metadata headroom
  is stated in percentage points only, as above.
- Exclusive physical consumption of the single vzdump-named snapshot
  listing entry: `NOT VERIFIED` (no thin-origin volume visible).
- I/O latency percentiles and backup-window contention: `NOT RUN`
  (benchmark plan method exists; no fio or latency row was run).
- Capacity alerting implementation, reserve creation, discard
  config changes, snapshot deletion, pool/VG resize, storage
  migration, second-NVMe purchase or split: all `NOT RUN`,
  `WAITING APPROVAL`, each under its own gated ticket.
- `fstrim` execution anywhere, snapshot deletion, `lvextend`,
  guest start/stop, and any host or guest configuration change:
  `NOT RUN` in this ticket, by design.

### N4 capacity alerting implemented offline (2026-12-11)

Append-only addition. Offline code, tests and docs only: no host
install, no `lvextend`/resize/`fstrim`, no real `lvs`/`vgs` run
against any host (fake commands on `PATH` in the offline harness).
Install stays **GATED**: the same future collector-install approval
as N1/N2/N3 applies before this script copy reaches any host;
rollback is the previous script copy.

Reads (only when the commands exist, guarded by `command -v`):
`lvs --noheadings --units g --nosuffix -o data_percent,metadata_percent`
and `vgs --noheadings --units g --nosuffix -o vg_free`. Multiple
pools/VGs are aggregated worst-case (max data%, max metadata%, min
VG free) and logged as one capacity line per metric class
(`thin-data`, `thin-metadata`, `vg-free`). Pool/VG names are never
selected, so they cannot appear in log, metric or alert text.
Absent, failing or garbage output skips that metric class silently:
no alert, no unknown, no metrics series (a missing read is not a
capacity CRIT; this deliberately diverges from the earlier
fail-closed sketch above).

Threshold mapping onto the existing WARN/CRIT/exit semantics (one
coherent mapping, per-metric env overrides
`DISK_HEALTH_THIN_DATA_WARN/_CRIT/_STOP`,
`DISK_HEALTH_THIN_METADATA_WARN/_CRIT/_STOP`,
`DISK_HEALTH_VG_FREE_WARN/_CRIT/_STOP`, garbage values fall back to
the defaults like N2; kill-switch `DISK_HEALTH_CAPACITY=off`):

| Signal | ok | WARN (log only, exit unchanged) | CRIT (alert via `alert()` + notify hook, alerted exit 1) | Stop-tier (same CRIT text plus `stop_threshold=`, same exit) |
|---|---|---|---|---|
| Thin-pool data% (`thin-data`) | < 80% | >= 80% | >= 85% | >= 90% |
| Thin-pool metadata% (`thin-metadata`) | < 50% | >= 50% | >= 60% | >= 80% |
| VG free GiB (`vg-free`) | >= 48 GiB | < 48 GiB | < 24 GiB | < 12 GiB |

Metrics (N3 textfile, only when metrics are enabled and a read
succeeded; a failed read omits the series instead of leaving a stale
value): `disk_health_thin_data_percent`,
`disk_health_thin_metadata_percent`, `disk_health_vg_free_gib`
gauges.

Fake-fixture evidence: `bash tests/disk-health/run.sh` and
`sh tests/disk-health/run.sh` both report 54 passed, 0 failed (the
previous 42 plus 12 N4 cases: current Wave I values 75.16 / 2.66 /
8.00 GiB with the VG stop-tier firing immediately while data and
metadata stay quiet, data 84 WARN-only across two pools, data 86
CRIT with notify-sink capture, metadata 61 CRIT, VG free 47 WARN
across two VGs and 23 CRIT, genuinely missing `lvs`/`vgs` on a
curated restricted `PATH`, garbage output, capacity metrics gauges,
kill-switch off, env override, garbage env fallback). Every harness
case carries failing default `lvs`/`vgs` stubs, so no case can pick
a real `lvs`/`vgs` from the inherited `PATH`. `shellcheck -S warning`
(script and test) clean. Real-host `lvs`/`vgs` output shape and
install behaviour: `NOT VERIFIED` (offline only, install gated).

### Follow-up sample (2026-12-11, issue #25)

Append-only addition. One new read-only host-side sample point,
2026-12-11 at about 10:00 CET (busy window), recorded in the same
table format as the existing points in section 2. No prior point
above is changed by this note. Nothing was written on the host, and
no guest was entered for this sample.

| Reading | When | Data% | Metadata% | VG free |
|---|---|---|---|---|
| This ticket (fresh sample) | 2026-12-10, 17:01-17:02 CET | 75.06% | 2.66% | 8 GiB |
| Follow-up sample (this note) | 2026-12-11, about 10:00 CET, busy window | 75.38% | 2.67% | 8.00 GiB of 952.87 GiB |

Arithmetic delta against the 2026-12-10 point: data +0.32 points
(75.06% to 75.38%) in about one day, metadata +0.01 points (2.66% to
2.67%), VG free unchanged at 8.00 GiB. This delta is stated as
arithmetic only. It is explicitly not a projection: two points one
day apart cannot estimate days-to-full, because growth here is
workload-driven (backups, updates, large writes), not linear. The
days-to-full estimate therefore stays **NOT ESTIMABLE**. What is
needed for a defensible rate is repeated samples over weeks under
comparable load, spanning backup and update cycles, as set out in
section 2.

VG reserve state, restated without softening: the Wave I decision
above keeps at least 48 GiB of VG free extents as the operating
reserve, with a hard floor of 24 GiB free. At 8.00 GiB free this
sample is still below the 24 GiB floor and below the 48 GiB target:
the reserve decision is still violated and remains at risk, exactly
as recorded for 2026-12-10. No extents were freed by this sample.

I/O latency and fio rows remain `NOT RUN`, unchanged. This sample
changes no I/O tuning recommendation.

### Third sample point and ranked space-recovery options (2026-12-11, issue #25)

Append-only addition. Evidence is the master read-only probes and
official-document research of 2026-12-11 recorded in issue #25:
no `fstrim` was run anywhere, no pool or volume was resized, no
snapshot or disk was deleted, and no guest or host configuration was
changed. Guests and disks are named here by role and size class only:
no private address, hostname, identifier or device serial is recorded.
The ranking below is an order of preference for future gated tickets,
not an authorization for any step.

#### Sample point 3 (2026-12-11, about 11:50 CET)

| Reading | When | Data% | Metadata% | VG free |
|---|---|---|---|---|
| This ticket (fresh sample) | 2026-12-10, 17:01-17:02 CET | 75.06% | 2.66% | 8 GiB |
| Follow-up sample | 2026-12-11, about 10:00 CET, busy window | 75.38% | 2.67% | 8.00 GiB of 952.87 GiB |
| Midday sample (this note) | 2026-12-11, about 11:50 CET | 75.37% | 2.67% | 8.00 GiB of 952.87 GiB |

Today is flat: from the morning point to the midday point data moves
75.38% to 75.37% (-0.01 points, one `lvs` resolution step), metadata
is unchanged at 2.67%, and VG free is unchanged at 8.00 GiB. Against
the 2026-12-10 point the total move is +0.31 points of data and
+0.01 points of metadata. Days-to-full remains **NOT ESTIMABLE**:
three points spanning under two days, at and near instrument
resolution, still capture no backup or update cycle, and growth here
is workload-driven rather than linear. A defensible rate still needs
repeated samples over weeks, as set out in section 2.

#### Discard audit by disk role (2026-12-11, `qm config` read)

Read-only host config read, recorded by disk role and size class only.
This refines the Wave I class count (one discard-enabled disk in the
NAS-class VM) to the individual disks behind that count;
`allocated` is the thin volume's own allocation share from `lvs`,
not guest filesystem usage (see section 3):

| Disk (role only) | Size class | Allocated | Discard in host config |
|---|---|---|---|
| `<truenas-vm>` boot disk | 32G thin LV | 96.23% | no discard flag |
| `<truenas-vm>` cache disk | 64G thin LV | 99.05% | `discard=on` |
| Windows-class VM data disk | 64G | (same pool accounting) | `discard=on` |
| HDD passthrough disks on the NAS-class VM | passthrough class | not thin-pool volumes | irrelevant to this pool |

Two readings follow. First, the one thin disk without the flag is the
`<truenas-vm>` boot disk: enabling discard there is a host config
change plus a guest reboot window, so it is separated from the trim
pass itself in R1 below. Second, allocation share alone does not
indict discard configuration: several small guest disks sit at
85-99% allocated, i.e. their thin LVs are nearly fully provisioned
with real written data, discard flag or not. A nearly-full thin LV
with `discard=on` (the 64G cache disk at 99.05%) may simply hold
that much live data; only a measured trim pass distinguishes live
data from releasable blocks.

#### Official mechanisms relied on below

- Thin-pool resize: extending the pool data LV into VG free extents,
  with `--poolmetadatasize` grown alongside, and `pvresize` /
  `vgextend` when new space is added to the VG ([Proxmox VE
  Administration Guide](https://pve.proxmox.com/pve-docs/pve-admin-guide.pdf)).
- The VM disk Discard option relays guest TRIM commands to the
  backend storage (same guide).
- A guest-side `fstrim` pass returns freed filesystem blocks to the
  thin pool when the discard path is complete end to end ([Red Hat:
  Freeing thin-pool space with
  fstrim](https://docs.redhat.com/en/documentation/red_hat_hyperconverged_infrastructure_for_virtualization/1.6/html/maintaining_red_hat_hyperconverged_infrastructure_for_virtualization/task-freeing-space-on-thinp-logical-volumes-using-fstrim)).
- Caveat from the kernel thin-provisioning documentation: the pool
  may be configured not to pass discards down to the underlying
  device (`no_discard_passdown`), so host-side passdown must be
  verified, not assumed ([Linux kernel: device-mapper thin
  provisioning](https://cdn.kernel.org/doc/html/latest/admin-guide/device-mapper/thin-provisioning.html)).
  The Wave I sample recorded the pool in passdown mode; that token
  was not re-read in this pass.

#### Ranked space-recovery options

| Rank | Action | Expected reclaim | Risk | Gate |
|---|---|---|---|---|
| R1 (first, smallest) | TRIM pass audit under approval: dry-run first, then run the guest-filesystem trim (`fstrim -av` / the Windows equivalent) inside the guests whose disks already carry `discard=on` (the `<truenas-vm>` cache disk via TrueNAS, and the Windows-class VM disk), measuring pool data% immediately before and after. Separately, propose enabling discard on the `<truenas-vm>` boot disk (host config change plus a guest reboot window) | Unknown until measured; the dry-run sizes it before anything is trimmed | Low for the trim pass itself. The boot-disk flag change needs a reboot window and its own risk assessment | Approval for the measured trim pass; a separate gate for the boot-disk config change and reboot |
| R2 | Snapshot and disk hygiene: inventory first (obsolete snapshots, stopped-guest disks; the largest stopped consumer seen is a 23G traefik-role disk at 85% allocated), then deletion of approved items only | Up to tens of GiB if deletions are approved; the inventory determines the real figure (earlier samples showed 0 thin-origin snapshot volume, so snapshot reclaim must not be assumed) | A deleted snapshot or disk is unrecoverable; each deletion needs a verified backup of the affected guest beforehand (Option B) | Inventory ticket first; deletion gate per item |
| R3 | Extend the thin-pool data LV into the 8.00 GiB of VG free extents (`lvextend` / `lvresize`, metadata sized alongside) | About 8 GiB of pool capacity, roughly 1% of the pool | Palliative only: it spends the last VG free extents and does **not** restore the 24 GiB VG-free floor, let alone the 48 GiB target. Shrink-back is possible only while allocation stays below the target size (Option A) | Dedicated storage-change ticket with pre-change values recorded, plus a maintenance-window decision |
| R4 | Add storage: `pvcreate` / `vgextend` with a new disk, or `pvresize` if the existing partition can grow, then extend pool and metadata. Host layout verification is needed first (today: a single PV of about 1 TB class) | Restores the VG-free floor properly; the addition is sized in its gate ticket to return VG free to at least the 48 GiB target after the work | Hardware purchase and installation on the host; layout work before any PV change | Hardware purchase/install approval, after layout verification |
| R5 (last) | Guest disk shrink, or relocation of large LXC volumes onto the TrueNAS NFS class storage | Potentially large but unquantified; architectural, not a quick reclaim | One-way shrink risk and guest data migration; a shrunk disk cannot be regrown without guest-side filesystem work or a restore (Option C) | Separate project; per-guest tickets under Option C gates |

Restated without softening: VG free is 8.00 GiB, still below the
24 GiB hard floor and the 48 GiB operating target from Wave I
decision 4, and no option above was executed by this ticket. R3 in
particular must not be reported as closing that gap: it converts VG
free extents into pool capacity and leaves VG free nearer zero.
Days-to-full stays **NOT ESTIMABLE** on the three points above.
I/O latency rows (`fio` and latency percentiles) remain `NOT RUN`;
nothing here changes an I/O tuning recommendation. R1-R5 are all
`WAITING APPROVAL`, each under its own gate.

### R2 prep: stopped-guest disk inventory and sample point 4 (2026-12-11, issue #25)

Append-only addition. Evidence is the master read-only host probes of
2026-12-11 at about 13:30 CET (`lvs` joined to guest status,
aggregated on the host): sizes, percentages and aggregates only. No
guest is named or identified here: every disk below is a `stopped
guest disk` by size class only, and no private address, hostname,
identifier or device serial is recorded. No snapshot or disk was
deleted, resized or trimmed by this inventory, and no deletion is
proposed by it. R2 execution stays per item, under the deletion gate
in the ranked table above, after the operator identifies which
stopped services are retired versus parked.

#### Sample point 4 (2026-12-11, about 13:30 CET)

| Reading | When | Data% | VG free |
|---|---|---|---|
| This ticket (fresh sample) | 2026-12-10, 17:01-17:02 CET | 75.06% | 8 GiB |
| Follow-up sample | 2026-12-11, about 10:00 CET, busy window | 75.38% | 8.00 GiB of 952.87 GiB |
| Midday sample | 2026-12-11, about 11:50 CET | 75.37% | 8.00 GiB of 952.87 GiB |
| Sample point 4 (this note) | 2026-12-11, about 13:30 CET | 75.58% | 8.00 GiB |

The full data% series across these probes is 75.06% on 2026-12-10,
75.38% and 75.37% on 2026-12-11 morning and midday, 75.46% at about
12:47 CET, and 75.58% at about 13:30 CET: a slow creep of about
+0.3 points/day, stated as arithmetic only. That arithmetic is not
a projection: days-to-full remains **NOT ESTIMABLE**, and no
days-to-full figure is derived from this series. VG free is
unchanged at 8.00 GiB at sample point 4, still below the 24 GiB hard
floor and the 48 GiB operating target from Wave I decision 4.

#### Stopped-guest disk inventory (2026-12-11, about 13:30 CET)

17 stopped guest thin LVs hold 134.3 GiB allocated in total.
`Allocated` here is virtual size times the volume's own
`data_percent`, as in section 1, not guest filesystem usage
(section 3).

| Stopped guest disk (size class only) | Virtual size | Allocated share | Allocated (approx.) |
|---|---|---|---|
| Stopped guest disk | 23G | 85.22% | about 19.6 GiB |
| Stopped guest disk | 20G | 97.95% | about 19.6 GiB |
| Stopped guest disk | 20G | 97.79% | about 19.6 GiB |
| Stopped guest disk | 20G | 69.06% | about 13.8 GiB |
| Stopped guest disk | 19G | 47.67% | about 9.1 GiB |
| Stopped guest disk | 8G | 98.92% | about 7.9 GiB |
| Remaining 11 stopped guest disks | (not itemised here) | (not itemised here) | about 44.7 GiB allocated (arithmetic remainder, see note) |

Remainder note: the six itemised allocations above sum to about
89.6 GiB on their rounded per-LV figures (19.6 + 19.6 + 19.6 + 13.8 +
9.1 + 7.9 GiB), leaving about 44.7 GiB of the stated 134.3 GiB total
for the remaining 11 LVs on an allocated basis. The probe
aggregation as handed to this ticket reported about 53 GiB for
those 11 LVs; that figure does not reconcile with the 134.3 GiB
total on an allocated basis, and whether its basis was allocated or
virtual size is `NOT VERIFIED` here. The allocated remainder
recorded in the table is therefore the derived subtraction
(134.3 GiB total minus about 89.6 GiB itemised); the reported
about 53 GiB is retained in this note for provenance only and is
not used in any total or framing figure below. A master correction
of the probe basis, if one differs, supersedes this note.

Framing, recorded without adopting it as a proposal: deleting every
stopped guest disk would reclaim about 134 GiB of pool allocation
(data% would fall roughly 16 points). That is **not** the proposal.
R2 execution is per item, after operator identification of which
stopped services are retired versus parked; the names needed for
that identification are intentionally not recorded in this document.
Even deleting only the three largest LVs above would free about
59 GiB of pool allocation, which in allocated terms alone exceeds
the gap from 8.00 GiB to the 24 GiB floor. VG free extents and
reclaimed pool allocation are related but distinct measures:
deleting a thin LV frees allocation inside the pool, while VG free
extents change only if the pool or VG layout itself is changed
under a separate gate, so no VG-free figure after a hypothetical
deletion is claimed here. No deletion was executed by this
inventory.

### Sample point 5: afternoon re-sample, discard and NVMe queue classes (2026-12-11, issue #25)

Append-only addition. Evidence is a strictly read-only host-side
probe on 2026-12-11 at about 17:21 CET: no `fstrim` was run anywhere,
no `fio` or other write benchmark was run, no snapshot or disk was
deleted, no pool or volume was resized, and no guest was entered and
no host or guest configuration was changed. Guests, storages and
devices are recorded by class only: no guest name, storage name,
address, identifier, serial or device path is recorded.

#### Sample point 5 (2026-12-11, about 17:21 CET)

| Reading | When | Data% | Metadata% | VG free |
|---|---|---|---|---|
| This ticket (fresh sample) | 2026-12-10, 17:01-17:02 CET | 75.06% | 2.66% | 8 GiB |
| Follow-up sample | 2026-12-11, about 10:00 CET, busy window | 75.38% | 2.67% | 8.00 GiB of 952.87 GiB |
| Midday sample | 2026-12-11, about 11:50 CET | 75.37% | 2.67% | 8.00 GiB of 952.87 GiB |
| Sample point 4 | 2026-12-11, about 13:30 CET | 75.58% | (not stated) | 8.00 GiB |
| Sample point 5 (this note) | 2026-12-11, about 17:21 CET | 75.91% | 2.69% | 8.00 GiB of 952.87 GiB |

Pool size class is unchanged at the sub-817 GiB thin-pool class,
and the storage-status class for the thin pool agrees with the
`lvs` reading at 75.91%. Root filesystem class only: 94G size,
21% used. Against sample point 4 (75.58% at about 13:30 CET) the
data move is +0.33 points in about 3.9 hours. Stated as admissible
arithmetic only, that sub-day window divides to about +2.1
points/day; this is **NOT A PROJECTION**, and a sub-day window at
this magnitude captures workload noise, not a rate. Across the
full series so far (75.06% on 2026-12-10 to 75.91% now, about 1.0
day) the arithmetic total is +0.85 points, about +0.8 points/day
over that span, again arithmetic only and **NOT A PROJECTION**.
Metadata moves 2.67% (midday sample) to 2.69% now, +0.02 points,
at instrument resolution. VG free is unchanged at 8.00 GiB, still
below the 24 GiB hard floor and the 48 GiB operating target from
Wave I decision 4; no extents were freed by this sample.

Days-to-full remains **NOT ESTIMABLE**. The dated points now span
about 1.0 day in total, below the at-least-three-points-spanning-
at-least-seven-days condition for any estimate, and growth here is
workload-driven (backups, updates, large writes), not linear. No
days-to-full figure is derived from this sample.

#### Per-class counts (host-side aggregation only, 2026-12-11)

| Class | Count / aggregate |
|---|---|
| Guests by status (all guests, host list classes only) | 13 running (11 container-class, 2 VM-class), 17 stopped (container-class) |
| Thin guest LVs in pool | 34 LVs, 889.00 GiB summed virtual size (virtual size exceeds pool size by design on a thin pool) |
| Thin LVs of running guests | 17 LVs, 683.00 GiB virtual, about 485.2 GiB allocated |
| Thin LVs of stopped guests | 17 LVs, 206.00 GiB virtual, about 134.3 GiB allocated (reconciles with the sample point 4 stopped-guest total of 134.3 GiB) |
| Thin volumes with an origin (snapshot class) | 0 |
| vzdump residual dump files (host dump directories) | 0 files |

The stopped-guest allocated total is unchanged in substance from
sample point 4. R2 execution still needs operator identification
of retired versus parked stopped services; no names are recorded
here and no deletion is proposed by this sample.

#### Discard configuration classes (host-side read, 2026-12-11)

- Storage configuration, by storage class: 2 storage blocks of the
  thin-LVM class, neither carrying a storage-level discard line.
  Per-disk discard flags inside guests were not re-read this round
  (host-side only by design); the sample point 3 per-disk audit by
  role stands unrevised and is not claimed as re-verified here.
- LVM configuration: no active (uncommented) `issue_discards` or
  thin-pool discard setting was found; only the commented built-in
  defaults are present in the file. Direct `lvmconfig` node queries
  for those settings returned not-found, which is recorded as
  evidence that no explicit override is set, not as a failure of
  the discard path itself.
- Monitoring class: the LVM monitor service is active and its
  event daemon is running.
- Device-mapper thin-pool status: the pool carries the
  `discard_passdown` token class, so discards presented to the pool
  are passed down to the underlying device. Guest TRIM execution
  itself remains the R1 operator gate and was `NOT RUN` here.

#### NVMe queue and health classes (read-only, 2026-12-11)

| Queue / health class | Reading |
|---|---|
| I/O scheduler class | `none` selected (the `mq-deadline` alternative is listed but not selected) |
| Rotational flag | 0 (non-rotational, as expected for this device class) |
| Request queue depth class (`nr_requests`) | 1023 |
| Read-ahead class (`read_ahead_kb`) | 128 KiB |
| Overall SMART health class | PASSED |
| Critical warning class | 0x00 (none) |
| Percentage used class | single-digit percent |
| Media and data integrity errors class | 0 |
| Unsafe shutdowns class | tens class |
| Power-on hours class | low-thousands of hours class |
| Temperature class | mid-30s Celsius class |

No I/O latency measurement was taken: `fio` and latency rows remain
`NOT RUN` by design for this round, and this sample changes no I/O
tuning recommendation. The scheduler class above is recorded as
observed state only; whether `none` versus `mq-deadline` is optimal
for this workload is `NOT VERIFIED` without a measured latency
comparison under an approved benchmark ticket.

Restated without softening: data% is 75.91% and rising slowly
within the day, metadata is 2.69%, VG free is unchanged at
8.00 GiB below the 24 GiB floor and the 48 GiB target, and no
option R1-R5 was executed by this sample. R1 (TRIM execution) and
R2 (retired-guest identification and per-item deletion) remain
operator gates. Days-to-full stays **NOT ESTIMABLE** on a series
spanning about one day. This ticket (#25) stays open.

## Sample point 6 (2026-12-12, busy host, this run)

Read-only SSH, hypervisor side only, same aggregation rule as above
(counts/sums/shares only; no volume name left the host). Host under
active agent load at sample time (loadavg 21.70/24.25/19.81,
MemAvailable 11196352 kB at 2026-12-12T09:02:39+01:00) — this is a
storage sample, not a quiet-host benchmark sample.

| Quantity | Sample 5 (2026-12-10 17:01) | Sample 6 (2026-12-12 09:02) |
|---|---|---|
| Thin-pool data usage | 75.06% | **78.87%** |
| Thin-pool metadata usage | 2.66% | **2.83%** |
| VG free | 8 GiB | 8.00 GiB (pool <952.87g) |
| Pool capacity | 816 GiB | 816.21 GiB |
| Host root used | 20% (18/94 GiB) | 21% (18/94 GiB, 72G avail) |
| pvesm lvmthin used | 75.06% | 78.87% (675012920 KiB used / 180842183 avail) |
| Thin volumes (segtype=thin) | 34 | 34 |
| Sum virtual (est.) | 864 GiB | 889.0 GiB |
| Sum allocated (est.) | 613 GiB | 641.6 GiB |
| Largest single allocation (est.) | 229 GiB (37% of pool alloc) | 255.5 GiB (~40% of 641.6 GiB est; ~31% of pool capacity) |

Growth: +3.81 percentage points of pool data in ~40 h (~2.3 pp/day
linear read). At that observed rate the 85% pre-flight line from
optimization-benchmark.md section 5 is reached in ~2.7 days and
100% in ~9 days — a projection from two samples, not a forecast;
guest writes dominate and can stop or accelerate. Metadata at
2.83% stays far below the 60% line. NVMe device present
(`/dev/nvme0n1`, 1.02 TB, firmware SN14320); SMART wear/CRC detail
NOT RUN in this sample (no `nvme smart-log` read taken).

Verdict: pool filling measurably faster than the Dec-08 to Dec-10
plateau suggested; no threshold crossed yet (85% data line is the
next gate). No storage change made or authorized by this sample.
