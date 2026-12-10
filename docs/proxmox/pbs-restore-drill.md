# PBS verification job and isolated restore drill

Status: **DESIGN ONLY**. Nothing in this document has been executed beyond
read-only `--help` output and read-only status queries. Creating a verify job,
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
