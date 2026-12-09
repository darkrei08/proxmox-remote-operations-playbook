# Docker host and application stack inventory

Read-only inventory of the Docker host that runs the self-hosted application stack.

- Evidence date: 2026-12-10 (host clock).
- Status labels: `VERIFIED` read from the live host in this pass; `OBSERVED` point-in-time
  measurement; `NOT VERIFIED` could not be confirmed; `BLOCKED` outside the permitted boundary.

## Scope and method

- Host: one Docker host, the Proxmox LXC guest `<docker-host>` on the node documented in
  [README.md](README.md).
- Access: read-only commands over SSH: `docker ps`, `docker inspect`, `docker stats`,
  `docker system df`, `docker network ls`, plus reads of Compose files, `traefik.yaml` and
  `daemon.json`. No container was started, stopped, recreated, pruned or removed, and no
  Compose file was edited.
- A second Docker binary exists in one of the protected containers documented in
  [README.md](README.md). It was not inspected: `BLOCKED` by the repository boundary.
- External reachability (router port-forwarding) cannot be seen from inside the guest:
  `NOT VERIFIED`. Everything below describes the host and its Docker network only.
- Raw evidence stays local and outside Git (see [Evidence](#evidence)).

## Summary

- Docker Engine 29.10.1, API 1.57, Compose v2.40.3, containerd 2.4.2, runc 1.5.3.
  Swarm is inactive.
- 16 running containers in 10 Compose projects; 25 stopped containers in 15 projects.
- 59 images (23.04 GB, 20 dangling), 75 volumes (21.76 GB, 16.37 GB reclaimable),
  19 networks (16 user-defined bridges), empty build cache.
- No Docker secrets and no Swarm: secrets arrive as environment variables or `.env` files,
  with one file-based secret (`APP_SECRET_FILE`).
- Updates: Dockhand only (manual, UI-driven). No Watchtower, no unattended upgrades,
  no prune timers.
- Backups: whole-guest Proxmox backup (nightly PBS job). No application-level dump exists
  for any database.

## Host facts

| Fact | Value | Status |
|---|---|---|
| Docker Engine / API | 29.10.1 / 1.57 | VERIFIED |
| Docker Compose | v2.40.3 (CLI plugin) | VERIFIED |
| containerd / runc | 2.4.2 / 1.5.3 | VERIFIED |
| Storage driver | overlay2 on ext4 | VERIFIED |
| Docker root | `/var/lib/docker` on the guest root disk | VERIFIED |
| Logging driver | `journald` (default); Uptime Kuma overrides to `json-file` | VERIFIED |
| Cgroup | systemd driver, v2 | VERIFIED |
| Swarm | inactive; no Docker secrets in use | VERIFIED |
| Systemd units | `containerd.service`, `docker.service`, `docker.socket` enabled and active | VERIFIED |
| Daemon config | journald logging; internal DNS servers; registry mirror and two insecure HTTP registries (addresses omitted) | VERIFIED |
| Automatic updates | none configured (no unattended-upgrades, no Watchtower) | VERIFIED |
| Prune/update timers | none | VERIFIED |

## Remembered name resolution

Names from the task were checked against running images, labels, Compose files and
repository text. Nothing is resolved by similarity alone.

| Remembered name | What the host actually shows | Verdict |
|---|---|---|
| Traefik | `traefik:latest` v3.8.1 in project `traefik-master`, plus `error-pages` and `whoami` | RESOLVED |
| CrowdSec | No container, image or Compose file mentions it | NOT FOUND |
| Docktail | No container, image or Compose file mentions it | NOT FOUND |
| DNS Watch | No such service. Nearest: stopped `dnsweaver` and `adguardhome-sync`; a `nebula-sync` Compose file. The daemon points at DNS resolvers that run outside this Docker host | NOT FOUND (nearest matches are different services) |
| Pi-hole | No Pi-hole image or container. AdGuard-related stacks exist instead | NOT FOUND |
| Technitium | No container or image | NOT FOUND |
| Dockploy / Dokploy | No container or image. Dockhand is the Docker manager in use | NOT FOUND |
| Dockge | No container, image or Compose file runs it. Dockhand is the manager in use | NOT FOUND |
| Forge-related | Forgejo, Forgejo runner and Docker-in-Docker for Actions, plus PostgreSQL | RESOLVED |

## Running services

Common facts for all 16 running containers:

- Host: this Docker host (`<docker-host>`).
- CPU/RAM: `OBSERVED` snapshot from `docker stats`; total about 890 MiB across 16 containers,
  every container below 2% CPU. Sum of per-container usage, not a precise host total.
- Resource limits: only `socket-proxy` has a memory limit (64 MiB). No CPU limits anywhere.
- Owner: not recorded per service; a single homelab operator is the only documented user.
- Backup: covered by the whole-guest PBS backup. No app-level backup.

### dockhand

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `dockhand` | `fnsys/dockhand:latest` | Docker management web UI | unless-stopped | yes | 151.6 MiB |

- Deployment: Compose file at `/opt/dockhand/compose.yml` (project `dockhand`), host port
  5002 to container 3000, also routed through Traefik with TLS.
- Upstream repo: not in image labels; image name only. License: `NOT VERIFIED`.
- Dependencies: Docker socket, `/opt/stacks`, Forgejo over SSH.
- Storage: `/opt/dockhand/data` (SQLite database), `/opt/stacks` bind mount (read-write),
  SSH key and SSH config bind mounts (read-only).
- Secrets: `DATABASE_URL`, plus `NODE_TLS_REJECT_UNAUTHORIZED=0` and `GIT_SSL_NO_VERIFY=true`.
- Privileges: `/var/run/docker.sock` mounted read-write.
- Network exposure: LAN port 5002 and a Traefik TLS route.
- Security classification: **high**: the read-write Docker socket is host-root equivalent,
  and TLS verification is disabled for its outbound Git/HTTP calls.
- Recommendation: **improve** (drop the Docker socket to a proxy, remove the TLS bypass).

### forgejo

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `forgejo` | `codeberg.org/forgejo/forgejo:14` (14.0.5) | Git forge | always | no | 98.1 MiB |
| `forgejo-db` | `postgres:16` | Forgejo database | always | yes | 33.1 MiB |
| `forgejo-dind` | `docker:26-dind` | Docker-in-Docker for Actions | always | no | 39.6 MiB |
| `forgejo-runner` | `code.forgejo.org/forgejo/runner:12` (12.13.3) | Actions runner | always | no | 13.0 MiB |

- Deployment: Compose file at `/opt/stacks/forgejo/docker-compose.yml`. Forgejo publishes
  3333 (web) and 2222 (SSH); Docker-in-Docker publishes 2375 on all interfaces.
- Upstream repo: `codeberg.org/forgejo/forgejo`, `code.forgejo.org/forgejo/runner`.
  License: GPL-3.0-or-later (image labels). PostgreSQL license for the database image:
  upstream, not in image labels.
- Dependencies: PostgreSQL, Docker-in-Docker, runner, `/opt/stacks/forgejo/config`.
- Storage: named volumes `forgejo_forgejo_data`, `forgejo_db-data`, `forgejo_runner-data`
  (used as the dind Docker root), plus the config bind mount.
- Secrets: database user/password and Forgejo database password as environment variables.
  `POSTGRES_PASSWORD` and `FORGEJO__database__PASSWD`.
- Privileges: `forgejo-runner` mounts the host Docker socket read-write;
  `forgejo-dind` has no TLS on its API (`DOCKER_TLS_CERTDIR` unset) and is not privileged but
  runs with a disabled seccomp profile (`label=disable`).
- Network exposure: Forgejo web and SSH ports on the LAN; the unauthenticated dind API on
  port 2375 on all interfaces.
- Security classification: **high**: an unauthenticated Docker API and a runner with the
  host socket. Either one gives control beyond the app.
- Recommendation: **keep, then improve** (bind 2375 to localhost or the Forgejo network,
  remove the host socket from the runner).

### isponsorblocktv

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `isponsorblocktv` | `ghcr.io/dmunozv04/isponsorblocktv` (v2.11.0) | SponsorBlock client for YouTube TV | unless-stopped | no | 17.9 MiB |

- Deployment: Compose file at `/opt/stacks/isponsorblocktv/compose.yaml`, own network, no
  published ports.
- Upstream repo: `github.com/dmunozv04/iSponsorBlockTV`. License: GPL-3.0 (image label).
- Storage: bind mount `/opt/stacks/isponsorblocktv/data`.
- Security classification: **low** (no ports, no socket, no sensitive data).
- Recommendation: **keep**.

### nexterm

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `nexterm` | `germannewsmaker/nexterm:latest` | Web terminal gateway (SSH/VNC/RDP) | always | no | 81.7 MiB |

- Deployment: Compose file under `/opt/stacks/localhost/nexterm/`, host port 7989 to 6989,
  routed through Traefik.
- Upstream repo: not in image labels. License: `NOT VERIFIED`.
- Storage: named volume `nexterm_nexterm`.
- Secrets: `ENCRYPTION_KEY` as an environment variable.
- Network exposure: LAN port and a Traefik TLS route.
- Security classification: **medium**: it concentrates credentials and remote sessions to
  other machines.
- Recommendation: **keep**.

### rsshub

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `rsshub-redis-1` | `redis:alpine` | Cache | always | yes | 8.4 MiB |
| `rsshub-browserless-1` | `browserless/chrome` (from local registry) | Headless browser | always | yes | 70.0 MiB |
| `rsshub-real-browser-1` | `ghcr.io/hyoban/puppeteer-real-browser-hono` | Headless browser | always | yes | 12.7 MiB |
| `rsshub-rsshub-1` | `diygod/rsshub` | RSS generator | created (stopped) | no | 0 |

- Deployment: Compose file at `/opt/stacks/rsshub/compose.yaml`. Only the browsers and
  cache run; the application container itself is stopped. One browser publishes port 3002.
- Upstream repo: the two browser images (labels present for the puppeteer one; the
  browserless image is an Ubuntu-based image without source labels). License:
  `NOT VERIFIED` for all three running images.
- Storage: named volume `rsshub_redis-data`.
- Network exposure: port 3002 on the LAN; the rest on the project network.
- Security classification: **medium**: headless browsers fetch arbitrary URLs.
- Recommendation: **consolidate**: either restore the RSSHub app or remove the browser/cache
  containers that currently run without it (about 90 MiB idle).

### slink

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `slink` | `anirdev/slink:latest` (v1.14.7) | Self-hosted image sharing | unless-stopped | yes | 94.1 MiB |

- Deployment: Compose file at `/opt/stacks/slink/compose.yaml`, host port 3030 to 3000,
  routed through Traefik.
- Upstream repo: `github.com/andrii-kryvoviaz/slink`. License: AGPL-3.0 (image label).
- Storage: named volumes `slink_data`, `slink_images`, and one anonymous volume.
- Secrets: `APP_SECRET_FILE` (file-based secret) plus `ADMIN_PASSWORD` as an environment
  variable.
- Network exposure: LAN port and a Traefik TLS route.
- Security classification: **medium** (authenticated app holding uploaded content).
- Recommendation: **keep**.

### socket-proxy

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `socket-proxy` | `ghcr.io/tecnativa/docker-socket-proxy:latest` (nightly) | Filtered Docker API proxy | always | no | 10.9 MiB (limit 64 MiB) |

- Deployment: Compose file at `/opt/stacks/socket-proxy/compose.yaml`, no published ports,
  dedicated network.
- Upstream repo: `github.com/Tecnativa/docker-socket-proxy`. License: Apache-2.0 (image label).
- Storage: none; read-only root filesystem with tmpfs.
- Privileges: Docker socket mounted read-only, `cap_drop: ALL`, `no-new-privileges`.
- Configuration risk: `POST=1` and `BUILD=1` are enabled, so the proxy accepts write
  operations. A read-only socket mount does not make the API read-only.
- Security classification: **medium** (write-capable Docker API on an internal network).
- Recommendation: **keep, then improve** (disable `POST` and `BUILD`; Traefik currently does
  not use it anyway).

### traefik-master

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `traefik` | `traefik:latest` (v3.8.1) | Edge reverse proxy and TCP/UDP router | always | no | 100.1 MiB |
| `error-pages` | `tarampampam/error-pages:latest` | Error page server | always | yes | 9.3 MiB |
| `whoami` | `traefik/whoami` (1.12.0) | Request echo test service | always | no | 1.6 MiB |

- Deployment: Compose file at `/opt/stacks/traefik-master/` (project `traefik-master`) and
  `/opt/stacks/traefik-error-pages/compose.yaml`.
- Upstream repo: `github.com/traefik/traefik`, `github.com/tarampampam/error-pages`,
  `github.com/traefik/whoami`. License: MIT for error-pages (image label); Traefik and whoami
  have no license label (`NOT VERIFIED`).
- Dependencies: Docker socket, ACME certificates (Cloudflare DNS challenge), a basic-auth
  users file, certificates from a local lego directory, Docker provider labels.
- Storage: named volumes `traefik-acme`, `traefik-logs`; bind mounts for config, certs and
  `users.txt`.
- Secrets: Cloudflare API tokens as environment variables; a `users.txt` file for basic
  auth, mounted read-only.
- Privileges: `/var/run/docker.sock` read-write; a `tailscaled.sock` mount that points at an
  empty directory (Docker created it because the socket does not exist), so that mount does
  nothing.
- Network exposure: the edge. Published host ports: 80, 443 (TCP and UDP), 25, 465, 587, 993,
  853 (TCP and UDP), 3478 (TCP and UDP), 51820/UDP, 8088 (metrics), 2322 (SSH entrypoint),
  3000, 50443; the API/dashboard on container port 8080 is published on all interfaces as
  9090 and on loopback as 8080.
- API exposure: `api.insecure: true` in `traefik.yaml`. The overview API answered without
  authentication. `VERIFIED`.
- Security classification: **high**: it terminates all ingress, holds registry and DNS
  credentials, and exposes an unauthenticated API and dashboard.
- Recommendation: **keep, then improve** (authenticate the dashboard/API, restrict it to
  loopback, drop the read-write socket, remove the dead Tailscale mount). `whoami`:
  **retire** once it is no longer needed as a test.

### uptime-kuma

| Container | Image | Role | Restart | Healthcheck | RAM (obs.) |
|---|---|---|---|---|---|
| `uptime-kuma` | `louislam/uptime-kuma:2` | Uptime and service monitoring | always | yes | 147.6 MiB |

- Deployment: Compose file at `/opt/stacks/uptime-kuma/compose.yaml`, host port 4001 to 3001.
- Upstream repo: `github.com/louislam/uptime-kuma` (image label). License: `NOT VERIFIED`
  from the image; the upstream project is the authority.
- Dependencies: Docker socket (read-only) for container monitoring.
- Storage: bind mount `/path/to/data` (the literal directory name) holding `kuma.db` and
  uploads. It works, but the path is a placeholder that was never renamed.
- Logging: `json-file`, the only container that ignores the host-wide `journald` default.
- Security classification: **low to medium** (read-only socket, monitoring credentials in
  its database).
- Recommendation: **keep, then improve** (rename the data path, align the log driver).

## Dormant stacks (stopped containers)

25 containers are stopped. They consume no CPU/RAM but keep images and volumes alive.

| Compose project | Containers (state) | Images | Recommendation |
|---|---|---|---|
| `monitor` | 7 (6 created, 1 exited) | Grafana, Loki, Prometheus, node_exporter, blackbox_exporter, adguard_exporter, promtail | **consolidate** or **retire**: Uptime Kuma already covers uptime |
| `changedetection` | 4 (created) | changedetection.io, lightpanda, browserless chrome, sockpuppetbrowser | **retire** or **consolidate** |
| `lagident` | 2 (exited) | lagident app, MySQL 8.0.31 | **retire** (exited for months) |
| `brightbean-studio` | 1 (created) | PostgreSQL 16 | **review** |
| `bulwarkmail` | 1 (created) | Bulwark webmail | **review** |
| `crikket` | 1 (created) | PostgreSQL 17 | **review** |
| `nextexplorer` | 1 (created) | nxzai/explorer | **retire** unless wanted |
| `prunemate` | 1 (created) | anoniemerd/prunemate | **retire** or **consolidate** with manual pruning |
| `subtrackr` | 1 (created) | bscott/subtrackr | **review** |
| `webyt` | 1 (created) | ytdlp web player | **review** |
| `traefik-manager` | 1 (created) | chr0nzz/traefik-manager | **retire** (Traefik config is file-based) |
| `traefik-dnsaware-master` | 1 (created) | dnsweaver | **review** |
| `traefik--certs-dumper` | 1 (created) | traefik-certs-dumper | **review** |
| `adguardhome-sync` | 1 (created) | bakito/adguardhome-sync | **review**: DNS sync may still be wanted |
| `rsshub` | 1 (created) | diygod/rsshub | see the rsshub entry above |

There are also Compose files and volumes without a container: `cf-ddns`, `doh-server`,
`linux-update-dashboard`, `nebula-sync`, `openreels`, `code-server`, `immich-opt`, `repos`,
`ssl`, `tuvix`, `tuvix-rss`, and the `vps-suite` files. Volumes from retired projects
(`komodo`, `tymeslot`, `wordpress`, `code-server`, `diction-ios`, `monitor`, and others)
remain.

## Host exposures and privilege summary

| Item | State | Status |
|---|---|---|
| Privileged containers | none | VERIFIED |
| Seccomp | builtin profile; dind disables it (`label=disable`) | VERIFIED |
| Docker socket consumers | `dockhand` rw, `forgejo-runner` rw, `traefik` rw, `socket-proxy` ro, `uptime-kuma` ro | VERIFIED |
| Unauthenticated Docker API | `forgejo-dind` on 2375, all interfaces | VERIFIED |
| Unauthenticated Traefik API | container 8080 published as 9090 (all interfaces) and 8080 (loopback) | VERIFIED |
| Containers with published ports | 8 of 16 | VERIFIED |
| Containers with healthchecks | 8 of 16 | VERIFIED |
| Containers with memory limits | 1 of 16 (`socket-proxy`) | VERIFIED |
| Containers with CPU limits | 0 | VERIFIED |

Main risks, in order:

1. The unauthenticated Docker-in-Docker API and the read-write host socket mounts together
   make the Forgejo stack the widest privilege path (high).
2. The Traefik dashboard/API is unauthenticated on all interfaces (medium to high).
3. The socket proxy accepts write operations although only read was intended (medium).
4. Dockhand disables TLS verification while holding the Docker socket (medium).
5. Secrets live in environment variables and `.env` files, readable by anyone who can read
   `/opt/stacks` or inspect a container (medium).

## Backup and update ownership

- Backup owner: the Proxmox host's nightly PBS job for all guests. Retention is documented
  in [retention-plan.md](retention-plan.md). Docker volumes, databases and Compose files all
  live inside the guest root filesystem, so the whole-guest backup is the only copy.
- There is no logical backup (`pg_dump`, Forgejo dump, Slink export) and no restore test for
  individual containers: `NOT VERIFIED`.
- Two rclone cron jobs inside the guest copy other data (photo library and an NFS share),
  not Docker data.
- Update owner: Dockhand, manually. Every image is `latest` or a floating tag except the
  pinned Base OS tags, so updates are not reproducible without the running image ID.

## Unresolved items

- Second Docker host in a protected container: `BLOCKED`, not inspected.
- CrowdSec, Docktail, DNS Watch, Pi-hole, Technitium, Dockploy/Dokploy: `NOT FOUND` on this
  host. Either they never existed here or they run elsewhere; not guessed.
- Router port-forwarding and therefore true internet exposure: `NOT VERIFIED`.
- License and upstream repository for images without OCI labels: `NOT VERIFIED`.
- Owner per service: not recorded anywhere.

## Evidence

Raw captures are kept locally at `<pi-temp>/hl10-evidence/` (not committed):
`docker-raw.txt`, `inspect-all.json`, `runtime.txt`, `runtime-extra.txt`, `proxmox-host.txt`,
`traefik-config.txt`, `images-units.txt`, `hosts-scan.txt`, and the collector scripts.
They contain private addresses and hostnames and must not be published as-is.
