# PBS verification job and isolated restore drill

Status: sections 1-5 are the original **DESIGN ONLY** preparation (nothing
executed beyond read-only `--help` output and status queries). Gate 2A was
later authorized and executed as recorded in section 6: one verify job was
created, no verification run was executed. Section 7 (Gate 2B restore drill)
was **WAITING APPROVAL**, then received an A3 dated qualification of one
source candidate (no restore executed by A3), and was later executed exactly
once under a one-time operator approval with a PASS result (section 10);
that approval does not carry over to any further restore. Section 8 (A1,
2026-12-10) records a read-only investigation of the PBS backup job errors
reported at Gate 2A; it changed nothing on the host. Creating a verify job,
running verification, restoring a guest, and changing any schedule each need
their own explicit approval (section 4).

Placement note: [pbs-verification.md](pbs-verification.md) covers the historical
PBS install version gate on PVE 9.3. It does not cover verify-job syntax or a
restore drill, so this is a separate document.

All host, guest, VMID, storage, datastore, bridge, and volume values below are
placeholders. Resolve them at execution time from read-only queries; never
record a resolved value in this repository.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `<pbs-datastore>` | PBS datastore name, from `proxmox-backup-manager datastore list` inside the PBS container |
| `<pbs-storage>` | PVE storage ID backed by that datastore, from `pvesm status` on the PVE node |
| `<verify-job-id>` | Proposed verify job ID, chosen at creation time |
| `<source-vmid>` | Guest whose verified snapshot the drill restores |
| `<backup-volume-id>` | Full PBS backup volume identifier of the chosen snapshot, from `pvesm list <pbs-storage>` |
| `<drill-vmid>` | Fresh, unused VMID allocated at drill time, never a reused ID |
| `<drill-name>` | Clearly disposable drill guest name, e.g. `pbs-restore-drill` |
| `<target-storage>` | Thin-provisioned target storage for the drill guest |
| `<sentinel-file>` | Small stable file inside the source guest used for hash comparison |

## Verified baseline (rechecked read-only, 2026-12-10)

Rechecked on 2026-12-10 with read-only queries only (`pveversion`, `pvesm
status`, `vgs`, `lvs`, `/etc/pve/jobs.cfg` schedule fields, and
`proxmox-backup-manager` list/version commands inside the PBS container):

| Item | Observed value on 2026-12-10 | Status |
|---|---|---|
| PVE version | `pve-manager/9.3.1` line of `pveversion` (proxmox-ve meta-package 9.3.0) | PASS (recorded) |
| PBS version | `proxmox-backup-server 4.2.14-1`, running version `4.2.14` | PASS (recorded) |
| PBS datastore filesystem | 2 TiB total, 15.64% used (`pvesm status`) | PASS (recorded) |
| Verify jobs | none configured (`verify-job list` empty) | PASS (recorded) |
| PBS users | only the superuser account on the `pam` realm | PASS (recorded) |
| Client-side encryption key | no encryption-key file present in the PBS container (existence only checked; contents never read) | PASS (recorded) |
| Enabled backup job | daily 02:00, snapshot mode, zstd, keep-daily=7, keep-weekly=4, keep-monthly=6, repeat-missed | PASS (recorded) |
| Disabled backup job | daily 07:00 to network storage (`enabled 0`) | PASS (recorded) |
| PBS prune job | daily 03:30, keep-daily=7, keep-weekly=4, keep-monthly=6 | PASS (recorded) |
| PBS garbage collection | daily 03:00 (`gc-schedule` on the datastore) | PASS (recorded) |
| Volume group | 952.87 GiB total, **8.00 GiB free** (`vgs`) | PASS (recorded) |
| Thin pool data | Pool LV of 816.21 GiB at 75.05% `data_percent` (`lvs`) | PASS (recorded) |

Figures from earlier inventories that this recheck supersedes or confirms
(datastore usage about 16%, VG free about 8 GiB) agree with the values above.
All capacity figures must be re-run on the drill day; see section 3.

### NOT VERIFIED

- TrueNAS scrub schedule and last-scrub result: `NOT VERIFIED`. The scrub runs
  inside the NAS VM, which was not accessed for this design.
- Duration of the 02:00 backup, 03:00 GC, and 03:30 prune runs: `NOT VERIFIED`.
  The proposed verify slot below assumes they finish first; confirm from task
  logs before approving gate (a).
- Which specific guest is the drill candidate: `NOT VERIFIED` by design. This
  document gives selection criteria only (section 3); no guest is named.
- Notification delivery to a real inbox/target: `NOT VERIFIED`. Only the
  matcher configuration was listed.

## 1. Verify job: exact supported commands (PBS 4.2.14)

Syntax below is taken from `proxmox-backup-manager verify-job create --help`,
`verify-job update --help`, `verify-job run --help`, and `verify --help` on the
installed PBS 4.2.14 (help output only; nothing was created or run).

### Proposed job (requires approval gate a)

Run inside the PBS container, after resolving `<pbs-datastore>`:

```bash
proxmox-backup-manager verify-job create <verify-job-id> \
  --store <pbs-datastore> \
  --schedule 05:00 \
  --ignore-verified true \
  --outdated-after 30 \
  --read-threads 1 \
  --verify-threads 4 \
  --comment "daily verification, reverify after 30 days"
```

Confirm creation read-only, and roll back with the remove command if the
approved design changes (removal is a schedule change: gate c):

```bash
proxmox-backup-manager verify-job show <verify-job-id>
proxmox-backup-manager verify-job list
proxmox-backup-manager verify-job remove <verify-job-id>   # rollback only
```

### Option semantics (from installed `--help` and official PBS docs)

| Option | Default | Semantics |
|---|---|---|
| `<id>` | required | Job ID string. |
| `--store` | required | Datastore to verify. One job verifies one datastore. |
| `--schedule` | none | Calendar event. A plain `HH:MM` value in this installation means daily at that time (existing prune/GC schedules use the same form). |
| `--ignore-verified` | `true` | Do not re-verify backups already verified, unless their verification is outdated. |
| `--outdated-after` | none | Days after which a previous verification counts as outdated. `0` is deprecated per `--help`. Unset means a verified snapshot is never outdated, so with `--ignore-verified true` it is never rechecked. |
| `--read-threads` | 1 (range 1-32) | Threads used for reading chunks. Keep at 1 on a host whose storage shares the same NAS and disks as production guests. |
| `--verify-threads` | 4 (range 1-32) | Threads used for verifying chunks. |
| `--ns`, `--max-depth` | none, 7 | Namespace restriction and recursion depth. Omit for a whole-datastore job. |
| `--comment` | none | Free-text comment. |

Official PBS maintenance documentation recommends re-verifying all backups at
least monthly against bit rot, and describes the pattern used here: a recurring
job that checks new and outdated backups, instead of re-reading the whole
datastore every day. `--outdated-after 30` implements the monthly bound: new
snapshots are verified on the next daily run, and every older snapshot becomes
eligible again once its last verification is more than 30 days old.

### Schedule placement

| Window | Time | Source |
|---|---|---|
| Enabled backup job | 02:00 daily | `/etc/pve/jobs.cfg`, rechecked 2026-12-10 |
| Garbage collection | 03:00 daily | datastore `gc-schedule`, rechecked 2026-12-10 |
| Prune job | 03:30 daily | `prune-job list`, rechecked 2026-12-10 |
| **Proposed verify job** | **05:00 daily** | this design |
| Disabled backup job | 07:00 daily | `/etc/pve/jobs.cfg`, rechecked 2026-12-10 |
| TrueNAS scrub | unknown | `NOT VERIFIED` (inside the NAS VM; not accessed) |

05:00 leaves the backup, GC, and prune windows clear and finishes the
verification read load before the disabled 07:00 job's window. This assumes
the 02:00-03:30 chain has ended by 05:00; run durations are `NOT VERIFIED`
(see above) and must be confirmed from PBS/PVE task logs before gate (a). If
the chain regularly runs past 05:00, move the verify slot by a gate (c)
decision, not ad hoc. The scrub overlap risk is accepted as unknown until the
NAS VM schedule is read under a separate authorization.

### Manual and ad-hoc verification

Supported manual form (from `verify --help` on 4.2.14), for a one-off full
pass under a separate approval. This reads all chunks and can take hours;
it is not the proposed routine:

```bash
proxmox-backup-manager verify <pbs-datastore> \
  --ignore-verified false \
  --read-threads 1 --verify-threads 4
```

A scheduled job can also be run on demand with
`proxmox-backup-manager verify-job run <verify-job-id>`. Neither form was run
for this design.

### Notifications

There is **no notification, matcher, or target option on `verify-job create`
or `verify-job update`** in PBS 4.2.14 (checked in `--help` output).
Notifications are configured separately: PBS sends notifications for scheduled
verification task results, routed by notification matchers
(`proxmox-backup-manager notification matcher create <name> [OPTIONS]`, with
`--target`, `--match-field`, `--match-severity`, `--match-calendar` options).
On 2026-12-10 `notification matcher list` showed one builtin matcher that
routes everything except successful prune-job notifications to the default
mail target, so a failed verify job is expected to notify through that
builtin route. Do not create a matcher as part of gate (a); if the builtin
route is not wanted, that is a separate notification change with its own
approval.

### Risks specific to verification

- Verification reads every eligible chunk over NFS from the same NAS that
  serves production guests and the datastore itself. Keep `--read-threads 1`.
- Verification competes with the 02:00 chain if that chain overruns (see
  schedule caveat above).
- A verify job proves nothing about the failure domain in section 4: the
  datastore and its verification both live behind the same NAS and host.

## 2. What verification proves and does not prove

Verification proves:

- Every chunk belonging to the checked snapshots can be read back from the
  datastore over NFS and matches its expected hash/index entry.
- Corruption introduced after backup (bit rot, torn writes, storage-layer
  damage that changes chunk contents) is detected for the checked snapshots,
  and the snapshot's verified/outdated state is updated accordingly.
- With a client-side encryption key present, encrypted chunks can additionally
  be checked against the key; per the 2026-12-10 recheck no client key is
  present, so this does not currently apply.

Verification does not prove:

- That a guest boots. Chunk integrity says nothing about filesystem
  consistency inside the guest, guest configuration, EFI/bootloader state, or
  application data.
- That a restore works end to end (target storage, VMID allocation, network
  isolation, permissions). Only the drill in section 3 tests that.
- That the backup is restorable after host or NAS loss. The datastore sits on
  an NFS export of the same NAS, on the same physical host failure domain as
  the guests (section 4).
- That anything outside the checked snapshots is intact (other datastores,
  the disabled NFS dump archives, NAS configuration, PBS configuration/keys).

## 3. Restore drill procedure (design only, NOT RUN)

### Guest selection criteria (no guest is named here)

Choose the smallest non-critical guest class that satisfies all of:

1. Smallest allocated disk data among candidate guests, measured from the
   source guest's thin-pool `data_percent` times its disk size, or from the
   backup manifest size. Virtual disk size alone is not the measure.
2. Non-critical and stateless/idempotent: no production service depends on
   it, it holds no unique state, and being powered off or rebuilt loses
   nothing.
3. Not an infrastructure guest: exclude any guest that serves storage, the
   backup service itself, name resolution, routing, or identity for other
   guests, and exclude protected guests.
4. No passthrough devices (GPU, USB, disks, NICs) that a restored copy would
   claim or conflict with.
5. Can boot fully disconnected and be smoke-checked from the console without
   network services.
6. A recent snapshot exists that verification (section 1, once approved) has
   checked, or that a manual `verify` run has checked under a separate
   approval.

Rollback for selection: if no guest meets all criteria, stop. Do not relax
criteria 2-4 to make the drill convenient.

### Pre-flight checks (re-run on the drill day, read-only)

```bash
pvesm status
vgs --units g
lvs --units g -o lv_name,lv_size,data_percent,metadata_percent
pvesh get /cluster/nextid
grep -E "schedule|enabled" /etc/pve/jobs.cfg
```

Inside the PBS container: `proxmox-backup-manager verify-job list` and the
source snapshot's verified state. Record results in the drill log (kept
outside this repository); do not copy resolved IDs into this document.

### Capacity arithmetic (figures rechecked 2026-12-10; re-run before acting)

Thin-pool accounting has two different free-space numbers, and both bind:

| Quantity | Value, 2026-12-10 | Meaning |
|---|---|---|
| VG free | 8.00 GiB of 952.87 GiB | Unallocated extents in the volume group. A thick (non-thin) restore target larger than this cannot be created. |
| Thin-pool data used | 75.05% of 816.21 GiB | `data_percent` of the pool. Unallocated pool data space is about (1 - 0.7505) x 816.21 = **203.6 GiB**, which matches the `pvesm status` available figure for the thin storage (about 204 GiB). |
| PBS filesystem | 15.64% of 2 TiB used | Datastore headroom; not the drill constraint. |

Rules derived from the accounting:

- Target storage must be the existing thin-provisioned storage
  (`<target-storage>`). Its virtual disk sizes do not consume VG extents at
  creation; actual guest data written after restore consumes pool data space.
- Estimated written data = the source guest's allocated disk data (criterion
  1 measure), plus a margin for first-boot writes (logs, package caches).
  Require the estimate to be well below the rechecked unallocated pool data
  space (about 203.6 GiB on 2026-12-10). For a thin pool already at 75%
  data, keep the drill guest a small fraction of the free pool space; if the
  smallest candidate's allocated data does not fit with a clear margin, stop.
- Never use a thick target unless the full virtual disk size fits inside the
  rechecked VG free space (8.00 GiB on 2026-12-10). In practice this forbids
  thick targets for any but trivial guests.
- Re-run the pre-flight commands above on the drill day and use those numbers,
  not the ones in this table. If VG free or pool free space shrank since
  2026-12-10, the drill shrinks with them or is postponed.

Rollback: capacity check fails, stop before creating anything. Nothing to
clean up.

These figures are the reason the drill must use the smallest eligible guest:
the pool is the same one production guests write to, and a restore that fills
it damages production storage, not just the drill.

### Restore command shape

Correction to the obvious guess, verified on the installed host on
2026-12-10: **`qm restore` does not exist on PVE 9.3.1**
(`qm restore --help` returns `unknown command 'restore'`). In PVE 9, VM
restore is `qm create <vmid> --archive <backup-volume-id> [OPTIONS]`
(source: local `man qm` on the host, 2026-12-10: `--archive` accepts a
filesystem path or a Proxmox storage backup volume identifier;
`--storage` selects the target storage; `--name` sets the guest name).
For a container source guest the equivalent is
`pct restore <drill-vmid> <backup-volume-id> --storage <target-storage>`
(`pct restore --help` parse output, 2026-12-10). An LXC candidate needs its own gate-b amendment (isolation, boot check and cleanup equivalents) before it can be drilled; this procedure as written covers the VM form.

VM form, with elapsed-time measurement (run only under gate b):

```bash
date -Is
/usr/bin/time -p qm create <drill-vmid> \
  --archive <backup-volume-id> \
  --storage <target-storage> \
  --name <drill-name>
date -Is
```

`<drill-vmid>` is the unused ID from `pvesh get /cluster/nextid` on the drill
day, used once and then destroyed. The restore creates the guest stopped;
do not start it until the isolation step below is confirmed. If the create
fails partway, roll back by destroying the partial guest (cleanup commands
below); never point `--archive` at an existing production VMID.

### Isolation before first boot

Production bridges are forbidden for the drill guest. Before starting it:

```bash
qm config <drill-vmid>
qm set <drill-vmid> --delete net0    # repeat for every net* device listed
qm config <drill-vmid>               # confirm: no net device remains
```

`--delete <string>` on `qm set` accepts a list of settings to delete (local
`man qm`, 2026-12-10). The restored configuration originally copies the source
guest's network devices; deleting them all leaves a NIC-less guest, which is
the required state. Attaching the drill guest to a bridge is acceptable only
if that bridge is verified to have no physical port/uplink and the approval
under gate (b) names the bridge; the default in this design is no NIC at all.
Rollback: if any network device cannot be removed, do not start the guest;
destroy it (cleanup below).

Also confirm before start: `qm config <drill-vmid>` shows `<target-storage>`
disks only, the intended `<drill-name>`, and no autostart surprises. Record
the config in the drill log for the integrity comparison below.

### Boot and data checks

1. Start stopped: `qm start <drill-vmid>`; confirm `qm status <drill-vmid>`.
2. Open the console (`qm terminal <drill-vmid>` or the web UI console) and
   confirm the guest reaches its login/OS-ready state disconnected. A guest
   that needs network to boot fails the drill criterion 5 and is recorded as
   such; do not attach it to a production bridge to make it pass.
3. Inside the guest, read-only checks:
   - `dmesg` / system journal for filesystem or I/O errors on the restored
     disk.
   - Mount state of the root filesystem (`findmnt`, `df -h`): sane, writable
     where expected, no read-only remount.
   - Sentinel integrity: `sha256sum <sentinel-file>` and compare with the hash
     recorded pre-drill. Recording method: before the drill, hash the same
     file in the source guest through its agent/console (read-only), or hash
     it from a read-only file-level restore of the snapshot
     (`proxmox-file-restore`); store hashes only in the drill log.
   - `qm config` comparison: restored config equals the source config except
     VMID, name, target storage, and the removed network devices.
4. Record elapsed times: restore duration (from the `time -p`/timestamps
   around `qm create`), time to OS-ready, and total drill time. The restore
   duration is the recovery-time data point this drill exists to produce.
5. Data-integrity verdict: PASS only if boot succeeds disconnected, no
   filesystem errors appear, and every sentinel hash matches. A hash mismatch
   is a failed drill even if the guest boots.

Rollback at any check: stop the guest and destroy it (cleanup below); a
failed check is a recorded result, not a reason to widen the drill's access.

### Cleanup and absence verification

Cleanup runs only against `<drill-vmid>`, triple-checked against the drill
log before each command:

```bash
qm status <drill-vmid>   # shutdown only if reported running; skip for a never-started guest
qm shutdown <drill-vmid> 2>/dev/null || true
qm destroy <drill-vmid> --purge 1 --destroy-unreferenced-disks 1
```

Then verify absence (all must show nothing for `<drill-vmid>`):

```bash
qm list
test ! -e /etc/pve/qemu-server/<drill-vmid>.conf && echo absent-ok
pvesm list <target-storage>
lvs | grep <drill-vmid>
```

`qm destroy --purge` also removes the VMID from backup/replication/HA
configuration, and `--destroy-unreferenced-disks` removes volumes matching
the VMID that the config no longer references (local `man qm`, 2026-12-10).
If a volume remains after destroy, stop and escalate; do not delete volumes
by hand against a guessed mapping. If the guest cannot shut down cleanly,
use the console/agent shutdown path first; `qm stop` is the last resort and
must be noted in the drill log.

## 4. Approval gates and risks

Each gate is a separate explicit approval. Silence after one gate does not
carry to the next.

| Gate | Action | Covers |
|---|---|---|
| (a) | Create the verify job | The `verify-job create` command in section 1 only, at the proposed schedule and thread counts. |
| (b) | Restore drill | Sections 3 in full: pre-flight, `qm create --archive` restore to a fresh VMID on thin target storage, NIC removal, disconnected boot checks, and cleanup/destroy of the drill guest. |
| (c) | Any schedule change | Moving, disabling, removing, or adding verify/prune/GC/backup schedules, including rolling back gate (a) with `verify-job remove`. |

Risks:

1. **Same failure domain.** The PBS datastore is an NFS export of the same
   NAS, and the PBS container, NAS VM, and all guests share the one physical
   host. Verification and a successful drill prove restorability within that
   domain only; neither protects against host or pool loss. An off-host copy
   decision remains open and is not solved by this document.
2. **Thin-pool consumption.** The restore writes real data into a pool at
   75.05% data (2026-12-10) whose VG has 8.00 GiB free. Overrunning the pool
   damages production guests. This is mitigated by the smallest-guest
   criterion and the capacity rules, not eliminated.
3. **Drill guest on production bridges.** The restored config copies the
   source guest's network devices. Starting it with a NIC attached could put
   a duplicate-identity guest on a production network (same hostname/IPs).
   NIC removal before first start is mandatory; see section 3.
4. **Schedule collision.** The 05:00 verify slot assumes the 02:00 chain ends
   earlier; durations are `NOT VERIFIED`, and the TrueNAS scrub time is
   `NOT VERIFIED`. A long verify run reads from the same NAS production
   guests use.
5. **Verification read load.** Even at `--read-threads 1`, a full reverify
   cycle reads the datastore content (about 16% of 2 TiB on 2026-12-10) over
   the production NAS path.

## 5. NOT RUN / NOT VERIFIED

NOT RUN for this design:

- `verify-job create`, `verify-job run`, and manual `verify` execution.
- Any restore (`qm create --archive`, `pct restore`), guest start, or destroy.
- Any schedule edit, notification matcher/target change, or PBS/PVE config
  change.
- Any access to the NAS VM (including its scrub schedule).

`--help` outputs quoted generically in sections 1 and 3 were captured
read-only on 2026-12-10 and are the only host/PBS interactions behind the
command shapes. NOT VERIFIED items are listed after the baseline table.

## 6. Gate 2A execution (2026-12-10, OPS-12 issues #26/#46)

Gate 2A was explicitly authorized: configure ONE native PBS verification job
and run ONE bounded verification. Gate 2B (real restore) was not authorized
and nothing in section 7 was executed. This section supersedes the
"DESIGN ONLY" status line at the top of this document for the Gate 2A items
only; sections 1-5 remain the historical design record.

### Safety pre-checks (read-only, 2026-12-10 evening)

| Item | Observed value | Status |
|---|---|---|
| PVE version | `pve-manager/9.3.1` | PASS (recorded) |
| PBS version | `proxmox-backup-server 4.2.14-1`, running version `4.2.14` | PASS (recorded) |
| PBS datastore | 1 datastore; filesystem about 15.6% used of about 2 TiB; about 114,000 chunks and about 317 GiB of chunk data on disk; about 110 backup volumes (container and VM classes combined) | PASS (recorded, rounded) |
| Verify jobs before creation | none (`verify-job list` empty) | PASS (recorded) |
| Other PBS jobs | prune daily 03:30 (keep-daily 7, keep-weekly 4, keep-monthly 6); garbage collection daily 03:00; no sync jobs | PASS (recorded) |
| GC last run | ended 2026-12-10 about 03:20, state OK, duration about 20 minutes, 0 pending chunks | PASS (recorded) |
| Latest backup job run | 2026-12-10 02:00-02:49, ended with "job errors": 1 guest failed because it was locked by a backup in progress; all other completions in that run reported no error lines | PASS (recorded with errors) |
| Enabled/disabled backup schedules | enabled daily 02:00; disabled daily 07:00 (`/etc/pve/jobs.cfg` schedule fields only) | PASS (recorded) |
| TrueNAS scrub schedule | not visible from the hypervisor; the scrub runs inside the NAS VM, which was not accessed. Previously recorded last scrub date stands from the inventory in section "Verified baseline" | NOT VERIFIED |
| Memory and load | MemAvailable about 12 GiB; load average about 10/13/13 on 16 cores; no active tasks at pre-check time | PASS (recorded) |
| Thin pool | pool about 816 GiB at 75.06% data; VG about 953 GiB with 8.00 GiB free | PASS (recorded, below the 85% admission limit) |
| Disk-health CRC today | latest run 2026-12-10: 1 of 4 disks nonzero, cumulative CRC counter 7,570 (+85 versus the 2026-12-08 run at 7,485); reallocated and pending sectors 0 on all disks | PASS (recorded, aggregate only) |

### Syntax discovered on the installed version (PBS 4.2.14)

`job create verify` does not exist on this installation. The supported forms,
read from `--help` output on 2026-12-10, are:

- `proxmox-backup-manager verify-job create <id> --store <string> [OPTIONS]`
  with `--schedule`, `--ignore-verified`, `--outdated-after`,
  `--read-threads`, `--verify-threads`, `--ns`, `--max-depth`, `--comment`.
  There is no notification, matcher, or target option on create or update.
- `proxmox-backup-manager verify <store> [OPTIONS]` with only
  `--ignore-verified`, `--outdated-after`, `--output-format`,
  `--read-threads`, and `--verify-threads`. There is no backup, snapshot,
  or group argument.
- `proxmox-backup-manager verify-job run <id>` runs the whole configured job.

The `--ns` option on a verify job scopes by PBS namespace. This datastore
uses no namespace level (snapshot paths are directly under the guest-class
level), so a namespace cannot scope the run to one guest or one snapshot.

### Verify job configured (exactly one)

No verify job existed, so exactly one was created with the weekly schedule
required by the Gate 2A authorization (this differs from the daily 05:00
slot proposed in section 1). Creation returned exit status 0 and is
confirmed by `verify-job list` / `verify-job show`:

| Field | Value |
|---|---|
| Job id | `weekly-verify` (generic id) |
| Schedule | `Sun 05:00` (weekly; first scheduled run 2026-12-13 05:00 if unchanged) |
| Ignore verified | true (default) |
| Outdated after | 30 days |
| Read threads | 1 |
| Verify threads | 4 |
| Notifications | none created; no notification option exists on the job, so the existing default routing applies unchanged |

Schedule placement: Sunday 05:00 sits after the observed 02:00 backup
(today's run ended 02:49), 03:00 GC (today ended about 03:20) and 03:30
prune windows, and before the disabled daily 07:00 job window. Prune
runtime and the TrueNAS scrub time remain `NOT VERIFIED` (see above).

Rollback for this job only, documented and NOT executed:

```bash
proxmox-backup-manager verify-job remove weekly-verify   # rollback only
proxmox-backup-manager verify-job list                  # confirm absence
```

The installed `verify-job update --help` lists no disable option, so
removal is the rollback path for this job. No other job, schedule,
retention, prune, or GC setting was changed.

### Bounded run: NOT RUN (configure-only outcome)

All Gate 2A abort thresholds were checked immediately before the run
decision and none was tripped: MemAvailable about 12 GiB (abort below
8 GiB), load average about 10 on 16 cores (abort above cores x 1.5 = 24),
thin-pool data 75.06% (abort at or above 85%), and no backup/prune/GC task
active.

The bounded run itself was not started, for a scoping reason: on PBS
4.2.14 neither `verify` nor `verify-job run` can be scoped to a single
snapshot or backup group (see syntax above), and running the new job would
verify every unverified snapshot in the datastore. A full-datastore scan
was the explicitly forbidden fallback, so the outcome is configure-only:

- Verified snapshots by this gate: 0
- Chunks/bytes checked by this gate: 0
- Errors introduced by this gate: none observed (nothing was run)
- Duration: not applicable

Verification success would not have proven restore success in any case
(section 2). The first scheduled weekly run (2026-12-13 05:00, if
unchanged) is the first verification execution; its result must be read
from the PBS task log at that time, not assumed here.

### Gate 2A NOT RUN

- `verify`, `verify-job run`, and any other verification execution.
- Any restore, guest start, guest creation, or guest destroy.
- Any change to retention, existing backup/prune/GC schedules,
  notifications, or matchers.
- Any access to the NAS VM (scrub schedule remains `NOT VERIFIED`).
- Any `git push`, merge, or tag.

## 7. Gate 2B preparation (restore drill) - WAITING APPROVAL

Nothing in this section has been executed. Gate 2B needs its own explicit
approval; silence after Gate 2A does not carry over.

### Proposed source (aggregates only, measured 2026-12-10)

- Role: the smallest recent container-class snapshot series with no
  infrastructure-name flag, no passthrough devices, not protected, and a
  current config of 1 core and 512 MiB memory. Whether the source guest is
  non-critical and stateless must be confirmed by the operator at approval
  time (section 3 criteria 2-4); that confirmation is `NOT VERIFIED` here.
- Snapshot: most recent snapshot of that series, from the 2026-12-10 02:00
  run (age 0 days at preparation time). The series held 4 snapshots aged
  0, 1, 2, and 13 days; at approval time use the then-most-recent snapshot
  of the same series and re-measure.
- Size: logical snapshot size about 0.64 GiB; virtual disk 2.00 GiB with
  about 58% allocated (about 1.2 GiB written).
- Required storage: about 2 GiB virtual on the existing thin target
  storage `<target-storage>`, expected written data about 1.2 GiB plus a
  first-boot margin; keep the expected total below 5 GiB. Thin-pool free
  space at preparation time was about 204 GiB (pool 75.06% of about
  816 GiB); the VG has only 8.00 GiB free, so a thick target is forbidden.
  Re-run the section 3 capacity commands at approval time and stop if the
  margin is gone.

### Isolation and resource caps (proposed, before first boot)

- No network device at all: delete every `net*` device from the restored
  config (`pct set <drill-vmid> --delete net0`, repeated per device listed
  by `pct config <drill-vmid>`; confirm the `--delete` setting list in
  `man pct` at approval time, as done for `qm set` in section 3). No
  bridge, production or otherwise, is attached.
- Confirm in `pct config <drill-vmid>`: disks on `<target-storage>` only,
  no passthrough devices, no autostart flag, and resource caps no larger
  than the source config (1 core, 512 MiB). If any network device cannot
  be removed, do not start the guest; destroy it instead (cleanup below).

### Exact proposed command shape (redacted identifiers)

VMID and volume are resolved only at approval/execution time, from the
datacenter next-id query and the backup-volume listing, and are never
recorded here:

```bash
date -Is
/usr/bin/time -p pct restore <drill-vmid> <backup-volume-id> --storage <target-storage>
date -Is
pct config <drill-vmid>
pct set <drill-vmid> --delete net0        # repeat for every net* device listed
pct config <drill-vmid>                   # confirm: no net device remains
date -Is
pct start <drill-vmid>
pct status <drill-vmid>
```

`<backup-volume-id>` is the full PBS backup volume identifier of the
chosen snapshot. Before execution, confirm the `pct restore`, `pct set`,
`pct start`, and `pct destroy` option spellings in `man pct` on the host
(2026-12-10 check confirmed the restore form and the `--delete` setting
list; the VM form in section 3 remains the alternative if a VM-class
candidate is ever approved instead).

### Boot and file integrity checks (proposed)

1. Start disconnected and confirm OS-ready from the console without any
   network service.
2. Inside the guest, read-only: journal/kernel log for filesystem or I/O
   errors, `findmnt` / `df -h` for a sane writable root filesystem with no
   read-only remount.
3. Sentinel integrity: before the drill, record `sha256sum <sentinel-file>`
   from the source guest (read-only, via agent/console or a file-level
   restore); after boot, hash the same file in the drill guest and compare.
   Any mismatch is a failed drill even if the guest boots.
4. Config comparison: restored config equals the source config except
   VMID, name, target storage, and the removed network devices.
5. Timing measurement: restore duration from the `time -p` / timestamps
   around `pct restore`, time to OS-ready, and total drill time.

### Cleanup / rollback (proposed, drill VMID only)

```bash
pct status <drill-vmid>   # shutdown only if reported running
pct shutdown <drill-vmid> 2>/dev/null || true
pct destroy <drill-vmid> --purge 1 --destroy-unreferenced-disks 1
pct list
test ! -e /etc/pve/lxc/<drill-vmid>.conf && echo absent-ok
pvesm list <target-storage>
lvs | grep <drill-vmid>
```

Confirm the destroy flags in `man pct` at approval time. If a volume
remains after destroy, stop and escalate; do not delete volumes by hand
against a guessed mapping. A failed boot or hash check is a recorded
result, not a reason to attach the drill guest to a production network.

### Gate 2B NOT RUN

- No restore (`pct restore` / `qm create --archive`), guest creation,
  guest start, or destroy was executed for this preparation.
- No snapshot was verified, hashed, or file-restored for this preparation;
  the candidate was selected from backup-volume listing aggregates only.
- All host interaction for section 7 was read-only listing, config-flag,
  and `man`/`--help` inspection.

### Refresh 2026-12-10 (later, Gate 3 data)

Read-only re-measure later on 2026-12-10 (host time 19:32-19:38 +01:00,
PVE 9.3.1), using the [Gate 3 inventory](gate3-readonly-inventory.md)
(merged PR #110, live pass about 19:16 the same evening) plus bounded
read-only host queries. Nothing was restored, created, started, stopped,
destroyed, verified, or hashed in this refresh. **Gate 2B remains NOT RUN
and WAITING APPROVAL.** Aggregates only; no identifier resolved here is
recorded, and the section-7 figures above are left as history.

Refreshed aggregates (then = section 7 preparation vs now):

| Item | Then (section 7) | Now (refresh) |
|---|---|---|
| Thin-pool data | 75.06% of about 816 GiB | 75.16% of 816.21 GiB (Gate 3 live figure, unchanged at refresh) |
| Thin-pool free | about 204 GiB (about 203.6 GiB by calculation) | about 202.7 GiB (`pvesm status` available 212,594,407 KiB; calculation from 75.16% agrees) |
| VG free | 8.00 GiB of 952.87 GiB | 8.00 GiB of 952.87 GiB, unchanged; a thick target remains forbidden |
| Candidate config class | 1 core, 512 MiB, 2.00 GiB virtual, no passthrough, not protected, no infrastructure-name flag | Still qualifies on all of those checks (`pct config` aggregates, consistent with the Gate 3 inventory); it remains the smallest of that class by snapshot size and written data |
| Most recent snapshot | 2026-12-10 02:00 run, age 0 days at preparation | Same snapshot still the most recent at refresh: 2026-12-10, completed age 0 days (about 0.7 days elapsed) |
| Snapshot series | 4 snapshots aged 0, 1, 2, 13 days | Unchanged: 4 snapshots dated 2026-12-10, 2026-12-09, 2026-12-08, and 2026-11-27 (completed ages 0, 1, 2, 13 days) |
| Most-recent logical snapshot size | about 0.64 GiB | 0.636 GiB |
| Written data on source disk | about 1.2 GiB (about 58% of 2.00 GiB) | about 1.17 GiB (58.49% of the 2.00 GiB logical volume) |
| Expected drill footprint | below 5 GiB written | Unchanged: below 5 GiB written, thin target only |

Command spellings on the installed PVE 9.3.1 (`man pct`, read-only):

- CONFIRMED: `pct restore <vmid> <ostemplate> [OPTIONS]` exists, with
  `--storage <storage ID>` among its options.
- CONFIRMED: `pct set` has `--delete <string>`, "A list of settings you
  want to delete", so the per-device `pct set <drill-vmid> --delete net0`
  shape in section 7 stands.
- CONFIRMED: `pct destroy` has `--purge <boolean>` (default 0) and
  `--destroy-unreferenced-disks <boolean>`, as used in the cleanup shape.
- REFUTED: there is no `proxmox-backup-manager backup-info` subcommand on
  PBS 4.2.14 (the command exists in no form in the installed usage;
  neither a backup-info nor a snapshot-list subcommand is offered). The
  bounded listing behind the aggregates above is therefore the host-side
  `pvesm list <pbs-storage>` volume listing (section 3 placeholder),
  reduced server-side to counts, dates, and sizes; no volume identifier
  was brought into this document.

Resource gates at refresh time (actuals, thresholds from section 6;
re-sample immediately before any execution, as section 9 already warns):

| Gate | Actual now | Threshold (section 6) | Result |
|---|---|---|---|
| MemAvailable | 8,519,492 KiB to 8,873,048 KiB (about 8.1-8.5 GiB of 62 GiB; samples at 19:32 and 19:38) | abort below 8 GiB | PASS at sample time, narrow and flapping (section 9 re-sampled below 8 GiB minutes after a pass); the approval-time warning below applies |
| Load average (16 cores) | 22.27 / 22.26 / 23.01 at 19:32; 19.58 / 20.77 / 22.16 at 19:38 | abort above 24 (cores x 1.5) | PASS, narrow margin |
| Swap | 1,336 KiB to 3,260 KiB free of 15 GiB | no explicit section 6 abort threshold | Recorded warning only: swap is effectively full |
| Thin-pool data | 75.16% | abort at or above 85% | PASS |

Sentinel file class: `<sentinel-file>` must be a small STATIC,
package-owned file whose content does not change at boot. `/etc/hostname`
is unsuitable inside LXC (rewritten at boot with the drill hostname,
which would cause a false mismatch); use e.g. `/etc/os-release` from the
source guest, confirmed static at execution time. Nothing was hashed in
this refresh. At execution time, and only then, hash the chosen sentinel
from the source guest read-only (agent/console or a file-level restore,
per section 3), record the hash only in the drill log outside this
repository, and compare it against the same path hashed inside the drill
guest after boot. If the chosen sentinel is absent in the source guest
at execution time, stop and select another static package-owned file of
the same class before restoring; do not substitute a file after boot.

```text
CONCISE APPROVAL REQUEST - Gate 2B restore drill (NOT authorized yet)
Source class: smallest recent container-class snapshot series; 1 core /
512 MiB, 2 GiB virtual, no passthrough devices, not protected, not
infrastructure-named; no identifiers are recorded in the repository.
Snapshot: the then-most-recent snapshot of that same series, re-measured
at execution time (at refresh: the 2026-12-10 snapshot, completed age 0
days, series ages 0/1/2/13 days).
Target: existing thin-provisioned storage class only (<target-storage>);
no thick target (VG free is 8.00 GiB). Expected footprint: under 5 GiB
written (about 1.2 GiB restored data plus first-boot margin, against
about 202.7 GiB thin-pool free at refresh).
Isolation: delete every net* device before first start and confirm none
remains; no bridge is attached. Caps: 1 core / 512 MiB, no larger than
the source config.
Checks: timed restore (timestamps plus /usr/bin/time -p around
pct restore); disconnected boot to OS-ready; sentinel sha256 of a static
package-owned file (e.g. /etc/os-release; NOT /etc/hostname, which LXC
rewrites at boot) hashed read-only from the source guest at execution
time and compared in the drill guest. The operator must also confirm at
approval time that the source guest is non-critical and stateless
(NOT VERIFIED by configuration inspection alone).
Cleanup: pct destroy <drill-vmid> --purge 1
--destroy-unreferenced-disks 1, then verify absence of the drill guest
and its volumes.
Stop conditions: any network device cannot be removed (do not start;
destroy instead); sentinel hash mismatch (failed drill); or the
re-measured margins are gone - MemAvailable below 8 GiB, load average
above 24 on 16 cores, or thin-pool data at or above 85% (stop before
creating anything, and re-sample: one earlier sample passed memory by
minutes and the next failed it, section 9).
Gate 2B explicitly NOT authorized by silence; approve with: restore drill <one-time>
```

### Gate 2B refresh NOT RUN

- No restore, guest creation, guest start, guest stop, or destroy.
- No verification run and no file-level restore.
- No sentinel file was read or hashed, in the source guest or anywhere.
- No schedule, job, retention, or configuration change of any kind.
### A3 source qualification (2026-12-10, issue #26) - WAITING APPROVAL

Read-only qualification pass on 2026-12-10 evening (host clock +01:00).
No restore, guest creation or start, unlock, snapshot, or host change was
executed. Methods: PBS backup-volume listing through the PVE storage
listing (aggregates only), hypervisor config flags per guest, and
read-only `pct exec` inspection inside running container candidates
(service classes, listening-port classes, cron/timer counts, directory
size classes, mount classes; no unit name, address, port number beyond
well-known classes, file content, or credential value was recorded).
All sizes below are rounded aggregates; all identifiers stay placeholders
(table at the top of this document).

#### Qualified source

| Item | Observed (rounded) |
|---|---|
| Sanitized role | Overlay/tunnel container, smaller of the two running guests in that inventory role class (`guest-inventory.md`) |
| Most recent snapshot | From the 2026-12-10 02:00 backup run, age under 1 day at qualification; series of 4 snapshots (recent three about 0.64 GiB logical, oldest about 1.14 GiB) |
| Logical snapshot size | About 0.64 GiB |
| Virtual disk | 2.00 GiB, about 58.5% allocated on the thin pool (about 1.2 GiB written) |
| Source guest state | Running at qualification time |
| Config | 1 core, 512 MiB memory, 512 MiB swap, unprivileged, 1 network device, root disk only: no mount-point devices, no device passthrough, protection flag clear |

Exclusions applied, in order:

- The stale-locked guest of section 8 (A1) is excluded explicitly. It is
  still the single locked guest (`backup` lock present) and its only PBS
  snapshot is the incomplete 2026-12-08 one, which is also why its series
  looked smallest by logical size. It must not be used, and no unlock is
  proposed or bundled here.
- Any protected guest, any Forge/Herdr guest, the NAS VM, the PBS
  appliance container, the DNS-role guests, and the Docker host are
  excluded by role class and by live config hostname class; the qualified
  source matches none of those classes.
- Running candidates with device passthrough or mount-point devices were
  excluded (restored copies would claim host devices or shares).

Next candidates examined and not chosen: the second overlay/tunnel twin
(about 0.73 GiB logical, same 1 core / 512 MiB shape, same service
profile) is the fallback if the smaller twin is ever disqualified; the
next running candidate (about 1.50 GiB logical, 2 cores, 2048 MiB) was
rejected for qualification because it runs one application-class service
whose name is withheld here and holds application data classes of
512 MiB-1 GiB under its application directory and 100-512 MiB under its
home directory. Stopped candidates were not entered (starting a guest is
a mutation) and their inside state is `NOT VERIFIED` by this pass.

#### Statelessness evidence for the qualified source

Measured read-only inside the running source guest:

| Check | Result (classes and counts only) |
|---|---|
| Running services | 11 total: 9 system-base (including remote-admin and scheduler classes), 1 tunnel/mesh client service, 1 local mail relay service; 0 failed units |
| Process classes | System-base, tunnel/mesh client, and unnamed kernel/application-internal processes only; no database, container-runtime, web-server, or file-server process class |
| Binaries present (checked list) | Tunnel client and local mail relay only; container runtime binaries absent (0 running containers), no database or web-server binary in the checked list |
| Listening sockets | 10 total (3 loopback, 7 non-loopback; 4 TCP, 6 UDP): 1 remote-admin, 2 mail, 1 other well-known, 6 ephemeral; 0 web, 0 DNS, 0 database, and 0 file-sharing port classes |
| Cron and timers | Root crontab 0 active lines; system cron files present at the usual small counts; 7 active timers, system-class or unmatched by any workload pattern (no database, backup, web, or tunnel timer class) |
| Data directory size classes | `/var` and `/var/lib` in the 100-512 MiB class; `/opt`, `/srv`, `/root`, `/home`, `/usr/local` each under 10 MiB; `/var/lib` subdirectories are system-state (one at 10-100 MiB), cache (10-100 MiB), log (under 10 MiB), and 13 other-state directories each under 10 MiB; no database-state or container-state directory class present |
| Mail queue state | Local mail spool files 0, queue shows the empty-queue status line only |
| Tunnel configuration state | Tunnel service is invoked in remotely managed form (a token-style argument is present; no local config-file or credentials-file argument); the usual tunnel state/config directories under the system config roots and the guest home directory are absent; one nonstandard tunnel configuration location holds 2 small files (under 10 MiB class) |
| Mounted shares | None: no mount-point devices in the hypervisor config and 0 external (network/filesystem-passthrough) mounts inside the guest |
| Root filesystem | About 703 MiB used of about 1946 MiB total (`df`, rounded) |

Verdict: **EVIDENCE FOR STATELESS** in the data sense required by
section 3 criterion 2: no database, file-server, container, web, or
application-data service was found, no mounted share exists, the mail
queue is empty, and no application data directory exceeds the
under-10 MiB class outside system/cache areas. One caveat is recorded
plainly: the tunnel client holds deployment configuration (its unit
override and the small configuration location above), so losing the
guest loses that configuration and would require re-provisioning it
from the operator's tunnel administration, even though it holds no user
data and no local tunnel state directory was found. If the operator
counts that configuration as unique state, the correct conclusion is
`NO QUALIFIED SOURCE` from this pass and Gate 2B must not proceed on
this candidate; that judgement is part of the approval sentence below.
The rejected next candidate above is the counterexample that keeps this
verdict honest: size alone would have ranked it third, while its
application service and data classes disqualify it.

#### Drill preconditions at qualification time (2026-12-10 19:19 +01:00)

| Item | Observed | Status |
|---|---|---|
| Thin-pool data | 75.16% of 816.21 GiB | PASS (below the 85% abort limit) |
| Volume group free | 8.00 GiB of 952.87 GiB | PASS for thin target only; thick target remains forbidden |
| PBS filesystem | 15.64% used of about 2 TiB | PASS (recorded) |
| MemAvailable | 8.4 GiB at the final recheck, but 7.6-8.6 GiB across rechecks in the same evening window | BORDERLINE: at or below the 8 GiB abort threshold at times; must pass at execution moment |
| Load average | 23.05 / 24.67 / 24.54 on 16 cores | Recorded; host was busy at qualification time, prefer a quieter window at execution |
| Active tasks | 0 running tasks, 0 heavy (backup/verify/GC/prune) tasks | PASS (must be 0 heavy at execution too) |
| PBS/PVE schedules | GC daily 03:00; prune daily 03:30; verify job Sun 05:00; enabled backup daily 02:00; disabled backup daily 07:00 (all rechecked read-only) | PASS (recorded) |
| SATA CRC (disk-health log, aggregate) | Latest run 2026-12-10 19:12: delta 0 against the prior run, cumulative maximum counter 7,570, reallocated/pending nonzero on 0 disks; the 17:53 run that day recorded +85 against the 2026-12-08 baseline, with no further growth at 19:12 | PASS at latest run; abort on any new jump (see below) |
| Disposable VMID availability | A free ID exists in the 9000-9999 range | PASS (existence only; resolved via next-id query at execution, never recorded) |

#### Proposed drill with the qualified source (NOT RUN)

Resource caps and isolation, before first boot: restored config capped
at the source shape (1 core, 512 MiB memory, 512 MiB swap; option
spellings confirmed in `man pct` on 2026-12-10), autostart disabled,
disks on `<target-storage>` only, and every network device deleted (no
NIC at all, no bridge). If any network device cannot be removed, do not
start the guest; destroy it instead.

Exact redacted command shape (`<drill-vmid>` is a fresh unused ID
resolved at execution and used once; `<backup-volume-id>` is the most
recent snapshot of the qualified series from the listing at execution
time):

```bash
date -Is
/usr/bin/time -p pct restore <drill-vmid> <backup-volume-id> --storage <target-storage>
date -Is
pct config <drill-vmid>
pct set <drill-vmid> --onboot 0
pct set <drill-vmid> --cores 1 --memory 512 --swap 512
pct set <drill-vmid> --delete net0        # repeat for every net* device listed
pct config <drill-vmid>                   # confirm: no net device remains
date -Is
pct start <drill-vmid>
pct status <drill-vmid>
```

Timing checkpoints, each stamped with `date -Is` into the drill log
(kept outside this repository): pre-flight start, restore start,
restore end (restore duration = recovery-time data point), guest start,
OS-ready observed, checks end, destroy end.

Boot check: from the console, confirm only that the guest reaches its
login prompt / OS-ready banner class while disconnected. No credential
is entered and no network service is contacted; a guest that needs a
network to reach that state fails criterion 5 and is destroyed, not
attached to a bridge.

Integrity check (read-only commands; hash values go only to the drill
log outside this repository). Before the drill, record the source
hashes; after boot, hash the same files in the drill guest and compare.
Any mismatch is a failed drill even if the guest boots:

```bash
pct exec <source-vmid> -- sha256sum /etc/os-release /etc/hostname <sentinel-file>
pct exec <drill-vmid> -- sha256sum /etc/os-release /etc/hostname <sentinel-file>
df -h /                                                          # in drill guest, via exec or console
journalctl -b -p err --no-pager                                  # in drill guest: filesystem/IO error classes only
```

`<sentinel-file>` is one small stable operator-chosen file inside the
source guest, recorded in the drill log. The `df`/journal output is
read for error classes only; no addresses, unit names beyond classes, or
file contents are copied into this repository.

Cleanup (drill guest only, triple-checked against the drill log), then
confirm the production guests are untouched by count and by the pre-drill
config comparison recorded in the drill log:

```bash
pct status <drill-vmid>   # shutdown only if reported running
pct shutdown <drill-vmid> 2>/dev/null || true
pct destroy <drill-vmid> --purge 1 --destroy-unreferenced-disks 1
pct list
test ! -e /etc/pve/lxc/<drill-vmid>.conf && echo absent-ok
pvesm list <target-storage>
lvs | grep <drill-vmid>
```

Abort conditions (stop before creating anything, or destroy the drill
guest untouched if already created): thin-pool data at or above 85%;
MemAvailable below 8 GiB; any active backup, GC, prune, or verify task;
a SATA CRC jump against the previous disk-health run; any network
device that cannot be removed; any hash mismatch or filesystem error at
boot checks. On abort after creation, run the cleanup block above and
record the abort reason; do not widen the drill's access to make it pass.

End state remains **WAITING APPROVAL**. Operator confirmation template
(one sentence, sent explicitly; it also covers the tunnel-configuration
caveat above):

> I approve Gate 2B restore drill from the overlay/tunnel container
> source (smaller of the pair) to a disposable NIC-less guest, with
> destroy cleanup afterwards.

### A3 NOT RUN

- No restore, guest creation/start, destroy, unlock, or lock change.
- No sentinel hash was taken in this pass; the hash commands above are
  listed for the approved drill only.
- No schedule, retention, prune, GC, verify-job, or notification change.
- No entry into stopped guests, the NAS guest, or any protected guest;
  inside state of stopped guests remains `NOT VERIFIED`.
- No `git push`, merge, or tag.

## 8. A1 investigation: PBS backup job errors (2026-12-10, issue #26)

Read-only investigation of the backup errors recorded in section 6. No lock
was removed, no guest was unlocked, started, stopped, or snapshotted, no
backup or verification was run, and no schedule was changed. All values
below are aggregates or sanitized roles; no host, guest, storage, datastore,
or address identifier is recorded.

### Root cause verdict: CONFIRMED (stale backup lock)

One running container-class guest (2 cores, 2048 MiB configured, not
protected; position 26 of 28 in backup job order) has carried a `backup`
lock since 2026-12-08 19:26, when a manually started multi-guest backup
(parent task started 2026-12-08 15:41) reached that guest as its last item
and then died mid-guest: the preceding guest had just been interrupted by
a signal at 19:26:23, the affected guest's backup started at 19:26:23 in
snapshot mode, its PBS-side backup task ran 19:26:25-19:26:27 and ended
while removing the incomplete snapshot ("Directory not empty"), and the
parent task ended with an unexpected-control-message error. The lock
acquired for that guest was never released. The reason the parent task
died (dropped session versus deliberate termination) is `NOT VERIFIED`.

Both subsequent scheduled runs therefore failed that one guest instantly
at its turn: "guest is locked (backup)" paraphrased, at 02:43:32 on
2026-12-09 and 02:43:53 on 2026-12-10, the same second the preceding guest
finished. The other 27 guests completed in both runs, including the guest
after it. This is PVE-side stale-lock contention, not a PBS connection or
storage failure in those two runs, not an overlap between the 02:00 and
07:00 backup jobs (the 07:00 job is disabled and produced no task), and
not a snapshot-mode failure (the lock check happens before any snapshot
is taken). A shutdown attempt on the affected guest on 2026-12-09 18:52
also failed with the same locked error, confirming persistence between
the two scheduled runs.

Residual `NOT VERIFIED` items: completeness of the affected guest's only
PBS snapshot (dated 2026-12-08T18:26:23Z, the interrupted run's start;
no snapshot exists for 2026-12-09 or 2026-12-10), the exact cause of the
2026-12-08 parent-task death, and the TrueNAS scrub schedule (not visible
from the hypervisor; the NAS guest was not entered for this ticket).

### Evidence (aggregates, host-local times +01:00)

Last three scheduled 02:00 backup runs (enabled job, snapshot mode):

| Run start | End | Guests started / finished | Result | Failing step (sanitized) |
|---|---|---|---|---|
| 2026-12-08 02:00:04 | failed at storage activation, 0 guests started | 0 / 0 | job errors | PBS storage could not be activated: backup service unreachable (no route to host, paraphrased) |
| 2026-12-09 02:00:01 | 03:06:55 (66.9 min) | 28 / 27 | job errors | position 26 of 28: running container-class guest, "locked (backup)" at 02:43:32 |
| 2026-12-10 02:00:06 | 02:49:05 (49.0 min) | 28 / 27 | job errors | position 26 of 28: same guest class, "locked (backup)" at 02:43:53 |

Intervening manual activity that explains the lock's origin:

| When | Activity (aggregate) | Outcome relevant to A1 |
|---|---|---|
| 2026-12-08 15:41:31 | multi-guest manual backup, 27 guests started | 24 finished; first guest failed on a PBS backup-connect error; a large running container was interrupted by signal at 19:26:23; the affected guest (last item) started at 19:26:23; parent then died with an unexpected-control-message error, leaving its `backup` lock and a leftover `vzdump` guest snapshot |
| 2026-12-08 20:01:12 | small manual backup run, 3 guests started | 1 finished, 1 interrupted by signal, parent died with the same control-message error; affected guest not included |
| 2026-12-09 01:02-01:37 | seven single-guest manual retries | mostly repeated signal interruptions of one large container, one transient locked VM guest, one success, and a final stop-mode VM backup failing on its guest-shutdown command (ended 01:47:17); none targeted the affected guest |
| 2026-12-09 18:52 | shutdown attempt on the affected guest | failed: guest still locked |

Lock state at investigation time (2026-12-10, about 19:00):

| Item | Observed |
|---|---|
| Guests with any lock in config | 1 of 30 (28 containers, 2 VMs) |
| Lock on the affected guest | `backup`, still present; guest itself running |
| Owning task | the 2026-12-08 15:41 manual parent task; its process is no longer alive and no task is active on the host (0 active tasks) |
| Leftover guest snapshot | the affected guest still lists a `vzdump` snapshot from the interrupted run |
| Affected guest PBS snapshots | exactly 1, dated 2026-12-08T18:26:23Z (the interrupted run); none on 2026-12-09 or 2026-12-10; completeness `NOT VERIFIED` |

PBS-side cross-check (read-only task listing inside the backup appliance):
27 PBS backup tasks, all OK, in each of the 2026-12-09 and 2026-12-10 02:00
windows, matching the 27 finished guests; no PBS backup error in either
window. The 2026-12-08 19:26:25 PBS backup task for the affected guest is
the incomplete-snapshot removal failure quoted above. Context only: the
eleven scheduled runs from 2026-11-28 through 2026-12-08 all failed at
PBS storage activation with 0 guests started, and the last fully clean
scheduled run before them was 2026-11-27 (27 of 27); that reachability
pattern is separate from the lock failure and had already ended by the
2026-12-08 daytime manual runs.

Schedule overlap matrix for the failure windows:

| Window | 2026-12-09 | 2026-12-10 | Overlap with the 02:43 lock failure? |
|---|---|---|---|
| Backup (enabled) 02:00 | 02:00:01-03:06:55, job errors | 02:00:06-02:49:05, job errors | is the failing run |
| Garbage collection 03:00 | 03:00:00-03:24:11, OK | 03:00:00-03:20:01, OK | No: on 12-09 it overlapped only the final guest upload (until 03:06:51), after the 02:43:32 lock failure; on 12-10 it started after the backup ended |
| Prune 03:30 | 03:30:00, OK | 03:30:00, OK | No |
| Verify Sun 05:00 | configured, not yet run | configured, not yet run | No (first scheduled run 2026-12-13) |
| Backup (disabled) 07:00 | disabled, no task | disabled, no task | No |
| TrueNAS scrub | `NOT VERIFIED` | `NOT VERIFIED` | unknown; not entered |

Subsequent runs: none. As of the investigation (2026-12-10 about 19:00),
the 2026-12-10 02:00 run is still the latest backup overall, and it is the
single most recent result; no later backup has succeeded or failed yet.
If the lock is still present at the next scheduled start (2026-12-11
02:00), that run is expected to fail the same guest the same way, with the
other guests unaffected.

### Safe resolution proposal (NOT executed; each step needs its own approval)

Preferred path, in order:

1. Separate approval for a lock-removal procedure only (text below). No
   backup, snapshot, or schedule change is bundled with it.
2. Decide the fate of the leftover `vzdump` guest snapshot and of the
   single incomplete 2026-12-08 PBS snapshot under the same or a separate
   explicit approval; neither removal is part of the default proposal.
3. Let the next scheduled 02:00 run be the retry. A manual single-guest
   backup retry is a separate approval and is not needed to test the fix.
4. Optional schedule stagger, only under a schedule-change gate: the
   2026-12-09 GC overlap (03:00 start during a long backup tail) caused no
   failure, so no stagger is required by this evidence. If backup duration
   regularly exceeds 60 minutes, moving GC later can be considered then.
5. Operational rule from this incident: after any backup task is
   interrupted, killed, or ends with a control-message error, check guest
   locks (`pct config` / `qm config` lock field) before the next scheduled
   run, and avoid starting manual multi-guest backups in the hours before
   the 02:00 scheduled run.

Lock-removal procedure (procedure text only; identifiers resolved live,
never recorded here), after the abort conditions below pass:

```bash
pct config <affected-guest-vmid>        # confirm: lock shows backup, nothing else changed
pct status <affected-guest-vmid>        # confirm: guest running and responding as before
pct listsnapshot <affected-guest-vmid>  # record snapshot list; see abort conditions
pvesh get /cluster/tasks                # confirm: no active task involves this guest
pct unlock <affected-guest-vmid>        # the single mutating step
pct config <affected-guest-vmid>        # confirm: no lock line remains
pct status <affected-guest-vmid>        # confirm: still running, unchanged
```

Abort conditions (stop and escalate if any holds): any active task
involving the guest or any backup task active at all; the owning task
process alive again (reused PID running a backup); the guest stopped,
errored, or showing a lock other than `backup`; more than one guest
locked; the leftover `vzdump` snapshot still present without an explicit
decision on its fate; thin-pool or storage errors appearing in fresh task
logs; or the guest config differing from the state recorded here. If the
unlock command fails, change nothing else and escalate.

After a future approved unlock, success criteria are: no lock line in the
guest config, guest still running, and the next scheduled 02:00 run
finishing that guest (28 of 28 or job-OK). If the next run fails the same
guest for a new reason, stop; do not unlock repeatedly.

### A1 NOT RUN

- No unlock, lock removal, snapshot deletion, or any guest start, stop,
  shutdown, snapshot, or reconfiguration. No unlock was performed.
- No backup, verification, restore, or file-level restore was run.
- No schedule, retention, prune, GC, verify-job, or notification change.
- No entry into the NAS guest; scrub state remains `NOT VERIFIED`.
- No `git push`, merge, or tag.

### Addendum 2026-12-11: stale-lock condition gone (live re-check)

Live re-check on 2026-12-11 found: NO lock line in any guest config (the
affected container-class guest included), no leftover `vzdump` snapshot
on the affected guest, the guest running, and 0 active tasks. PBS holds
fresh snapshots for that guest dated 2026-12-09, 2026-12-10 and
2026-12-11 — i.e. its backups are succeeding again and the stale-lock
condition is gone. By what mechanism the lock was removed between
2026-12-10 evening and 2026-12-11 is `NOT VERIFIED`; no mechanism is
claimed here. No unlock command was executed by master.

The 2026-12-11 02:00 run still ended "job errors" overall: a different
guest failed, and which one was not identified in this pass. The success
criterion from this section is met for the affected guest; the whole job
is not claimed green.

### Addendum 2026-12-11 (afternoon): signature-ambiguity correction and approved unlock

Live re-check on 2026-12-11 afternoon corrects the preceding addendum;
the section 8 history above is not rewritten. The guest that failed the
2026-12-11 02:00 run, locked at 02:39, is a running container-class guest
(2 cores / 2048 MiB, the same signature section 8 recorded) carrying lock
`backup`, with a leftover `vzdump` snapshot dated 2026-12-08 19:26:23;
its only PBS snapshot is that incomplete 2026-12-08 one. The other
2-core / 2048 MiB container, the candidate section 8 originally identified
by signature alone, shows no lock, no snapshot residue, and fresh PBS
snapshots dated 2026-12-09, 2026-12-10, and 2026-12-11. The section 8
identification by signature alone is therefore ambiguous between the two
same-signature guests. The still-locked guest is the setup/test
container-class guest (role class only; no name or identifier recorded
here).

Action executed 2026-12-11 under operator approval: `pct unlock` on that
guest only (`pct unlock <affected-guest-vmid>`, placeholder as elsewhere
in this document) returned exit status 0; the lock line is gone and the
guest is running. On 2026-12-11 the operator explicitly chose KEEP
for its leftover `vzdump` guest snapshot. No snapshot deletion was
performed and none is proposed here; the snapshot remains in place,
and any future removal needs its own explicit approval. There were
0 active tasks at unlock time.

The 2026-12-11 02:00 run ending "job errors" is fully explained by this
guest (locked at 02:39), correcting the preceding addendum's "a different
guest failed, and which one was not identified" statement. The next
02:00 run is the retry; 28 of 28 is expected if nothing else fails. That
outcome is not yet observed.

## 9. Gate 2A re-verification (2026-12-10, later)

Read-only re-verification of the section 6 recorded state, performed
2026-12-10 19:26-19:28 (+01:00) against the running PBS appliance
container. No verification was executed, no job was created, modified,
or removed, and no other file was touched. All values are aggregates;
no host, guest, storage, or datastore identifier is recorded.

| Item | Expected (section 6) | Observed now | Verdict |
|---|---|---|---|
| PBS version | `proxmox-backup-server 4.2.14-1`, running version `4.2.14` | `versions` output identical: 4.2.14-1, running 4.2.14 | MATCH |
| Verify job | exactly one, `weekly-verify`, `Sun 05:00`, ignore-verified true, outdated-after 30 days, read-threads 1, verify-threads 4 | `verify-job list` shows exactly that one job; `verify-job show weekly-verify` fields identical (ignore-verified 1, outdated-after 30, read-threads 1, verify-threads 4, schedule `Sun 05:00`, store unchanged) | MATCH |
| Prune job | daily 03:30, keep-daily 7, keep-weekly 4, keep-monthly 6 | one prune job, schedule 03:30, same retentions, not disabled | MATCH |
| Garbage collection | daily 03:00; last run ended 2026-12-10 about 03:20, OK, about 20 minutes, 0 pending chunks | schedule 03:00; last run ended 2026-12-10 03:20:01, OK, 20m 1s, 0 B pending; next run 2026-12-11 03:00 | MATCH |
| Backup jobs (`jobs.cfg` schedule fields only) | enabled daily 02:00; disabled daily 07:00 | enabled 1 at 02:00; enabled 0 at 07:00 | MATCH |
| Datastore | 1 datastore; filesystem about 15.6% used of about 2 TiB, about 317 GiB chunk data | 1 datastore; underlying filesystem 2.0T total, 321G used, 1.7T available, 16% used | MATCH (approximate) |
| Verify execution | NOT RUN in Gate 2A; first scheduled run 2026-12-13 05:00 | no verify or verify-job task in the bounded task list (limit 200 returned 177 tasks covering 2026-12-05 to 2026-12-10); no task running at check time | MATCH, still NOT RUN |
| Latest backup run | 2026-12-10 02:00 run ended with "job errors" (1 locked guest, others completed) | PBS-side today-aggregate unchanged: 27 backup tasks, all OK, 02:00:07-02:49:01; no later backup run exists, so the section 6 / A1 parent outcome (job errors, locked guest) remains the latest backup result. Today's prune job (03:30) and garbage collection (03:00-03:20) each ended OK | MATCH |

Resource gates at check time (one-minute actuals, thresholds from
section 6):

| Gate | Actual | Abort threshold | Result |
|---|---|---|---|
| MemAvailable | 8,541,084 KiB (about 8.1 GiB of 62 GiB) at 19:26-19:28; swap 15 GiB used, only 340 KiB free. STALE WITHIN MINUTES: an independent re-sample at 19:29-19:30 read about 6.1-7.5 GiB, below the abort threshold (review run b1184ba9) | abort below 8 GiB | PASS at sample time, FAIL on re-sample - execution readiness must be re-sampled immediately before any run; currently the memory gate would abort |
| Load average (16 cores) | 23.07 / 22.95 / 23.46 (1/5/15 min) | abort above 24 (cores x 1.5) | PASS, narrow margin; load is high in absolute terms |
| Thin pool data | 75.16% of 816.21G (section 6: 75.06%) | abort at or above 85% | PASS |
| Pressure | memory: some avg60 0.02, full avg60 0.02; cpu: some avg10 21.21, avg60 21.44 | (recorded actuals only) | recorded |

A1 findings (cited from the A1 section above, not re-investigated here): the
02:00 backup "job errors" in the 2026-12-09 and 2026-12-10 runs were one
guest failing instantly with a stale `backup` lock ("guest is locked
(backup)", position 26 of 28, at 02:43:32 / 02:43:53 respectively), while
the other 27 guests completed in both runs. Root cause confirmed by A1:
a manually started multi-guest backup died mid-guest on 2026-12-08 and
never released that guest's lock. No lock state was checked or changed
by this re-verification.

Conclusion: **STILL CONFIGURED, drift NONE** (configuration only). Every
section 6 field re-checked above is unchanged. Verification execution
remains **NOT RUN** and is **not currently execution-ready**: the PBS
4.2.14 scoping constraint stands (no single-snapshot/group scope,
full-datastore scan forbidden), the memory gate re-sampled below its
abort threshold minutes later, and the first scheduled run is
2026-12-13 05:00.

## 10. Gate 2B execution (2026-12-10, one-time)

Gate 2B was executed once under the operator's one-time approval of
2026-12-10, given after the section 7 approval-request block was
presented; that block includes the operator confirmation that the source
guest class is non-critical and stateless, recorded here as part of the
approval. Only the procedure in section 7 (refresh) was followed:
hard resource gates, source selection, sentinel capture, timed restore
to the existing thin target, network isolation before first start,
disconnected boot checks, and full cleanup. Aggregates only below; no
identifier resolved at execution time is recorded.

### Hard gates (sampled twice, 10 s apart, immediately before restore)

| Gate | Sample 1 | Sample 2 | Worse actual | Threshold | Result |
|---|---|---|---|---|---|
| MemAvailable | 11,893,988 KiB (11.34 GiB) | 12,076,368 KiB (11.52 GiB) | 11.34 GiB | abort below 8 GiB | PASS |
| Load average (1 min, 16 cores) | 11.93 | 12.55 | 12.55 | abort above 24 | PASS |
| Thin-pool data | 75.16% | 75.16% | 75.16% | abort at or above 85% | PASS |
| Active tasks | PVE active backup-class tasks 0; PBS active task list empty (0) | checked after the sample pair | 0 | abort if any backup/prune/GC/verify task active | PASS |

On the installed PBS the listing subcommand is the singular
`task list` form; with its default (active tasks only) it returned an
empty list. An earlier sample the same evening also passed all gates
(MemAvailable about 11.0 GiB worse of its pair, load 12.37 worse,
pool 75.16%, no active tasks). VG free was 8.00 GiB, so no thick
target was used.

### Source selection (runtime resolution, aggregates only)

Three container-class series matched the section 7 class (current
config 1 core / 512 MiB, no passthrough, not protected, excluding the
protected and infrastructure classes). The smallest by most-recent
logical snapshot size, then by written data, was chosen:

| Item | Actual |
|---|---|
| Series snapshot count | 4 |
| Snapshot ages (completed days) | 0, 1, 2, 13 |
| Most recent snapshot date | 2026-12-10 |
| Most-recent logical snapshot size | 0.636 GiB |
| Virtual disk size | 2.00 GiB |
| Written data on source disk | 58.49% (about 1.170 GiB) |
| Source guest state at selection | running (restore source only) |

### Sentinel

Path class: `/etc/os-release`, a small static package-owned file in
the source guest, hashed read-only before the restore. The hash value
was kept only in temporary host-local execution state, never in this
repository, and that state was deleted during cleanup. Result in the
drill guest after boot: **MATCH**.

### Restore (timed, thin target only)

| Item | Actual |
|---|---|
| Restore start | 2026-12-10T20:12:35+01:00 |
| Restore end | 2026-12-10T20:12:48+01:00 |
| `time -p` real | 13.71 s |
| Exit status | 0 |
| Target | existing thin-provisioned LVM storage only (verified storage type is the thin class); no thick target |

A fresh unused ID was allocated at execution time and checked for
collision before use; no allocated value is recorded here.

### Isolation before first boot

- Network devices in restored config: 1 before, **0 after** deletion
  (deleted before any start; no bridge attached).
- Disk volumes: 1, on the thin target only; 0 on any other storage.
- Passthrough-like devices: 0.
- Autostart: the restored config carried an `onboot` field and that
  field was deleted. `onboot` is itself the PCT autostart flag (there is
  no separate autostart setting); after deletion the drill guest had no
  autostart flag.
- Caps: restored already at the source caps (1 core, 512 MiB), so no
  cap change was needed and none exceeded the source.

### Boot and checks (disconnected, no network device)

| Item | Actual / result |
|---|---|
| Start command time | 2026-12-10T20:13:08+01:00 |
| Boot to running | running at first poll, about 10 s after the start call returned (the start call itself took 8.3 s); in-guest read-only checks below then executed successfully, indicating the OS was ready; no console visual check was separately recorded |
| Sentinel `/etc/os-release` sha256 | MATCH |
| Root filesystem (`df -h /`) | 2.0G total, 705M used, 1.1G available, 39% used; not read-only per `df` output (`findmnt` was NOT RUN - see NOT RUN list) |
| Journal (`-b -p err`, last 30 lines) | 10 lines returned; 0 filesystem/I/O error hits; 0 error-word hits |
| Config comparison vs source | cores, memory, and virtual disk size identical (1, 512 MiB, 2 GiB); deviations are only the removed network device, the target storage, the fresh ID, and the guest name derived from that fresh ID |
| Checks end | 2026-12-10T20:13:26+01:00 |

Restore-to-checks-end elapsed time was about 51 s (restore 13.71 s,
boot-to-running about 10 s, remainder isolation and checks). The exact
cleanup end timestamp was not recorded, so no end-to-end drill wall
time including cleanup is claimed.

### Cleanup and absence verification

Shutdown completed cleanly (exit 0, guest stopped), then destroy with
purge and unreferenced-disk removal completed with exit 0. Absence
was verified on all four checks:

| Check | Result |
|---|---|
| Guest absent from config listing | absent |
| Guest config file absent | absent |
| Volumes for the drill guest on the target storage | 0 |
| Logical volumes for the drill guest | 0 |
| Thin-pool data after cleanup | 75.16% (unchanged) |

Nothing remained for the drill guest; no hand deletion was needed.
The temporary execution state (including the sentinel hash) was
removed from the host as part of cleanup.

### Conclusion: PASS

All hard gates passed at execution time, the restore to thin storage
completed in 13.71 s, the isolated drill guest booted disconnected
in about 10 s with a writable root filesystem, no filesystem/I/O
errors in the bounded journal check, and the sentinel hash matched.
The drill guest and its volumes were fully removed and verified
absent. This proves one timed disconnected restore-and-boot of a
small container-class snapshot within the single-host failure domain
described in section 4; it does not change that domain. No commit was
made by the executing agent (master integrates).

### Gate 2B NOT RUN (this execution)

- No second restore: the one-time approval covered exactly one drill.
- No network-attached boot, no bridge, no production-network exposure.
- No `findmnt` record (rootfs evidence is the `df -h` output above).
- No console visual OS-ready check (evidence is first-poll running plus
  successful in-guest read-only checks).
- No PBS verification run (Gate 2A remains configure-only until the
  scheduled 2026-12-13 run; verification is not restore proof).
- No end-to-end wall-time claim including cleanup (cleanup end was not
  timestamped; recorded windows only).
