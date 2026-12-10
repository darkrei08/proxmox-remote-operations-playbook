# Docker, tmpfs, cache and log retention classification (issue #28, H08)

Status: read-only classification pass, 2026-12-10 (host clock). No delete,
prune, vacuum, truncation, cache clear, volume removal, restart, or
reconfiguration was executed. Every change below is `WAITING APPROVAL`,
text only, with its rollback value. Row labels reuse
[guest-inventory.md](guest-inventory.md) and
[guest-rightsizing.md](guest-rightsizing.md); no guest ID, hostname,
address, serial, or workload-identifying container or volume name appears
here. Sizes are rounded to classes (GiB to two decimals where measured).
The log2ram overlay mechanics are already audited in
[proxmenux-audit.md](proxmenux-audit.md) and are summarized, not repeated,
here.

Method in brief: from the hypervisor (SSH, batch mode), the host was
measured directly and running guests were entered read-only (`pct exec`,
`qm guest exec`), resolving guests at runtime by role class only. The
protected guest class was skipped by boundary (no exec). Stopped guests
were not started. The Windows test VM was not entered (guest-exec disabled,
unchanged from Gate 3). Counts, sizes, and config values only were
collected; log file contents and secret values were never read. Docker
was measured with `docker system df` and inspect-format aggregates
(counts by state/driver/size bucket); container and volume names were
never emitted.

Classification legend: `ESSENTIAL` (working set or safety record, keep),
`RECLAIMABLE-VIA-SUPPORTED-RETENTION` (a supported bound or clean exists;
still gated), `DUPLICATED` (same content kept twice), `UNBOUNDED` (no
config bound in place), `UNKNOWN` (size known, disposability not).

## 1. Hypervisor host

Host root filesystem: 94 GiB class, 20% used. No storage pressure at host
level; every finding below is policy, not emergency reclaim.

| Consumer | Measured | Config in place | Class |
|---|---|---|---|
| journald (disk-side, via the log2ram keep-on-disk symlink) | 0.40 GiB allocated; `journalctl --disk-usage` class 406M | `Storage=persistent`, `SystemMaxUse=1G`, `SystemKeepFree=256M`, `MaxLevelStore=info`, in one drop-in; no time bound | `ESSENTIAL`, already size-bounded |
| `/var/log` tmpfs (log2ram) | 11 MiB used of 512 MiB (2%) | `SIZE=512M`, `ZL2R=false`, synced to disk every 6 h (timer drop-in replaces the upstream daily); auto-sync watcher acts only at 85% fill | `ESSENTIAL`, bounded; unsynced window up to 6 h is lost on power failure |
| `/var/log` regular files (outside journald) | 10 MiB apparent total; largest classes: maintenance-cron log about 4 MiB, auth/access classes about 1 MiB each | logrotate present (17 rules; base rule daily, rotate 7, 10M, compress) | `ESSENTIAL`, small |
| tmpfs `/run` | 9 MiB used of 6.2 GiB size | kernel default sizing | `ESSENTIAL` (ceiling, not reservation) |
| tmpfs `/dev/shm` | 49 MiB used of 31.1 GiB size | kernel default sizing | `ESSENTIAL` (ceiling, not reservation) |
| tmpfs `/tmp` | 0.16 GiB used of 31.1 GiB size; 231 files, all at most 10 MiB | kernel default sizing | `ESSENTIAL` (ceiling, not reservation; pages exist only when written) |
| tmpfs `/run/lock`, credential tmpfs mounts | about 0 used | systemd defaults | `ESSENTIAL`, negligible |
| `/var/tmp` | 1.28 GiB allocated, 4.02 GiB apparent: one sparse 4 GiB-apparent libguestfs appliance extract (1.28 GiB allocated) plus small residue | no retention rule | `UNKNOWN`: reclaimable only once no appliance job is running; the tool re-extracts on next use |
| apt cache `/var/cache/apt/archives` | 3.12 GiB allocated, 1750 `.deb` files; whole apt cache 3.20 GiB | no `Cache-Limit`, no `Keep-Downloaded-Packages` setting, no unattended-upgrades binary or auto-upgrades config found | `RECLAIMABLE-VIA-SUPPORTED-RETENTION`, unbounded by policy today |
| apt lists `/var/lib/apt/lists` | 0.06 GiB | refreshed/superseded by apt itself | `ESSENTIAL` (working metadata) |

Reading note: tmpfs size is a ceiling paid only when written, except the
log2ram `/var/log` mount whose 512 MiB is the one deliberate reservation;
even there only 11 MiB is resident today. Host `/tmp` at 31 GiB size is
not a 31 GiB cost.

## 2. Docker host guest (`<docker-host>` container)

Guest filesystem 33% used (prior Gate 3 and this pass agree). Docker
figures are `docker system df` (decimal GB converted to GiB here);
inspect sums double-count shared layers and were used for counts and
buckets only, never as sizes.

| Consumer | Measured | Config in place | Class |
|---|---|---|---|
| Images | 61 image records, 40 active, 21.87 GiB; reclaimable (unreferenced by any container, created ones included) 4.50 GiB. Dangling images: 22 by count; `df` does not price the dangling subset separately | no prune policy (correctly; prune is a gated manual act) | `RECLAIMABLE-VIA-SUPPORTED-RETENTION` for the unreferenced set, per-image confirmation required; anything pruned must be re-pulled or rebuilt |
| Containers | 41 total: 16 running, 22 created (never started), 3 exited; 0.17 GiB total, 0 reclaimable; exited writable layers sum to 0 | dormant/created set matches the dormant Compose projects in [docker-inventory.md](docker-inventory.md) | `UNKNOWN` (dormant-stack records, trivial size; not a storage lever) |
| Local volumes | 75 volumes, 22 active, 21.77 GB on disk class (20.27 GiB); inactive set priced by `df` at 15.25 GiB reclaimable. Size buckets over all 75: 54 at most 10 MiB, 10 at 10-100 MiB, 7 at 100 MiB-1 GiB, 3 at 1-10 GiB, 1 above 10 GiB | none possible natively; volume growth is application-paced | `UNKNOWN`: top nominal reclaimable class, but inactive is not disposable. Dormant and retired stacks keep data volumes (see [docker-inventory.md](docker-inventory.md)); each volume needs app-level confirmation and a backup check before any removal, in a separate ticket. Counted benefit here: 0 |
| Build cache | 0 B per `df` (2 records, 0 active); buildkit directory 36 MiB allocated | empty at measurement | `ESSENTIAL` (nothing to reclaim; a future prune would simply force rebuilds) |
| overlay2 / Docker tree | overlay2 33.57 GiB allocated, volumes 20.49 GiB, image store 0.11 GiB, containers dir 0.02 GiB, Docker tree 54.22 GiB total | overlay2 on the guest filesystem | `ESSENTIAL`: overlay2 is the image layers already counted above, never a separate reclaim line |
| Container logs, daemon default | daemon logging driver `journald`, no `log-opts` in `daemon.json` (keys present: dns, insecure-registries, ipv6, log-driver, registry-mirrors) | driver default journald for 40 of 41 containers; the bound, if any, is the guest journald below | see guest journald row: `UNBOUNDED` by config |
| Container logs, json-file override | 1 monitoring-class container overrides to `json-file` with `max-size=10m`, `max-file=3`; its log file is 2.2 MiB, the only `*-json.log` on the guest | bounded at 30 MiB by its own opts | `ESSENTIAL`, correctly bounded; the template for any future override |
| Guest journald | 0.07 GiB used; receives all daemon-default container logs | no `SystemMaxUse`/`RuntimeMaxUse`/`MaxRetentionSec` anywhere: distro defaults only | `UNBOUNDED` by config (a distro-default cap exists in the abstract, but no value is set or recorded; the journal is the sink for 16 services) |
| Guest `/var/log`, `/tmp`, `/var/tmp` | `/var/log` 0.08 GiB allocated; `/tmp` and `/var/tmp` both under 20 KiB; no log2ram (service inactive, no config); `/var/log` is a plain directory | logrotate rules are the stock set | `ESSENTIAL`, negligible |
| Guest apt cache | 0.08 GiB allocated | as host, no cache-limit config | `ESSENTIAL` at this size; same policy note as host |

## 3. log2ram

Present on the hypervisor host only in this pass: active and enabled,
`SIZE=512M`, plain tmpfs (`ZL2R=false`), disk copy under the sibling disk
directory, 6-hour sync timer (ProxMenux drop-in), 85%-fill watcher.
`/var/log` on the host is that tmpfs mount. No exec'd guest carries
log2ram (service inactive, no config on every guest checked this pass);
guest `/var/log` mounts are plain directories. The one reservation that
matters is the host's 512 MiB, 2% filled. Verdict: keep as is; the
keep-on-disk journal/PVE/PBS relocation is what makes the core safe, and
the two must never be separated (see [proxmenux-audit.md](proxmenux-audit.md)).

## 4. Other running guests (light touch)

Every running container except the protected class was read once;
the NAS VM was entered with quick `df`/`meminfo` reads. Stopped guests,
the protected guest, and the Windows test VM are `NOT VERIFIED` here.

| Role class | tmpfs used (largest) | `/tmp` class | journald | `/var/log` | log2ram |
|---|---|---|---|---|---|
| `<dns-primary>` container | `/dev/shm` 7 MiB; `/run` negligible | under 4 KiB | 8M class, defaults only | 8 MiB | none |
| Overlay/tunnel and application containers (4 guests) | negligible; two carry a `/tmp` tmpfs at 0 used | 0 to 72 MiB on the disposable-test guest; 0 elsewhere | 8M class each, defaults only | 8 MiB each | none |
| `<pbs-ct>` backup appliance container | `/run/proxmox-backup` tmpfs 0.34 MiB; rest negligible | 4 KiB | 8M class, defaults only | 35 MiB | none |
| Package-cache container | negligible | 0 | 8M class, defaults only | 8 MiB | none |
| Registry container | `/tmp` tmpfs **1.59 GiB used** of a 31.1 GiB-size mount (single largest file 0.94 GiB class) | same 1.59 GiB (the tmpfs is the consumer) | 0.08 GiB, defaults only | 0.09 GiB | none |
| `<docker-host>` container | `/run` 2.7 MiB; `/dev/shm` 0 | under 4 KiB | see section 2 | 0.08 GiB | none |
| `<truenas-vm>` NAS VM | `/run` 11 MiB, `/dev/shm` 0.3 MiB, `/tmp` negligible; Shmem total 15 MiB | negligible | not applicable as measured (`NOT VERIFIED` for any guest log service; ARC figures unchanged from [guest-inventory.md](guest-inventory.md)) | `NOT VERIFIED` | none observed |
| Windows test VM, protected guest, 17 stopped containers | `NOT VERIFIED` (not entered) | `NOT VERIFIED` | `NOT VERIFIED` | `NOT VERIFIED` | `NOT VERIFIED` |

The registry guest is the one guest-side flag: 1.59 GiB of tmpfs pages
inside a 4 GiB-RAM guest is real memory pressure if it grows, and the
31 GiB mount size is a ceiling inherited from host sizing, not a budget
anyone chose for this guest. Whether those pages are in-flight uploads
or stale temp files is an application-lifecycle question: `UNKNOWN`,
monitor first (proposal P6), no cap or cleanup proposed blind.

All other guests' journals sit at the 8M floor with default-only config:
unbounded on paper, empty in practice. One uniform small cap (P5) closes
the paper gap if it is ever wanted.

## 5. Control-host agent artifacts (out of scope, class only)

Measured on this control host only, labelled control-host throughout;
this is not homelab-host state and has no proposal attached. Pi workflow
history (`~/.pi/workflows`) allocates about 1.1 GiB; the whole `~/.pi`
tree is a 6.9 GiB apparent-size class and `~/.cache` a 4.6 GiB
apparent-size class (du classes only; no filenames recorded). Whatever
sits there includes the live sessions and worktrees of the running
orchestration itself, so the class is `UNKNOWN` and explicitly not a
reclaim candidate while agents run.

## Classification summary

| Consumer | Class | Evidence in one line |
|---|---|---|
| Host journald (1G cap, disk-side) | `ESSENTIAL` | 0.40 GiB used against a recorded 1G bound |
| Host log2ram `/var/log` tmpfs 512M | `ESSENTIAL` | 2% filled, 6 h sync bound |
| Host `/run`, `/dev/shm`, `/tmp` tmpfs | `ESSENTIAL` | ceilings, 0.2 GiB resident in total |
| Host `/var/tmp` libguestfs extract | `UNKNOWN` | 1.28 GiB allocated; stale only if no appliance job runs |
| Host apt archives | `RECLAIMABLE-VIA-SUPPORTED-RETENTION` | 3.12 GiB, 1750 debs, no cache-limit policy |
| Docker images (unreferenced set) | `RECLAIMABLE-VIA-SUPPORTED-RETENTION` | `df` prices it at 4.50 GiB; re-pull/rebuild on reuse |
| Docker volumes (inactive set) | `UNKNOWN` | 15.25 GiB nominal, data-bearing until per-volume confirmation |
| Docker build cache | `ESSENTIAL` | empty (0 B) |
| Docker overlay2 | `ESSENTIAL` | the image layers counted above; no double count |
| Docker created/exited containers | `UNKNOWN` | 25 records, 0.17 GiB, dormant-stack state |
| json-file container log | `ESSENTIAL` | `max-size=10m`/`max-file=3`, 2.2 MiB actual |
| Docker-host guest journald | `UNBOUNDED` | defaults only, sink for 40 containers' logs |
| Other guests' journald | `UNBOUNDED` by config, empty in fact | 8M floor each, defaults only |
| Registry guest `/tmp` tmpfs | `UNKNOWN` | 1.59 GiB resident pages; lifecycle unconfirmed |
| NAS VM tmpfs | `ESSENTIAL` | 15 MiB Shmem total |
| Control-host Pi/cache classes | `UNKNOWN` (out of scope) | live orchestration state; size classes only |

No `DUPLICATED` consumer was evidenced: the host journal lives only on
disk (symlinked out of RAM), container logs go to one sink per container,
and overlay2/volumes are disjoint trees. The one apparent duplication,
the 4 GiB-apparent `/var/tmp` file, is sparse-file illusion, not a copy.

## Proposals (all WAITING APPROVAL, text only; nothing executed)

Rollback for every row is "restore the prior config value" as stated;
config files are edited only under the owning ticket's gate.

| # | Component | Proposed bound (exact) | Rationale | Rollback |
|---|---|---|---|---|
| P1 | Docker-host guest journald (the unbounded sink) | New drop-in `10-docker-retention.conf`: `SystemMaxUse=512M`, `RuntimeMaxUse=256M`, `MaxRetentionSec=14day`; then restart guest journald | 0.07 GiB today across 16 services; 512M is 7x headroom, mirrors the host's recorded-cap practice at half its size | Remove the drop-in file; restart guest journald (distro defaults return) |
| P2 | Host journald | No size change (keep `SystemMaxUse=1G`, `SystemKeepFree=256M`); optionally add `MaxRetentionSec=30day` to the existing drop-in | already bounded; a time bound is the only missing half | Remove the added line; restart host journald |
| P3 | Docker daemon logging default | Keep `log-driver: journald`, add no `log-opts`; keep the single json-file override at `max-size=10m`, `max-file=3`, and reuse exactly those values for any future json-file override in its Compose file | the daemon-default bound belongs at the journald layer (P1); switching the daemon driver would restart every container for no gain | Restore the prior Compose `logging:` block (or its absence) and recreate that one container under its own gate |
| P4 | Host apt cache | First identify which tool retains the 1750 debs (app-level confirmation), then set `APT::Keep-Downloaded-Packages "false";` and `APT::Cache-Limit "250000000";`, or schedule a gated `apt-get clean` | 3.12 GiB with zero policy; re-download is the rebuild cost for anything ever needed again | Remove the two apt.conf lines (cache then regrows as today) |
| P5 | Other guests' journald (uniform template) | Same drop-in shape as P1 at `SystemMaxUse=256M` per guest, applied only if a guest journal ever exceeds 100 MiB | closes the defaults-only gap at the measured floor; no guest needs it today | Remove the drop-in in that guest; restart its journald |
| P6 | Registry guest `/tmp` | No cap, no cleanup: add a size alert (used above 2 GiB inside the 4 GiB guest) and confirm the registry temp-file lifecycle with the app owner first | 1.59 GiB today is either in-flight work (deleting harms it) or stale temp (the app should reap it); a blind tmpfs size cap could fail uploads mid-flight | Alert-only change: remove the alert rule; nothing else to restore |
| P7 | Host log2ram | No change (`SIZE=512M`, 6 h sync, 85% watcher stay) | 2% filled; the cap is the safety valve, not a cost | n/a (no change); if ever resized, restore `SIZE=512M` in `/etc/log2ram.conf` and restart `log2ram.service` under its gate |
| P8 | Docker images and volumes | No prune, no removal proposed in this ticket. Future gated unit, in order: (a) list unreferenced images by role and re-pull cost (`docker system df` prices the set at 4.50 GiB; dangling-only subset unpriced); (b) map every inactive volume to its stack and backup state before pricing the 15.25 GiB | images rebuild by re-pull/rebuild; volumes do not rebuild at all, they are data | n/a (no change); a future removal's rollback is restore-from-PBS of the whole guest, which is why (b) is a hard precondition |

Explicitly not proposed: any `docker system prune`, `docker volume rm`,
`journalctl --vacuum`, log truncation, tmpfs resize, or cache clear.

## Refresh (read-only; placeholders substituted locally, never committed)

```bash
ssh root@<proxmox-host> 'journalctl --disk-usage; df -h -t tmpfs; du -sh /var/cache/apt/archives /var/tmp'
ssh root@<proxmox-host> 'pct exec <docker-host-ct> -- docker system df'
ssh root@<proxmox-host> 'pct exec <docker-host-ct> -- journalctl --disk-usage'
ssh root@<proxmox-host> 'pct exec <registry-ct> -- df -h /tmp'
```

## NOT VERIFIED / NOT RUN

- No prune, delete, vacuum, truncation, or cache clear was executed
  (`NOT RUN`, by design; issue #28 acceptance requires exactly this).
- Windows test VM, protected guest (by boundary), and all 17 stopped
  guests inside state: `NOT VERIFIED` (not entered, not started).
- Whether the registry guest's 1.59 GiB `/tmp` pages are in-flight or
  stale: `NOT VERIFIED` (would need app-lifecycle confirmation, P6).
- Whether any libguestfs appliance job was running during the host
  `/var/tmp` reading: `NOT VERIFIED`; the 1.28 GiB class is recorded
  with that caveat, and P-adjacent cleanup stays gated on the check.
- Per-volume identity, ownership, or backup coverage of the 53 inactive
  Docker volumes: `NOT VERIFIED` here by design (names never collected);
  the 15.25 GiB is nominal until P8(b) maps them.
- Dangling-only image size: `NOT VERIFIED` as a separate figure; `df`
  prices only the full unreferenced set (22 dangling images by count,
  inside the 61-record total; shared layers make inspect sums invalid).
- NAS VM guest log service state: `NOT VERIFIED` beyond tmpfs/meminfo.
- Control-host Pi and cache classes: size classes only, contents and
  reclaimability `NOT VERIFIED` and out of scope.
- Every proposal P1-P8: `NOT RUN`, `WAITING APPROVAL`.

Status: measurements `PASS` as read-only single samples with the stated
caveats; classification complete for the measured consumers; changes
none.
