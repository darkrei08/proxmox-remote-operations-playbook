# Guest inventory by role (OPS-04, OPS-06, OPS-24)

Status: read-only pass, 2026-12-10 (host clock). Evidence labels:
`PASS` measured in this pass, `NOT VERIFIED` not measured. No guest was
started, stopped, snapshotted, backed up, or reconfigured; no package was
installed and no service was restarted. Secret values were never read:
configuration files were only counted or searched for key presence.

Method in brief: from the hypervisor (SSH, batch mode), running guests were
entered with read-only exec (`pct exec` for containers, `qm guest exec` with
quick commands for the NAS VM) under a per-guest timeout. Stopped guests were
not started. The Windows test VM refused guest exec (the guest agent has
guest-exec disabled), so its inside state is `NOT VERIFIED`. Port 53 was also
probed from the hypervisor with `dig` (UDP and TCP) against guest addresses;
addresses themselves are never recorded here.

## Boundaries and exclusions

- Protected guests were excluded entirely: no exec, no probe, and no snapshot
  count was taken from them. Repository docs record two protected containers
  (see [README.md](README.md)); at collection time only one guest matching
  that boundary was present in the live guest list, and it was the one
  excluded. Count excluded in this pass: 1.
- Live guest total at collection: 28 containers and 2 VMs. Running containers:
  11 including the excluded protected guest, so 10 containers were exec'd.
  Stopped containers: 17. VMs: the NAS VM was exec'd; the Windows test VM
  refused guest exec (see below).
- Everything is reported by role label from
  [service-dependency-graph.md](service-dependency-graph.md),
  [backup-inventory.md](backup-inventory.md), and
  [host-optimization-audit.md](host-optimization-audit.md). No guest ID,
  hostname, address, MAC, serial, or credential appears in this document.

## OPS-04: filesystem, memory, swap, Docker (aggregate by role)

Filesystem is `df -P /` inside the guest; percentages are df Use% (reserved blocks excluded, rounded up), so a naive Used/Size division differs by a few points. Memory is `/proc/meminfo`
(MemAvailable as a share of MemTotal). Swap is SwapFree against SwapTotal.
Ranges are used where several guests share one generic role.

| Role | State | Filesystem `/` | Memory used | Swap used | Docker |
|---|---|---|---|---|---|
| `<dns-primary>` container | running | 53% (1.92 of 3.86 GiB) | 8.7% | 3.4% of 0.50 GiB | no binary |
| `<truenas-vm>` (NAS VM) | running | 2% (0.11 of 7.16 GiB, boot filesystem only) | 89.7% (MemAvailable 10.3%; ARC resident, see below) | none configured (0) | binary present, 0 running |
| `<docker-host>` container | running | 33% (53.78 of 171.70 GiB) | 5.5% | 2.4% of 15.88 GiB | yes, 16 running |
| `<pbs-ct>` backup appliance container | running | 12% (1.08 of 9.75 GiB) | 2.2% | 2.7% of 0.50 GiB | no binary |
| Overlay/tunnel containers (2 guests) | running | 47-48% (0.82-0.85 GiB used) | 2.1-5.7% | 1.4-5.1% of 0.50 GiB | no binary |
| Application containers (2 guests) | running | 29-39% (0.69-1.57 GiB used) | 2.7-5.9% | 3.6-13.1% of 0.50 GiB | no binary |
| Package-cache container | running | 34% (3.06 of 9.75 GiB) | 4.0% | 2.6% of 0.50 GiB | no binary |
| Registry container | running | 4% (1.14 of 33.17 GiB) | 17.2% | 10.1% of 16.00 GiB | no binary |
| Disposable test container | running | 71% (10.39 of 15.58 GiB) | 0.9% | 18.0% of 0.50 GiB | no binary |
| Application/service containers (16 guests) | stopped | `NOT VERIFIED` (guest stopped) | `NOT VERIFIED` | `NOT VERIFIED` | `NOT VERIFIED` |
| Windows test VM | running | `NOT VERIFIED` (guest exec disabled) | `NOT VERIFIED` | `NOT VERIFIED` | `NOT VERIFIED` |
| Protected guest (1) | excluded | excluded by boundary | excluded | excluded | excluded |

Swap pressure inside guests is low everywhere it was measured; the exhausted
swap reported in [host-optimization-audit.md](host-optimization-audit.md) is a
hypervisor-side figure, not a guest figure.

### NAS VM: ARC and pool state

Measured inside the NAS VM (state only, no device names):

| Item | Value | Status |
|---|---|---|
| ARC current size (`size`) | 18.48 GiB | `PASS` |
| ARC maximum (`c`) | 18.78 GiB | `PASS` |
| L2ARC | present; `l2_size` 67.68 GiB (`l2_asize` 62.95 GiB) | `PASS` |
| Pool state | `ONLINE` | `PASS` |
| Data-pool capacity usage | not measured in this pass | `NOT VERIFIED` |

The ARC sits at about 98% of its maximum, which explains the low
MemAvailable share inside the NAS VM: the cache is doing its job, so the
memory figure must not be read as pressure. Root-filesystem usage (2%) is the
boot filesystem only and says nothing about data-pool capacity.

## OPS-06: backup mechanisms inside guests (presence only)

Presence checks only. Job and unit names were redacted by construction: the
commands emitted counts and schedule fields, never command lines.

| Check | Result |
|---|---|
| `restic` binary | Present on the NAS VM only (1 of 11 exec'd guests). Hypervisor-side state is unchanged from [backup-inventory.md](backup-inventory.md): binary present on the PVE node, no repository configured there. |
| `rclone` binary | Present on the NAS VM only. Remote count there: 0. On the `<docker-host>` container the binary is absent, consistent with the broken rclone cron found in [service-dependency-graph.md](service-dependency-graph.md). |
| Backup cron lines (user crontab + cron.d) | `<docker-host>`: 2 lines, schedules daily 03:00 and 06:00. NAS VM: 1 line, daily 03:45. All other exec'd guests: 0. |
| Backup-named systemd timers | 1 per exec'd Linux guest (next run 2026-12-11 00:00 on the sampled guests), 2 on the backup appliance container. Unit identities were not collected. |
| Database systemd units (`postgresql`, `mariadb`, `mysql`) | Not active in any exec'd guest. The `<docker-host>` databases run as containers (see [docker-inventory.md](docker-inventory.md)), not as guest units. |
| `pg_dump` / `mysqldump` / `mariadb-dump` cron lines | 0 in every exec'd guest. In-container dump jobs: `NOT VERIFIED`. |
| Backup-named files (depth at most 4 under `/opt`, `/root`, `/srv`, `/usr/local`) | `<docker-host>`: 1. Disposable test container: 1. NAS VM and all other exec'd guests: 0. Content and efficacy of these files: `NOT VERIFIED`. |
| Hypervisor guest snapshots (`listsnapshot` counts) | 0 on every probed guest except the disposable test container: 1. Protected guest: not counted (excluded). |

Interpretation: inside the exec'd guests no assessed application-level backup
schedule is runnable. The only backup cron schedules found are the two daily cron lines on the
`<docker-host>` container (the same class of rclone job already documented as
broken: binary absent) and one daily line on the NAS VM, whose `rclone` has
zero remotes configured. Whole-guest PBS backup from the hypervisor remains
the only evidenced copy, as established in
[backup-inventory.md](backup-inventory.md), and it was not re-tested here.

## OPS-24: DNS state (issue #81)

### Inside the DNS-role guests

| Item | `<dns-primary>` container (running) | `<dns-secondary>` candidate container (stopped) |
|---|---|---|
| Port 53 owner (process names only) | `pihole-FTL` on UDP and TCP, IPv4 and IPv6 | `NOT VERIFIED` (guest stopped) |
| Local `dig` UDP | `PASS` (1 answer) | `NOT VERIFIED` |
| Local `dig` TCP | `PASS` (1 answer) | `NOT VERIFIED` |
| Configured upstream resolvers | 1 (counted from the resolver configuration; addresses not recorded) | `NOT VERIFIED` (stopped) |
| Sync process/container state | No sync process running; no AdGuard process | `NOT VERIFIED` (stopped) |
| DoH endpoint configured in guest | No (0 DoH keys in the searched configuration) | `NOT VERIFIED` (stopped) |

### From the hypervisor and the Docker host

- Port 53 probe: 20 guest addresses were probed with `dig` (UDP and TCP,
  2 s timeout). Only `<dns-primary>` answered (`NOERROR`, 1 answer, both
  transports). The other 19 probed guests gave no response (`PASS` for the
  primary only, recorded here as probe pass/fail counts, no addresses).
  The stopped `<dns-secondary>` candidate is DHCP-addressed and stopped, so
  no stable address existed to probe: its DNS function is `NOT VERIFIED`
  (stopped-guest observation only; no probe was possible). VM port 53 state:
  `NOT VERIFIED` (no agent network data obtained).
- `<docker-host>` resolver configuration: 1 nameserver in `resolv.conf`;
  2 entries in the Docker daemon DNS list (the dead secondary is still
  configured, matching [service-dependency-graph.md](service-dependency-graph.md)).
- DoH on `<docker-host>`: 0 listeners on the documented DoH port; 0
  DoH-named containers; 1 sync-named container exists and 0 are running.

Conclusion for #81: the secondary resolver is still not serving. The primary
is the only answering resolver among the probed guest addresses, it has exactly 1 upstream, and no
sync is running anywhere it was checked. The configuration drift (dead
secondary still listed in the Docker daemon) is unchanged.

### Smallest reversible secondary repair (design only, gated, NOT executed)

Goal: make the already-configured secondary answer, changing nothing else.

1. Gate: explicit approval for a start action on the stopped secondary
   guest. Starting a guest is a mutation and is outside this ticket.
2. Pre-checks (read-only): confirm from hypervisor configuration why the
   guest is stopped and whether it is set to start on boot; confirm a
   current whole-guest backup exists in the PBS job coverage.
3. Start the secondary guest only. Change no resolver configuration on the
   primary, the Docker host, DHCP, or clients.
4. Verify from the hypervisor and from `<docker-host>`: port 53 UDP/TCP
   answers on the secondary, then one `dig` against it from the Docker host.
5. Sync configuration one-way from primary to secondary by a reviewed
   export/import with a diff shown before applying; do not enable any sync
   daemon until the diff behaviour has been observed once.
6. Rollback: stop the secondary guest. This restores the exact prior state
   because no client or daemon configuration was edited (the Docker daemon
   already lists the secondary; a non-answering secondary is the status quo).
7. Follow-up gates (separate tickets): remove or repair the dead DoH route,
   decide the dormant sync container's fate, and the longer-term target in
   [dns-architecture.md](dns-architecture.md).

Explicitly not proposed here: editing the Docker daemon DNS list (that needs
a daemon restart and is a larger blast radius than starting the secondary),
and any change to clients before the secondary has answered probes.

## What remains unknown for #46 acceptance

[backup-inventory.md](backup-inventory.md) is the #46 inventory; this pass
closes only the guest-inside presence checks listed above. Still open:

- Application-native dumps inside the 17 stopped containers and inside
  containers on `<docker-host>`: `NOT VERIFIED` (would require starting
  guests or entering containers beyond presence checks; cron shows no dump
  jobs, which is absence of evidence, not evidence of absence).
- Windows test VM inside state: `NOT VERIFIED` (guest agent guest-exec
  disabled; enabling it is a guest change needing its own gate).
- NAS VM data-pool capacity and dataset quotas: `NOT VERIFIED` in this pass
  (pool state and ARC were measured; capacity was not).
- Protected guest (1): `NOT VERIFIED` by boundary, deliberately.
- Why the secondary DNS guest is stopped, and its internal configuration:
  `NOT VERIFIED`.
- Backup timer identities on guests: redacted by design; only counts and
  next-run times were collected.
- Restore testing and PBS verification: still `NOT RUN`, unchanged from
  [backup-inventory.md](backup-inventory.md). No schedule overlap, retention,
  or offsite-copy conclusion changes because of this pass.

## Refresh

```bash
ssh root@<proxmox-host> 'pct exec <dns-primary-ct> -- ss -lunp'
ssh root@<proxmox-host> 'pct exec <docker-host-ct> -- docker ps -q | wc -l'
ssh root@<proxmox-host> 'qm guest exec <truenas-vm> -- awk "/^size |^c /" /proc/spl/kstat/zfs/arcstats'
ssh root@<proxmox-host> 'pct listsnapshot <guest> | wc -l'
```

Placeholders above are redacted per [CONTRIBUTING.md](../../CONTRIBUTING.md);
substitute values locally, never in Git.
