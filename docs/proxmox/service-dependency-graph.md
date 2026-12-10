# Service dependency graph (HL-11)

Status: living snapshot, 2026-12-10.
Scope and method: read-only inspection of Docker host CT 112 (`<docker-host>`) on
PVE `<proxmox-host>`, cross-checked against live Traefik configuration, DNS queries,
TCP probes, and PBS/cron configuration. No container or guest was started, stopped,
or changed. Only CT 112 was entered; claims about other hosts are marked
`UNVERIFIED` unless a probe from CT 112 proves them.

Inputs: issue #44 plus HL-10 (`docs/proxmox/docker-inventory.md` on `dev`) and the
backup inventory (`docs/proxmox/backup-inventory.md` on `dev`).

Edge notation: `A -> B [evidence]`. `VERIFIED` means observed live from CT 112.
`UNVERIFIED` means inferred from configuration or naming only.

## 1. Address map

| Address | What it is | Evidence |
|---|---|---|
| `<proxmox-host>` | PVE host for this work | SSH hostname, `pct`/`qm` available |
| `<docker-host>` | CT 112, the Docker host | `ip -4 addr` |
| `<dns-primary>` | Primary resolver; the only one answering | `resolv.conf`; `dig` answered |
| `<dns-secondary>` | Configured secondary resolver | Docker `daemon.json`; `dig` timed out, TCP/53 closed |
| `<adguard-1>`, `.100` | Traefik targets `adguard1`, `adguard2` | TCP/443 closed, HTTP 000 from CT 112 |
| `<media-host>` | Media/arr host | 15 Traefik backends point here |
| `<s3-host>` | S3 host: Garage and RustFS | 4 Traefik backends point here |
| `<registry-mirror>` | Docker registry mirror | `daemon.json` |
| `<insecure-registry>` | Insecure registry and Frontail | `daemon.json`, Traefik |
| `<truenas-host>` | TrueNAS web UI | Traefik |
| `<uptime-kuma-2>` | Second Uptime Kuma target | Traefik `up-kuma` |

Other Traefik targets are listed in §3.2.

## 2. Running services (16)

Sources: `docker ps` on CT 112 and HL-10. All run from `/opt` Compose projects.

| Service | Project | Role | Depends on |
|---|---|---|---|
| `traefik` | `traefik-master` | Reverse proxy, TLS termination | Docker socket, DNS, `proxy` network |
| `error-pages` | `traefik-error-pages` | Custom 4xx/5xx pages | Traefik (`error-pages@docker` catch-all) |
| `whoami` | `traefik-master` | Test backend | Traefik |
| `dockhand` | `dockhand` | Docker management UI | Docker API, `proxy` network |
| `forgejo` | `forgejo` | Git forge | `forgejo-db`, `proxy` network |
| `forgejo-db` | `forgejo` | PostgreSQL 16 | Local volume |
| `forgejo-dind` | `forgejo` | Docker-in-Docker for CI | Local volume |
| `forgejo-runner` | `forgejo` | Forgejo Actions runner | `forgejo`, `forgejo-dind` |
| `rsshub-redis-1` | `rsshub` | RSSHub cache | Local volume |
| `rsshub-browserless-1` | `rsshub` | Headless browser | - |
| `rsshub-real-browser-1` | `rsshub` | Headless browser | - |
| `slink` | `slink` | Image sharing | `proxy` network, local volumes |
| `socket-proxy` | `socket-proxy` | Docker socket proxy, published on `:2375` | Docker socket |
| `nexterm` | `nexterm` | SSH/RDP web client | `socket-proxy-net` |
| `uptime-kuma` | `uptime-kuma` | Uptime monitoring, `:4001` | Outbound checks `UNVERIFIED` |
| `isponsorblocktv` | `isponsorblocktv` | SponsorBlock for YouTube TV | YouTube TV on LAN `UNVERIFIED` |

Dormant: 25 stopped containers in 15 projects (HL-10 §Dormant stacks), including
`monitor` (7), `changedetection` (4), `lagident` (2), `adguardhome-sync`,
`doh-server` files without a container, `traefik-manager`, `nextexplorer`,
`subtrackr`. Their runtime edges are `UNVERIFIED` because they were not started.

## 3. Dependency edges

### 3.1 Service to service

| Edge | Kind | Evidence |
|---|---|---|
| `forgejo -> forgejo-db` | hard | Compose `depends_on` in `/opt/stacks/forgejo/docker-compose.yml` |
| `forgejo-runner -> forgejo` | hard | Compose `depends_on`; runner executes Forgejo CI |
| `forgejo-runner -> forgejo-dind` | hard | Same project; Docker-in-Docker for jobs `UNVERIFIED` exact wiring |
| `rsshub -> rsshub-redis-1` | hard | Same Compose project; RSSHub cache |
| `rsshub -> rsshub-browserless-1`, `rsshub-real-browser-1` | soft | Same project; browser-backed routes only |
| `dockhand -> Docker API` | hard | It is a Docker management UI; `socket-proxy` publishes `:2375` |
| `nexterm -> socket-proxy-net` | soft | Compose network declaration |
| `traefik -> error-pages` | soft | Router `error-pages@docker`, `HostRegexp(.)` |
| `uptime-kuma -> monitored endpoints` | soft | Function; targets not inspected |

### 3.2 Service to reverse proxy

Traefik is the front door. CT 112 publishes `:80` and `:443`; the API is on
`127.0.0.1:8080`; `:9090` is also published. 49 unique Host-routed services exist.

| Backend group | Routed services | Status from CT 112 |
|---|---|---|
| `.101` self | `forgejo-web:3333`, `dockhand1:5002`, `doh-cluster:8053`, `subtrackr:8181`, `nextexplorer:3001`, `komodo1:9120` | `3333`, `5002` listening. `8053`, `8181`, `3001`, `9120` have **no listener** -> dead routes |
| `.97` | `pihole1`, `pihole-ts` | Resolver answers. `-ts` needs Tailscale, absent |
| `.98` | `pihole2` | DNS timeout, TCP/53 closed -> **dead** |
| `.99`, `.100` | `adguard1`, `adguard2` | TCP/443 closed, HTTP 000 -> **unreachable** |
| `.41` | `sonarr`, `radarr`, `prowlarr`, `bazarr`, `jackett`, `qbitorrent`, `flaresolverr`, `profilarr`, `huntarr`, `jellyserr`, `km-arr`, `nextexplorer-arr`, `trailarr`, `autolimit`, `jellyfin` | Route present; liveness `UNVERIFIED` |
| `.161` | `garage-api:3900`, `garage-web:3909`, `rsfs-api:9000`, `rustfs-web:9001` | Route present; two object stores on one host |
| `.9` | `immich` | `UNVERIFIED` |
| `.12` | `linkwarden` | `UNVERIFIED` |
| `.14` | `rss` | `UNVERIFIED` |
| `.17` | `metube` | `UNVERIFIED` |
| `.23` | `frontail` | `UNVERIFIED` |
| `.24` | `truenas` | `UNVERIFIED` |
| `.25` | `teams-cloud` | `UNVERIFIED` |
| `.106` | `homepage` | `UNVERIFIED` |
| `.107` | `up-kuma:3001` | Duplicate of local `uptime-kuma`; canonical one `UNVERIFIED` |
| `.150` | `vault_warden` | `UNVERIFIED` |
| `.151` | `coll`, `opncloud` (both `:9200`) | Same backend, two names |
| `.152` | `aphs` | `UNVERIFIED` |
| `.153` | `radicale-caldav` | `UNVERIFIED` |
| `.240` | `degoog` | `UNVERIFIED` |
| `127.0.0.1:9090` | `cockpit` | **Misrouted**: loopback inside the Traefik container; `:9090` on CT 112 is Traefik's published port, not a Cockpit listener |
| internal | `api`, `dashboard`, `debug`, `prometheus`, `noop` | Traefik internals |

### 3.3 Service to DNS

| Edge | Evidence |
|---|---|
| Every CT 112 process -> `<dns-primary>` | `/etc/resolv.conf`; `getent hosts` and `dig @.97` answer |
| Docker daemon -> `.97`, `.98` | `daemon.json` `"dns"` |
| Docker image pulls -> `.11:8080` mirror, `.23:8080`, `<registry-host>` | `daemon.json` mirrors and insecure registries |
| `dns.<internal-domain>` -> `doh-cluster` -> `.101:8053` | Router exists; **no listener** on 8053 -> DoH broken |
| `adguardhome-sync` -> resolvers | Container dormant; no sync running |

`.98` is a dead dependency: it is configured in `daemon.json` but does not answer,
so `.97` is a single point of failure for name resolution on the Docker host.

### 3.4 Service to storage

| Edge | Evidence |
|---|---|
| 16 running containers -> CT 112 rootfs | HL-10: images, named volumes, and binds under `/opt` |
| CT 112 -> no NFS/CIFS mounts | `mount` showed only local filesystems and `/etc/pve` fuse |
| PBS datastore -> `pbs-nfs` (NFS) | `pvesm status`: 2 TiB, 15.64% used |
| Disabled vzdump job -> `TrueNAS-NFS` | `jobs.cfg`, `enabled 0`; 24.6 TiB, 1.15% used |

Object data on `.161` (Garage/RustFS) is outside CT 112 and not covered by the
CT 112 backup; its own coverage is `UNVERIFIED`.

### 3.5 Backup to data

| Edge | Evidence |
|---|---|
| PBS job -> CT 112 (and 29 other guests) | `jobs.cfg`: enabled, daily 02:00, `storage pbs-nfs`, snapshot mode, retention daily 7 / weekly 4 / monthly 6 |
| PBS job -> excludes `/var/lib/zot/*` | `jobs.cfg` `exclude-path` |
| Second vzdump job -> TrueNAS-NFS | `jobs.cfg` `enabled 0` |
| `rclone` cron -> Immich / NFS copies | **Broken**: `/opt/stacks/cronmaster/scripts` does not exist and `rclone` is not installed |

There are no application-consistent database dumps in the graph. Restore
granularity is the whole guest (or PBS file restore), not per-application.

### 3.6 Remote access

| Edge | Evidence |
|---|---|
| Traefik -> Tailscale socket | Bind mount `/var/run/tailscale/tailscaled.sock`; unit is **masked** and inactive on CT 112 |
| `pihole-ts`, `proxmox-aoostar0-ts` routers -> tailnet clients | Tailscale absent on CT 112 and PVE host (`no-binary`, masked) |
| Docs -> Tailscale Serve/Services | `docs/remote-access/tailscale-access.md` describes intended use; no installation evidence |

## 4. Conflicts and duplicate ownership

Ranked by operational impact.

1. **DNS single point of failure.** Only `.97` answers. `.98`, configured as the
   Docker daemon's secondary resolver, is dead. `adguard1`/`adguard2` UIs are
   unreachable, the DoH route has no backend, and the resolver-sync container is
   stopped. One resolver failure stops name resolution on the Docker host.
2. **Backup has no working second copy.** PBS is the only working backup path, and
   its datastore is itself NFS. The TrueNAS-NFS vzdump job is disabled, and both
   rclone cron jobs reference a missing script directory while `rclone` is absent.
3. **Traefik fronts dead or wrong backends.** `doh-cluster`, `subtrackr`,
   `nextexplorer`, `komodo1` have no listener; `pihole2` and `adguard1/2` are
   unreachable; `cockpit` points at Traefik's own loopback port. Symptom: 502s and a
   misleading dashboard.
4. **Duplicate roles.** Garage and RustFS both serve S3 on `.161`; two Uptime Kuma
   instances exist (local `:4001`, `.107:3001`); Docker management appears as
   `dockhand` locally and `dockhand1`/`komodo1` routes; DNS names mix `pihole*` and
   `adguard*` with no running sync.
5. **Remote access is documented but not deployed.** `tailscaled` is masked on both
   CT 112 and the PVE host, while Traefik still has Tailscale-only routers and a
   dead socket mount.

## 5. Load-bearing nodes

| Node | Why it is load-bearing | Failure effect |
|---|---|---|
| `<dns-primary>` resolver | Sole answering DNS server | Name resolution and image pulls fail |
| Traefik on CT 112 | Front door for 49 routed services | All hostname-based access fails |
| PBS + `pbs-nfs` | Only working backup path | No restore point for CT 112 |
| CT 112 rootfs | Holds every app volume and bind | All local application data lost together |

Tailscale is **not** load-bearing in this boundary: it is not running.

## 6. Limits

- Only CT 112 was entered. `.41`, `.161`, `.97/.98/.99/.100`, and the others were
  probed from CT 112 or read from Traefik configuration; their internal state is
  `UNVERIFIED`.
- Dormant stacks were not started, so their edges are unknown.
- `rclone` configuration was not read (it can contain credentials) and the binary is
  not installed, so remote destinations could not be listed.
- This is a one-time snapshot. Re-run the commands below before relying on it.

Refresh:

```bash
ssh root@<proxmox-host> 'pct exec 112 -- docker ps --format "{{.Names}}\t{{.Label \"com.docker.compose.project\"}}"'
ssh root@<proxmox-host> 'pct exec 112 -- python3 -c "import json,urllib.request; print(json.load(urllib.request.urlopen(\"http://127.0.0.1:8080/api/http/routers\")))"'
ssh root@<proxmox-host> 'cat /etc/pve/jobs.cfg; pvesm status'
ssh root@<proxmox-host> 'pct exec 112 -- sh -c "cat /etc/resolv.conf /etc/docker/daemon.json; crontab -l"'
```
