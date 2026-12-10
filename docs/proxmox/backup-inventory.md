# Backup inventory and recovery dependency graph

**Status**: inventory `PASS` (read-only); restore tests `NOT RUN`; verification `NOT RUN`.

Read-only inventory of the Proxmox node `pve.example`, its PBS container `pbs.example`, and the NAS VM `storage.example` that serves the backup storage, taken on 2026-12-10. No restore was run, no retention was changed, and no Forge backup was touched. Hostnames, storage names, dataset names and VMIDs are placeholders per [CONTRIBUTING.md](../../CONTRIBUTING.md); no secret value is recorded here.

## Method

- PVE node: `pvesm status`, `/etc/pve/storage.cfg` (credential fields only checked for presence), `/etc/pve/jobs.cfg`, cron and systemd timers, installed backup binaries, rclone remotes, replication jobs, and a search of `/var/log/pve/tasks` for restore entries.
- PBS container: datastore, prune, verify, sync and remote configuration; GC status; snapshot counts; mounts; key file names (contents never read).
- NAS VM: pool health, dataset list, snapshot list, snapshot tasks, replication, cloud sync, root cron, NFS exports, and dataset quotas.

Not inspected in this pass: per-application dumps inside individual guests, drive SMART data, and the contents of datastore chunks.

## Inventory

### Proxmox backup jobs

| Job | Owner | Target | Schedule | Retention | State |
|---|---|---|---|---|---|
| `vzdump` to PBS | PVE administrator (`root@pam`) | PBS container on the same node; datastore on the NAS VM over NFS | daily 02:00, repeat missed | job: keep-daily 7, keep-weekly 4, keep-monthly 6 | enabled |
| `vzdump` to NFS dump | PVE administrator (`root@pam`) | NFS dump storage on the same NAS pool | daily 07:00 | keep-last 3, keep-weekly 1 | **disabled** |
| PBS prune | PBS administrator | PBS datastore | daily 03:30 | keep-daily 7, keep-weekly 4, keep-monthly 6 | enabled |
| PBS garbage collection | PBS administrator | PBS datastore | daily 03:00 | not applicable | enabled |

PBS `vzdump` job details:

- Snapshot mode, zstd level 4.
- Covers 28 guests (2 VMs and 26 containers). The PBS container itself and the protected containers are not in the list.
- Excludes the container path `/var/lib/zot/*` from every container backup.
- Target is the PBS datastore, which is not on local disk: it is an NFS mount from the NAS VM (see the graph below).
- Last run result and duration were not captured in this pass.

NFS dump job details:

- Disabled, so it never prunes or refreshes. About 240 GiB of archives dated 2026-06-07 remain under the dump storage, and one guest's archive is a partial `.dat` plus a leftover `.tmp` directory from an interrupted run.
- The storage is configured with `prune-backups keep-all=1`, so old files stay until removed by hand.
- Its target is the same NAS pool that holds the PBS datastore, so it is not a second failure domain.

### PBS datastore

| Item | Observed value |
|---|---|
| Location | NFS 4.2 mount from the NAS VM; 2 TiB dataset quota |
| Usage | ≈253 GiB used of 2 TiB (12%), deduplicated datastore content |
| Contents | 81 snapshots: 3 VM, 78 container |
| GC | daily 03:00; status last written 2026-12-09 03:24; 93,624 chunks, 0 removed, 1.7 GiB pending |
| Prune | daily 03:30, keep-daily 7, keep-weekly 4, keep-monthly 6 |
| Verify jobs | **none configured** |
| Sync jobs / remotes | none |
| Encryption | none (no datastore encryption and no client-side encryption key configured on the PVE storage) |

### NAS storage host

| Item | Observed value |
|---|---|
| Pool | raidz2 across four HDDs plus a cache device; `ONLINE`; last scrub 2026-11-29 with 0 errors |
| Datasets | the PBS datastore dataset has a 2 TiB quota; the dump dataset has none |
| Snapshot tasks | **none** |
| Replication tasks | **none** |
| Cloud sync tasks | **none** |
| Root cron | empty |
| Snapshots | 80 total; the only data-pool snapshot is on a cache dataset. No snapshot of the datastore or dump datasets |
| NFS exports | datastore exported read-write to the PVE node with AUTH_SYS and `no_root_squash`; dump exported broadly with `all_squash` |

### Other repositories (restic, backrest, borg, kopia, rclone)

| Tool | Finding |
|---|---|
| restic | binary installed on the PVE node; no repository, remote, timer or unit configured |
| rclone | binary installed on the PVE node; no remote configured |
| backrest | not installed |
| borg | not installed |
| kopia | not installed |

No independent repository exists on the PVE node, the PBS container, or the NAS.

### Application-native dumps

`NOT INSPECTED`: dumps produced inside individual guests (databases, app exports) were not enumerated in this pass. They may exist and are outside this inventory until a guest-by-guest check is run.

### Encryption and key storage

- PBS backups are unencrypted at rest: neither the datastore nor the PVE storage is configured with an encryption key.
- PBS TLS keys live in `/etc/proxmox-backup` on the PBS container root filesystem, which is on the PVE node's thin pool.
- NAS configuration and keys live on the NAS boot pool, also a VM disk on the same PVE node.
- No key escrow exists outside the node. Losing the node loses the data and the keys together.

## Recovery dependency graph

What must survive for what to be restorable:

| Backup asset | Requires, in order | Shared with |
|---|---|---|
| Any PBS snapshot | PVE node up → PBS container running → NFS mount → NAS VM running → NAS pool healthy | every other PBS restore |
| PBS container | PVE node thin pool (root filesystem) | all PBS restores |
| NAS VM | PVE node thin pool (boot disk) and the NAS pool disks | all backups and all restores |
| NAS pool | four HDDs in raidz2 (two-disk tolerance) plus the cache device | both backup targets |
| NFS dump archives | PVE node → NAS VM → NAS pool | nothing else |
| PVE host configuration | not backed up | nothing |

This recovery graph is not the runtime service graph in [service-dependency-graph.md](service-dependency-graph.md). The runtime graph is acyclic: services start in order and nothing running now waits on its own downstream. The recovery graph is circular, because a restore reverses the running order:

1. **The NAS VM cannot be restored from PBS while the NAS VM is down.** The PBS datastore is an NFS export served by that VM, so restoring it needs the datastore it is stored in.
2. **The PBS container cannot be restored from its own backups.** It is not included in the backup job, and its keys and configuration exist only on the PVE node's thin pool.

A restore order must therefore start from material that lives outside both loops: the PVE host configuration, the PBS configuration and keys, and the NAS configuration export. None of the three is backed up today.

## Backups never test-restored

| Backup set | Restore test | Verification |
|---|---|---|
| PBS snapshots of all 28 guests | `NOT RUN` | no verify job configured |
| NFS dump archives (2026-06-07) | `NOT RUN` | not applicable (plain archives) |
| NAS configuration | `NOT RUN`; no scheduled configuration export found in the inspected task types | not applicable |
| PBS container itself | **no backup exists** | not applicable |
| PVE host configuration (`/etc/pve`) | **no backup exists** | not applicable |

The PVE task history contains zero restore entries, so no restore has ever been recorded on this node. "Untested" is the observed state, not an assumption.

## Single-failure-domain risks

1. **One node holds everything.** The source guests, the PBS service, the datastore path, the NAS VM and both backup targets all run on `pve.example`. Node loss (hardware, theft, fire) destroys the sources and every backup copy at once. There is no offsite or second-host copy.
2. **One pool holds both backup targets.** The PBS datastore and the old NFS dumps are datasets on the same raidz2 pool; losing the pool (three disks, controller failure, or VM-level corruption) destroys all backups. There is no snapshot task and no replication to recover from a logical error.
3. **The NAS VM restore is circular.** Its backup lives on storage served by the VM itself, so recovering it needs a separate copy that does not exist.
4. **PBS itself is unprotected.** Its root filesystem and keys sit on the node's thin pool, with no backup of the container. Thin-pool data usage was measured at 75.02% in [host-optimization-audit.md](host-optimization-audit.md) and 81.95% on 2026-12-08 in [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md); the current value is `NOT VERIFIED` (see the measurement reconciliation below).
5. **No verification and no restore tests.** Silent chunk corruption would only be discovered during a real recovery, and the recovery time is unknown.
6. **The datastore is capped at 2 TiB.** At the measured usage (12% datastore content, 15.64% filesystem per `pvesm status`) there is headroom, but a full quota fails backups without a second copy.
7. **Backups are unencrypted on a permissive NFS export.** The datastore export uses AUTH_SYS with `no_root_squash`, so any process on the PVE node can read or rewrite it.
8. **Coverage gaps.** `/var/lib/zot/*` is excluded, the PBS container and the PVE host configuration are not backed up, and app-native dumps are unknown.
9. **Stale archives look usable.** The disabled NFS dump job left 240 GiB of June archives, including a partial one, with no pruning and no restore test.
10. **Schedule overlap is unmeasured.** GC (03:00) and prune (03:30) start 1 to 1.5 hours after the backup job; if a run lasts longer, PBS locks serialize them and a prune or GC can be skipped.

## Follow-ups (not executed here)

- Run one test restore of a small guest to a scratch VMID, then a larger one; record the result and elapsed time.
- Configure a PBS verify job and record its schedule.
- Add a real second failure domain: offsite copy, and/or a second host.
- Add NAS snapshot and replication tasks for the datastore dataset.
- Back up the PBS container configuration and the PVE host configuration.
- Decide the fate of the stale NFS dump archives (keep as cold copy or delete).
- Enumerate app-native dumps inside each guest.
- Capture last-run results and durations for both `vzdump` jobs.

## Measurement reconciliation

One physical quantity appears with different numbers in this directory. They are kept as measured, not averaged.

| Quantity | Value | Source command | When | Units and semantics | Status |
|---|---|---|---|---|---|
| PBS datastore content | ≈253 GiB, 12% of 2 TiB | PBS datastore status / chunk and index accounting | 2026-12-10 | Deduplicated content: each chunk counted once | `PASS` (recorded) |
| PBS NFS filesystem | 15.64% of 2 TiB | `pvesm status` on the PVE node | 2026-12-10 | Filesystem blocks used on the NFS mount; includes index files, GC-pending chunks and anything else in the dataset, and is not capped by the dataset quota | `NOT VERIFIED` as the same quantity |
| Thin-pool data | 75.02% of 816.21 GiB | audit batch `lvs`-family read | host audit | `data_percent` of the thin pool | `NOT VERIFIED` current |
| Thin-pool data | 81.95% of 816 GiB | `lvs -o lv_name,data_percent` | 2026-12-08 | `data_percent` of the same thin pool | `PASS` (recorded) |
| UDMA CRC, suspect disk | 7411 -> 7485 -> 7570 | `smartctl -A`, attribute 199 | 2026-12-08 to the 3 Gb/s test | Cumulative lifetime counter, dimensionless | `PASS` (monotonic timeline, not a conflict) |

The two PBS figures differ by accounting, not necessarily by time: datastore content excludes filesystem overhead and files outside the datastore, while `pvesm status` reports the whole NFS filesystem. The two thin-pool figures use the same command family and the same 816 GiB pool, so a different value means either a different measurement time or a different LV being read; the documents do not record which. Both are resolved by re-running both commands in the same minute, not by editing one number. The UDMA CRC values are not a discrepancy: the counter only grows, and each document recorded it at a different time.

## Boundaries

- Read-only inspection only; no retention change, no restore, no Forge backup access.
- Protected containers were not touched.
- Credential files were listed by name only; their contents were not read.
