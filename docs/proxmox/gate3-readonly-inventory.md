# Gate 3 read-only inventory (OPS-04, OPS-06, OPS-24)

- Date: 2026-12-10 (live pass, host clock about 19:16, uptime 15 days)
- Host: `pve-aoostart0` (PVE 9.3.1, as verified in Gate A)
- Method: serial, light, read-only SSH probes (`timeout 30` per call, output
  bounded with `head`). Host-level `pct`/`qm list|status|config` for every
  guest; `pct exec` only into running non-protected containers; `qm guest
  exec` only into VMs whose agent answered. No guest was started, stopped,
  snapshotted, backed up or reconfigured; no service was restarted; no
  package was installed. Figures are labelled `live 2026-12-10` or
  `prior evidence + date`. Guest identifiers and addresses are role labels
  per [CONTRIBUTING.md](../../CONTRIBUTING.md); this file must pass
  `scripts/checks/privacy-scan.sh`.
- Read-only statement: nothing was modified on the host, in any guest, or in
  this repository except this document. No secret value was read: no
  `.env`, password file, token, private key or database content was opened;
  configuration access was limited to presence checks and the specific
  non-secret keys named in each probe.

## Protection boundaries (applied before any guest exec)

Repository docs record two protected containers
([README.md](README.md) boundaries) and state that Forge backups are out of
scope ([backup-inventory.md](backup-inventory.md), issue #46). At live
collection:

- 1 protected guest was present: the container named for the Herdr
  orchestrator itself. It received **host-level list/status/config only**;
  no `pct exec` was run into it. This session itself runs inside that guest
  (nested virtualization, see OPS-04), which is a second reason it was not
  entered. The second documented protected container was absent from the
  live list (same observation as [guest-inventory.md](guest-inventory.md),
  2026-12-10).
- The Docker host container that runs the Forgejo stack was treated as in
  prior passes ([docker-inventory.md](docker-inventory.md),
  [guest-inventory.md](guest-inventory.md)): read-only Docker presence,
  stats, volume/compose names and DNS/Traefik configuration greps only.
  No Forge backup, dump or database content was touched or read.
- Protected guest count for this pass: **1 present, exec skipped**;
  1 documented, absent from the live list.

## OPS-04: host and guest resource accounting

### Host (live 2026-12-10)

| Signal | Value | Source |
|---|---|---|
| Load average | 23.67 / 25.20 / 24.62 (15 days up) | `uptime` |
| Memory | 62 GiB total, 54 GiB used, 1.2 GiB free, 8.2 GiB available | `free -h` |
| Swap | 15 GiB total, 15 GiB used, 46 MiB free (`/dev/dm-0`) | `free -h`, `swapon --show` |
| PSI memory | avg10/60/300 all 0.00; cumulative some 9.47e9 us, full 8.51e9 us | `/proc/pressure/memory` |
| PSI CPU | some avg10 20.58, avg60 21.00, avg300 25.72; full 0 (live window; a since-boot average is far lower - different windows, not a contradiction) | `/proc/pressure/cpu` |
| PSI I/O | some avg300 0.33; cumulative full 6.57e9 us | `/proc/pressure/io` |
| vmstat sample (3 s) | swap-in/out 0 during the sample after the first row, CPU idle 74-83%, steal 2-3% | `vmstat 1 3` |
| Thin pool | data 75.16%, metadata 2.66% | `lvs` + `pvesm status` |

Prior evidence for the thin pool, labelled by date (not re-derived here):
75.02% in [host-optimization-audit.md](host-optimization-audit.md) (batch
timestamp not stated there), 81.95% on 2026-12-08 in
[ata3-monitoring-evidence.md](ata3-monitoring-evidence.md) (not reproduced
since), 75.05% and 75.06% on 2026-12-10 in
[thin-pool-reconciliation.md](thin-pool-reconciliation.md). The live
75.16% is consistent with the 75.02-75.06% cluster. Host root filesystem
(`/var/lib/vz` is on the same filesystem): 94 GiB, 18 GiB used, 20%
(`df -h`, live). Storage by `pvesm status` (live): `local` 18.96%,
`local-lvm`/`truenas-cache` (lvmthin) 75.16%, `pbs-nfs` 15.64% of its
2 TiB quota, `TrueNAS-NFS` 1.15% active. No ZFS pool on the host
(`zpool list`: no pools available, live) — unchanged from the audit.

### Guests: counts and configured resources (live 2026-12-10)

Live totals: **28 containers + 2 VMs = 30 guests**; 11 containers and both
VMs running, 17 containers stopped. Configured memory/cores below are from
host-level `pct config` / `qm config` (allowed keys only); running state
from `pct status` / `qm status`. Nested virtualization: the protected
Herdr guest is present in the list and is the guest this session runs in;
it is counted once, in the protected row, and never double-counted.

Running guests:

| Role | Cores | Configured RAM | Configured swap | Onboot |
|---|---|---|---|---|
| `<dns-primary>` container | 2 | 1024 MiB | 512 MiB | yes |
| Overlay/tunnel container A | 2 | 2048 MiB | 512 MiB | yes |
| Application container A | 2 | 2048 MiB | 512 MiB | yes |
| `<pbs-ct>` backup appliance container | 2 | 2048 MiB | 512 MiB | yes |
| Overlay/tunnel container B | 1 | 512 MiB | 512 MiB | yes |
| `<docker-host>` container | 12 | 16256 MiB | 16256 MiB | yes |
| Application container B | 1 | 512 MiB | 512 MiB | yes |
| Package-cache container | 1 | 512 MiB | 512 MiB | yes |
| Registry container | 4 | 4096 MiB | 24096 MiB | yes |
| Protected Herdr guest (host-level only) | 16 | 38512 MiB | 16256 MiB | yes |
| Disposable test container | 2 | 2048 MiB | 512 MiB | yes |
| `<truenas-vm>` NAS VM | 8 | 24000 MiB | n/a (`balloon: 0`) | yes |
| Windows test VM | 8 (1 socket) | 8192 MiB | n/a (no explicit balloon line) | yes |

Stopped containers (17, host-level config read for all): configured RAM
512-10240 MiB each, cores 1-8, swap 512-2048 MiB; most have onboot enabled,
four do not. Inside state of stopped guests is `NOT VERIFIED` (not
started). Two stopped guests matter for OPS-24 below: a Technitium-named
container (1 core, 512 MiB, onboot yes, DHCP-addressed) and a proxy-named
container (onboot no). The `<dns-secondary>` candidate noted as stopped in
[guest-inventory.md](guest-inventory.md) (2026-12-10) is consistent with
the Technitium-named stopped container; exact identity of the configured
secondary address is `NOT VERIFIED` (see OPS-24).

### Per-guest cgroup memory (live 2026-12-10)

Accounting method: leaf cgroups only — `/sys/fs/cgroup/lxc/<id>/` for
containers and `/sys/fs/cgroup/qemu.slice/<id>.scope/` for VMs.
`memory.current` is read per leaf; parent cgroups (`lxc`, `qemu.slice`)
are **not** summed, so no guest is double-counted. Values are
`memory.current` (GiB, rounded) and `memory.swap.current` where notable.
The protected guest's leaf is reported because it is a host-level cgroup
read, not a guest entry; it explains most of the host "used" memory
without entering the guest.

| Role | memory.current | memory.swap.current |
|---|---|---|
| `<dns-primary>` | 0.16 GiB | 0.02 GiB |
| Overlay/tunnel A | 0.09 GiB | 0.03 GiB |
| Application A | 0.11 GiB | 0.07 GiB |
| `<pbs-ct>` | 0.18 GiB | 0.01 GiB |
| Overlay/tunnel B | 0.08 GiB | 0.01 GiB |
| `<docker-host>` | 1.42 GiB | 0.41 GiB |
| Application B | 0.08 GiB | 0.02 GiB |
| Package-cache | 0.05 GiB | 0.01 GiB |
| Registry | 0.85 GiB | 1.62 GiB |
| Protected Herdr guest | 32.49 GiB (of 37.6 GiB max) | 9.54 GiB |
| Disposable test | 0.06 GiB | 0.09 GiB |
| `<truenas-vm>` (qemu scope) | 13.93 GiB | n/a |
| Windows test VM (qemu scope) | 6.88 GiB | n/a |

Sum of leaf `memory.current` is below host used memory, as expected: the
host figure also includes host kernel/page-cache accounting outside guest
leaves. The protected guest leaf (32.49 GiB) plus the NAS VM scope
(13.93 GiB) dominate all other guests combined by an order of magnitude.

### Guest filesystem and in-guest memory/swap (live 2026-12-10)

`df -hP /` and `/proc/meminfo` (MemAvailable/SwapFree shares) inside each
running non-protected guest. Stopped guests and the protected guest:
`NOT VERIFIED` by boundary/state. Windows test VM: qemu-guest-agent
answers `ping`, but guest-exec is disabled ("command is not allowed"),
so its filesystem is `NOT VERIFIED (no agent exec)`. Its balloon device
is present per `qm monitor` `info balloon` (actual = maximum = configured
RAM) despite no explicit `balloon:` config line; the NAS VM has
`balloon: 0` (disabled) in `qm config`.

| Role | Filesystem `/` | MemAvailable | Swap free |
|---|---|---|---|
| `<dns-primary>` | 53% (2.0 of 3.9 GiB) | 91% | 97% of 512 MiB |
| Overlay/tunnel A | 48% (868 MiB of 2.0 GiB) | 98% | 95% |
| Application A | 29% (1.6 of 5.9 GiB) | 97% | 86% |
| `<pbs-ct>` | 12% (1.1 of 9.8 GiB) | 98% | 97% |
| Overlay/tunnel B | 47% (845 MiB of 2.0 GiB) | 94% | 98% |
| `<docker-host>` | 33% (54 of 172 GiB) | 95% | 98% of 15.88 GiB |
| Application B | 39% (703 MiB of 2.0 GiB) | 94% | 96% |
| Package-cache | 34% (3.1 of 9.8 GiB) | 96% | 97% |
| Registry | 4% (1.2 of 34 GiB) | 82% | 90% of 16.38 GiB in-guest visible RAM (guest-visible differs from the 24096 MiB configured swap in the guest table - live in-guest `free` basis) |
| Disposable test | 71% (11 of 16 GiB) | 99% | 82% |
| `<truenas-vm>` | 2% (boot filesystem only) | 2.8 GiB available of 22 GiB | none configured |
| Windows test VM | `NOT VERIFIED` (guest-exec disabled) | `NOT VERIFIED` | `NOT VERIFIED` |

Docker inside guests (live): only `<docker-host>` has running Docker
containers (16 running; table in OPS-06). The NAS VM has the docker
binary with 0 running containers and 0 volumes. No other exec'd guest
has a docker binary. Docker `system df` on `<docker-host>` (live):
images 61 (23.48 GB), containers 41 total / 16 active, local volumes 75
(21.77 GB, 16.37 GB reclaimable), build cache effectively empty. Prior
evidence (2026-12-10, [docker-inventory.md](docker-inventory.md)): 59
images, 75 volumes — volume count unchanged, image count +2.

### TrueNAS VM (live 2026-12-10, via guest agent)

| Item | Value |
|---|---|
| ARC current (`size`) | 19,337,701,552 B (18.01 GiB) |
| ARC maximum (`c`) | 20,246,196,264 B (18.86 GiB) |
| L2ARC (`l2_size`) | 73,470,981,120 B (68.43 GiB), present |
| Pool state | `all pools are healthy` (`zpool status -x`) |
| Data pool | 50.9 TiB size, 3.89 TiB allocated, 7% capacity |
| Boot pool | 31 GiB, 23.0 GiB allocated, 74% capacity |

Prior evidence ([guest-inventory.md](guest-inventory.md), 2026-12-10):
ARC 18.48 GiB of 18.78 GiB max, L2ARC present. The ARC again sits at
about 95% of its maximum: resident cache, not memory pressure, which
explains the low MemAvailable share inside the NAS VM. Data-pool
capacity, `NOT VERIFIED` in the prior pass, is now measured at 7% (live).

## OPS-06: application-native backup inventory (presence/metadata only)

Live presence checks in every running non-protected guest, plus the
host-level facts already in `pvesm status` above. Command lines were
never recorded: cron access was limited to schedule fields (first five
fields) of matching lines; anything credential-looking would have been
recorded only as "cron entry present (redacted)" — no such line was
found. No database content, dump or restic configuration was read.

| Check | Live result (2026-12-10) |
|---|---|
| `restic` binary | NAS VM only. Absent in `<docker-host>` and all other exec'd containers |
| `rclone` binary | NAS VM only; **0 remotes** there (`listremotes` names: none). Absent on `<docker-host>` |
| `pg_dump` / `mysqldump` / `mariadb-dump` / `pgbackrest` / `barman` / `borg` / `kopia` / `backrest` binaries | Absent in every exec'd guest, including `<docker-host>` |
| PostgreSQL/barman/pgbackrest config dirs | Absent (`/etc/postgresql`, `/etc/pgbackrest`, `/etc/barman.d` not present) in every exec'd guest |
| Backup cron lines (user crontab, schedules only) | `<docker-host>`: 2 lines, daily 03:00 and 06:00. All other exec'd containers: 0. NAS VM root crontab: 0 non-comment lines (differs from the 1 daily 03:45 line recorded 2026-12-10 in [guest-inventory.md](guest-inventory.md); TrueNAS-managed schedules not in root crontab are `NOT VERIFIED`) |
| Backup-named systemd timers | Only the generic distribution timer on each Linux guest, plus a proxmox-backup daily-update timer on `<pbs-ct>`. No restic/dump timers |
| SQLite files (`find` maxdepth 4, `/srv` `/opt`, names+sizes only) | `<docker-host>` only: `dockhand.db` 190,046,208 B under `/opt/dockhand/data/db/`, `dockge.db` 40,960 B under `/opt/dockge/data/`. None found in any other exec'd guest |
| Restic config dir | No `~/.config/restic` listing in any exec'd guest, including the NAS VM |
| Repositories on documented paths | None found present in any exec'd guest |
| Docker volumes (`<docker-host>`) | 75 total (22 active). Named volumes include the Forgejo stack volumes, two application Postgres data volumes, a Mongo volume set, a MySQL data volume, monitoring data volumes and cache volumes; the remainder are anonymous hash-named volumes (counted, not listed) |
| Compose files (`<docker-host>`) | 23 compose files under `/opt/stacks/*/`, including `forgejo`, `traefik-master` family, `adguardhome-sync`, `doh-server`, `monitor`, `slink`, `rsshub` |
| Recovery dependencies (presence only) | Databases run as containers on `<docker-host>` (Forgejo PostgreSQL, plus application Postgres/MySQL/Mongo volumes named above), not as guest services; no DB service units active in any exec'd guest. Whole-guest recovery still depends on: PVE node → PBS container → NFS → NAS VM → NAS pool (recovery graph in [backup-inventory.md](backup-inventory.md)) |
| Host-side backup-ish names | `/root` contains backup-named scripts and a dated backup directory (names only; contents **not** read, efficacy `NOT VERIFIED`); `/opt` holds no backup tooling. Backup storage IDs are in `pvesm status` above |

Docker stats on `<docker-host>` (live, sum of per-container usage,
point-in-time): 16 containers, about 0.75 GiB total, largest
`uptime-kuma` (137.5 MiB) and `slink` (103.5 MiB); `forgejo` 86.5 MiB,
`forgejo-db` 37.7 MiB. No application-level dump job exists for any of
these databases in the checks above; in-container dump jobs remain
`NOT VERIFIED`, unchanged from [guest-inventory.md](guest-inventory.md).

## OPS-24: DNS (issue #81, read first)

Issue #81 acceptance items are addressed one by one. No DNS
configuration was changed, no resolver was restarted, and no guest was
started by this pass.

### Resolver ownership and reachability (live 2026-12-10)

| Item | Result |
|---|---|
| Primary resolver (`<dns-primary>` container) | `pihole-FTL` listens on UDP and TCP port 53, IPv4 and IPv6 (guest `ss`). `dig` UDP **PASS**, `dig` TCP **PASS** (answers returned), from inside the guest and from the host |
| Secondary resolver (configured in Docker daemon) | `dig` UDP **timeout**, `dig` TCP **unreachable** from the host. Host neighbour cache for the secondary address: FAILED (no live host answers at that address) |
| Host port 53 | No UDP/TCP 53 listener on the PVE host itself. A host `dnsmasq` process exists but serves the PVE-internal isolated VM bridge DHCP range; it is not a LAN resolver and binds no LAN port 53 |
| `<docker-host>` resolver config | 1 nameserver in `resolv.conf`; Docker `daemon.json` still lists 2 DNS entries (`dns` key grep only, addresses not recorded) — the dead secondary is still configured |
| `<docker-host>` port 53/8053 | No listener on 53 or on the documented DoH port 8053 (`ss` UDP+TCP empty) |
| Pi-hole instances | 1 running container (`pihole1` role, the primary above). No Pi-hole container on `<docker-host>`. A Technitium-named container exists but is **stopped** and DHCP-addressed |
| AdGuard instances | No running AdGuard process/container found in any checked guest. On `<docker-host>`: `adguardhome-sync` and `adguard_exporter` containers exist in state `Created` (never run). No AdGuard config file was reachable to grep for bind/port lines in this pass: `NOT VERIFIED` (prior evidence 2026-12-10: AdGuard UIs TCP/443 closed from `<docker-host>`, [dns-architecture.md](dns-architecture.md)) |
| DoH route | Traefik router for the DoH cluster is present and enabled, but there is no listener on its port and no running DoH container (a `doh-server` compose project exists, stopped). Dead route confirmed, unchanged |
| Traefik | Running on `<docker-host>` (up 2 days). 100 HTTP routers total; DNS-related routers present and enabled: `adguard1`, `adguard2`, `doh-cluster`, `pihole1`, `pihole1-ts`, `pihole2` (Host-rule names only; domains redacted) |
| Pi-hole config | Current (v6) layout: `pihole.toml` present, `setupVars.conf` absent, so the classic non-secret setupVars keys are `NOT VERIFIED` in this pass. Upstream count: 1 (counted from the `upstreams` array in `pihole.toml`; values not recorded). No DoH keys found in the searched configuration |
| Sync state | No sync process running anywhere checked. Pi-hole maintains itself via `/etc/cron.d/pihole` (schedule fields only: weekly gravity run Sunday 03:24, daily 00:00 entry, weekly logrotate, updatechecker; no sync/adguard/gravity-sync entries). `adguardhome-sync` container has never run (state `Created`) |
| Docker DNS elsewhere | Only `<docker-host>` runs Docker with the daemon DNS list above. NAS VM Docker has 0 running containers; its daemon DNS config was not separately verified: `NOT VERIFIED` |
| DHCP ownership | Host `/etc/network/interfaces`: default gateway line present, no `dns-nameserver` lines. No `dnsmasq`/`kea-dhcp`/`dhcpd` daemon processes inside any checked guest (Pi-hole's own process is `pihole-FTL`). LAN DHCP owner: `NOT VERIFIED` (no evidence in host or guest configs checked; the router remains the candidate by elimination only) |

### Root cause for the unreachable secondary (evidence only)

The secondary address currently has no answering host: UDP times out,
TCP reports host unreachable, and the host neighbour entry is FAILED.
No running guest is bound to that address in the live list. The only
stopped DNS-named candidate (Technitium-named container) is stopped
and DHCP-addressed, so even starting it would not guarantee it takes
the configured secondary address. Why that guest is stopped and what
previously served the secondary address: `NOT VERIFIED`. The
configuration drift itself is unchanged: the Docker daemon still lists
the dead secondary next to the working primary.

### Smallest reversible repair proposal (proposal only, gated, NOT executed)

1. Gate approval to start exactly one stopped guest (the
   Technitium-named secondary candidate) and, if needed, pin its
   address to the already-configured secondary address in a separate
   reviewed change.
2. Verify from host and `<docker-host>`: port 53 UDP+TCP answers plus
   one `dig` each against the secondary; change nothing on the primary,
   DHCP, clients or the Docker daemon list.
3. Rollback is stopping that one guest again; the prior state (one
   working resolver, dead secondary listed) is restored exactly because
   no client or daemon configuration was edited.

The isolated Technitium pilot plan already exists in
[dns-architecture.md](dns-architecture.md) (issue #47) and was not
deployed here; the stopped Technitium-named container is its natural
candidate, subject to its own gate.

## Issue #46 assessment

Issue #46 acceptance: every backup job listed with owner, target,
schedule and retention; "untested restore" explicit; no secret values
recorded. This pass does **not** close #46. What the combined evidence
now covers: host PBS jobs, targets, schedules and retention with owner
`root@pam` ([backup-inventory.md](backup-inventory.md), 2026-12-10,
unchanged by this pass); application-native presence inside every
running non-protected guest (this pass, live); explicit `NOT RUN`
restore/verification status (prior doc, unchanged). What remains
missing for full acceptance:

- Application-native dumps **inside containers** on `<docker-host>` and
  inside the 17 stopped containers: `NOT VERIFIED` (guest-cron and
  binary checks show no dump jobs, which is absence of evidence, not
  evidence of absence; entering containers beyond presence checks or
  starting stopped guests is out of scope here).
- Windows test VM inside state: `NOT VERIFIED` (guest-exec disabled).
- Protected guest (1 present + 1 documented absent): `NOT VERIFIED`
  by boundary, deliberately.
- Owner/target of the two `<docker-host>` backup cron lines: schedules
  verified (03:00, 06:00 daily), command lines redacted by design, and
  their tools are absent from the guest, so target and efficacy are
  `NOT VERIFIED`.
- Host backup-named scripts in `/root`: names only; contents and
  efficacy `NOT VERIFIED`.
- Restore testing and PBS verification: still `NOT RUN`. No retention,
  schedule-overlap or offsite-copy conclusion changes because of this
  pass; the single-failure-domain finding (backups on the same host and
  NAS pool cycle) is unchanged from [backup-inventory.md](backup-inventory.md).

## NOT VERIFIED list

- Protected guest inside state (by boundary); second documented
  protected container absent from the live list.
- Inside state of all 17 stopped containers (filesystem, memory,
  backup mechanisms, DNS candidates).
- Windows test VM filesystem/memory inside (agent exists, guest-exec
  disabled); balloon presence is verified from the monitor instead.
- LAN DHCP owner; AdGuard bind/port configuration and UI state in this
  pass (prior evidence stands, 2026-12-10); NAS VM Docker daemon DNS
  keys; Pi-hole v6 non-secret setupVars-equivalent keys beyond the
  upstream count.
- Why the secondary DNS guest is stopped / what served the secondary
  address previously; identity match between the stopped
  Technitium-named container and the configured secondary address.
- In-container application dump jobs; host `/root` backup-script
  contents/efficacy; TrueNAS-managed schedules beyond root crontab.
- CPU temperature in this pass (Gate A measured 64 C WARN in the first
  cycle (PR #85) and 65 C WARN in the second cycle (PR #109); no sensor
  probe was run to keep this pass light). Swap churn over time beyond
  the 3 s vmstat sample.

## Risks (from Gate A context, re-measured live where noted)

- Load average about 25 on a 16-thread host (live), PSI CPU `some`
  avg60 21%: the host is CPU-saturated by running work, not idle.
- Host swap is effectively full (46 MiB free, live), but the sampled
  window shows no active swap-in/out and zero PSI memory stall in the
  last 300 s; cumulative PSI memory stalls since boot remain large
  (full 8.51e9 us). Pressure is absorbed, not resolved.
- The protected Herdr guest holds 32.49 GiB cgroup memory and 9.54 GiB
  swap current (live, host-level read): it is the single largest
  consumer behind the host figures above and must not be double-counted
  as separate demand.
- Gate A CPU temperature WARN (64 C first cycle, 65 C second cycle) was not re-measured here and
  remains Gate A evidence until a sensor probe says otherwise.
- Thin pool at 75.16% data (live) leaves about 204 GiB of physical
  allocation headroom; summed guest virtual sizes exceed the pool
  (prior evidence, [thin-pool-reconciliation.md](thin-pool-reconciliation.md)),
  so guest writes, not virtual sizes, are the binding constraint.

## Refresh

```bash
ssh root@<proxmox-host> 'free -h; pct list; qm list'
ssh root@<proxmox-host> 'cat /sys/fs/cgroup/lxc/<id>/memory.current'
ssh root@<proxmox-host> 'pct exec <docker-host-ct> -- docker stats --no-stream'
ssh root@<proxmox-host> 'qm guest exec <truenas-vm> -- zpool status -x'
```

Placeholders above are redacted per [CONTRIBUTING.md](../../CONTRIBUTING.md);
substitute values locally, never in Git.
