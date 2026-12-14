# File manager comparison: install, managed files, TrueNAS link (2026-12-14)

Chosen production software on the guest: **FileBrowser Quantum v2.1.0-stable,
native binary + systemd (no Docker)**. The other two were measured in
temporary LXC guests (guest NextExplorer, guest FileX) and removed after
verification; guest never stopped. Scores are in `file-manager-lxc.md`
(section "FM-C comparative campaign"): Quantum 71, FileX 62,
NextExplorer 60 of 100, usability 0 for all (browser NOT RUN).

## Comparative table (measured on this host unless marked doc)

| Area | FileBrowser Quantum v2.1.0 | NextExplorer v4.0.1 | FileX v0.68.1 |
|---|---|---|---|
| Install on the guest | Native binary + systemd, live verified | Official Docker image in Debian LXC; needs nesting+keyctl for overlayfs | Official Docker image (or Go binary tarball) in Debian LXC |
| 12 named RW sources | Native, live: 12 sources, 11/12 RW verified | Per-user volumes doc; 12-volume config UNPROVEN here | Multi-storage doc; secondaries UNPROVEN here |
| Content search | Unsupported (self-declared) | Native ripgrep deep search | Unverified |
| Filename search | Native indexed | Native | Native, unverified |
| RAM idle (measured) | RSS 76-80 MB | 56-76 MiB | 26-45 MiB |
| Protocols served | WebDAV | HTTP only | S3/SFTP/FTPS/NFS/WebDAV |
| Auth | Local + OIDC/LDAP documented, 2FA | Local + passkey/TOTP; no LDAP | Local + declared SSO/LDAP |
| Mount failure handling | Fail-closed guard (ExecStartPre), verified | Native volumes only | Lazy NFS catalogue (no fsnotify) |
| Maturity | Stable v2.1.0 | v4.0.1 (v4.0.0 was prerelease) | Pre-1.0 0.68.x, breaking-change cadence |
| Licence | Apache-2.0 | GPL-3.0 | Proprietary upstream terms, check before prod |
| Why not chosen / chosen | CHOSEN: only one proven on the real 12-dataset RW matrix | Loses WebDAV/LDAP, 12-source RW unproven | Loses on maturity (pre-1.0) and 12-source RW unproven |

## 1. FileBrowser Quantum (chosen, on the guest)

Install (native, reproducible via Community Scripts addon pattern):

- Guest: Debian LXC unprivileged, 2 vCPU / 1024 MiB / 512 MiB swap / 8 GB,
  hostname `filebrowser`, DHCP on vmbr0 (observed <lan-host>).
- Binary: `/usr/local/bin/filebrowser` (v2.1.0-stable), addon SHA-256 pinned
  in `ansible/roles/filebrowser_lxc/defaults/main.yml`.
- Service identity: user `filebrowser` (uid 999 inside), groups
  `filebrowser,nas3000,fbq-zot`; systemd drop-in `20-hardening.conf`
  (NoNewPrivileges, ProtectSystem=strict, ReadWritePaths only for its dir).
- Mount guard: `/usr/local/sbin/fbq-mountguard.sh` as ExecStartPre
  (drop-in `10-mountguard.conf`); exits non-zero if any of the 12 binds is
  missing or not RW, so the service fails closed.

Managed files (source of truth: `ansible/roles/filebrowser_lxc/`):

- `templates/fq-config.yaml.j2` -> `/usr/local/community-scripts/fq-config.yaml`
  (mode 0600, no credentials). Invariants: `defaultEnabled: true`,
  `denyByDefault: true`; per-source allow rules live in the app DB.
- `files/fbq-mountguard.sh` -> `/usr/local/sbin/fbq-mountguard.sh`.
- `templates/10-mountguard.conf.j2`, `templates/20-hardening.conf.j2` ->
  `/etc/systemd/system/filebrowser.service.d/`.
- App DB correct path: `/usr/local/community-scripts/filebrowser.sqlite`
  (run admin CLI with cwd there as the service user, else a stray DB appears
  in `$HOME`).

TrueNAS link: Proxmox host mounts each dataset from
`<nas-host>:/mnt/<pool>/<dataset>` under `/mnt/NAS/<dataset>`; the guest
binds them (mp0..mp11, RW) to `/srv/data/*` and `/srv/photos/*`. Pivot idmap
(container uid 3000 -> host 3000, 3001 -> 3001, tail to 103002+) makes the
service user write as the NAS ACL identity. One dataset,
`0-Cloud-filen`, is still FAIL on write: needs a TrueNAS NFSv4 ACL grant for
group 3000 on the dataset root only (operator action; no chmod 777, no
recursive chown, no privileged LXC).

## 2. NextExplorer (measured on guest, removed)

Install used for the trial (official image, no source build):

```bash
docker run -d --name nextexplorer --restart unless-stopped -p 3000:3000 \
  -e PUID=3000 -e PGID=3000 -e VOLUME_ROOT=/srv/bench \
  -v /srv/nx-config:/config -v /srv/nx-cache:/cache -v /srv/bench:/srv/bench \
  nxzai/explorer:v4.0.1
```

Managed files if adopted: `/config` (SQLite app.db, session-secret),
`/cache` (thumbnails), per-user volumes in the DB; first admin created via
`POST /api/auth/setup` with `{email, username, password}`.

TrueNAS link (theoretical, not driven at 12 sources): would need the same
host NFS mounts + pivot idmap binds to `/srv/data/*`, then 12 named volumes
(`readwrite`) mapped per user. The entrypoint honours PUID/PGID=3000, but
the 12-volume RW matrix was never proven here, and Docker in an
unprivileged LXC needs `nesting=1,keyctl=1` for overlayfs.

## 3. FileX (measured on guest, removed)

Install used for the trial (official image; tarball SHA-256 verified against
`checksums.txt` before use):

```bash
docker run -d --name filex --restart unless-stopped -p 5212:5212 \
  -e FILEX_DEFAULT_STORAGE_DRIVER=local \
  -e FILEX_DEFAULT_STORAGE_PATH=/srv/bench \
  -v /srv/filex-data:/data -v /srv/bench:/srv/bench \
  ghcr.io/brf-tech/filex:slim-v0.68.1
```

Managed files if adopted: `/data/instance.sqlite`, `/data/thumbs`,
`/data/.first-run.txt` (first-run admin, mode 0600: read it once, rotate,
then remove). Logs warn NFS has no fsnotify: catalogue is reconciled lazily
on open.

TrueNAS link (theoretical, not driven at 12 sources): `Files` storage seeded
from a local path; 12 named storages would mirror the 12 host binds.
Multi-protocol serving (S3/SFTP/FTPS/NFS/WebDAV) and MCP are its strengths,
but it is pre-1.0 (0.68.x) and the 12-source RW gate was not proven.

## Cleanup record

The temporary NextExplorer and FileX benchmark guests were destroyed after
measurement (see verification in the final report). The production guest
was kept running throughout; no production dataset was mounted RW into the
trial guests beyond the disposable benchmark bind.
