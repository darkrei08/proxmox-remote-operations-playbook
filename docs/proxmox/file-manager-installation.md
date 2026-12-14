# File Manager installation and operations guide

Production choice: **FileBrowser Quantum**, native binary + systemd inside an
unprivileged Debian LXC. There is intentionally **no production Docker
Compose file**: the verified deployment does not use Docker. Trial Compose
snippets for the two challengers are at the end, labelled trial-only.

This guide is the repeatable install/operate path. Evidence, measurements,
and campaign history stay in the two companion documents:

- [file-manager-lxc.md](file-manager-lxc.md) — deployed runbook, dataset
  matrix, mount lifecycle, CLOSE acceptance evidence.
- [file-manager-comparison.md](file-manager-comparison.md) — Quantum vs
  NextExplorer vs FileX scoring and the disposable trial setup.

Placeholders in angle brackets (`<guest-id>`, `<lan-host>`, `<nas-host>`) are
operator-supplied from untracked inventory. Never commit real guest IDs,
LAN addresses, MAC addresses, or passwords to this repository.

## Architecture at a glance

```mermaid
flowchart LR
  NAS["TrueNAS datasets<br/>NFSv4 export"] --> HOST["Proxmox host<br/>fstab NFS mounts<br/>/mnt/NAS/<dataset>"]
  HOST --> BIND["LXC bind mounts<br/>mp slots, RW"]
  BIND --> SRC["Quantum sources<br/>/srv/data/*, /srv/photos/*"]
  GUARD["ExecStartPre mount guard<br/>fail-closed at start"] --> SVC["filebrowser.service<br/>dedicated user, port 8080"]
  SRC --> SVC
```

Host `fstab` owns the NFS mounts (systemd-generated units). Ansible does not
manage the NFS mounts or `pct create`; it converges the in-guest desired
state (config, guard, drop-ins, readback asserts).

## Prerequisites

- Proxmox host with a Debian 13 LXC template and an `local-lvm` (or
  equivalent) storage.
- TrueNAS pool with the twelve authorized datasets exported over NFSv4.
- LAN DHCP; reserve the guest address on the DHCP authority afterwards.
- Untracked local inventory (never committed) holding the real guest ID,
  host addresses, and credentials.

## 1. Host: NFS mounts and ID allocations

Mount the TrueNAS export on the host and add one `_netdev,nofail` entry per
used dataset. Pattern (repeat per dataset):

```text
<nas-host>:/mnt/NAS/<dataset>  /mnt/NAS/<dataset>  nfs  defaults,_netdev,nofail,nfsvers=4.2,noatime,nodiratime,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,nconnect=4  0  0
```

Then reload mounts and verify each dataset is present on the host.

The pivot idmap needs single-ID host allocations. Append to
`/etc/subuid` and `/etc/subgid` (adapt to the distribution's existing
format; the values below are the deployment contract):

```text
root:3000:1
root:3001:1
root:3002:1
```

## 2. Create the unprivileged guest

```bash
pct create <guest-id> local:vztmpl/debian-13-standard_13.1-2_amd64.tar.zst \
  --hostname filebrowser --cores 2 --memory 1024 --swap 512 \
  --rootfs local-lvm:8 \
  --net0 name=eth0,bridge=vmbr0,ip=dhcp \
  --unprivileged 1 --onboot 1 --start 1
```

Rules:

- Always `--unprivileged 1`. Never switch to privileged to fix permissions.
- Template root starts **locked** (no password). That is why console login
  fails until you set one (section 6). Day-to-day access is via `pct exec`.
- Attach the twelve dataset binds and the pivot idmap. The exact slot
  mapping, paths, and nine idmap lines are the `filebrowser_lxc_mounts` /
  `filebrowser_lxc_idmap` values in
  `ansible/roles/filebrowser_lxc/defaults/main.yml`; apply them with
  `pct set` and verify with `pct config <guest-id>`.

## 3. Install FileBrowser Quantum (native, pinned)

Use the community-scripts addon, pinned by SHA-256. Download it into the
guest, verify the hash, and only then run it:

```bash
# inside the guest, as root
sha256sum filebrowser-quantum.sh
# expected: 98025b1e13db15f574637812c6553f383a03f4fa8332b09fcc15261e28234c2c
printf '\ny\n\n' | bash filebrowser-quantum.sh
```

Answers: default port `8080`, confirm install (`y`), keep authentication
(NoAuth = No). The addon installs the binary and a `filebrowser` systemd
service and writes first-run admin credentials inside the guest
(mode `0600`). Treat those credentials as secret: rotate them (section 6),
enrol the result in the authorized secret store, then remove plaintext
copies.

Verify the result without printing secrets:

```bash
systemctl is-active filebrowser
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/health
/usr/local/bin/filebrowser version   # expected v2.1.0-stable line
```

## 4. Converge the desired state with Ansible

The role in `ansible/roles/filebrowser_lxc` renders the 12-source config,
installs the fail-closed mount guard and the systemd hardening drop-in, and
asserts the live state. It deliberately does not automate `pct create` or
the binary install.

Run it inside the guest with a local, untracked inventory:

```ini
# hosts.ini (untracked, local only)
[filebrowser_lxc]
localhost ansible_connection=local
```

```bash
cd ansible
ansible-playbook -i inventory/hosts.ini --syntax-check playbooks/filebrowser-lxc.yml
ansible-playbook -i inventory/hosts.ini --check --diff playbooks/filebrowser-lxc.yml
ansible-playbook -i inventory/hosts.ini playbooks/filebrowser-lxc.yml
ansible-playbook -i inventory/hosts.ini playbooks/filebrowser-lxc.yml  # second run: changed=0
```

Expected: syntax PASS; check `ok=7 changed=0`; converge twice
`ok=9 changed=0`. Check mode skips the service readback asserts by design.
Any `changed` on the second run is drift to investigate, not to ignore.

## 5. Access and first login

- URL: `http://<lan-host>:8080` (LAN only; no public exposure).
- Username: `admin`.
- Password: the rotated value from the guest credential file, enrolled in
  the secret store. The web UI login is the acceptance path; API or
  `/health` success alone is not browser acceptance.

Two different passwords exist and must not be confused:

| Access | Account | Where it lives |
|---|---|---|
| LXC console / system shell | `root` | Guest `/etc/shadow`; initially locked by template design |
| FileBrowser web UI | `admin` | Guest application DB, hash only |

## 6. Set or rotate passwords

System `root` (only from an already-root shell, e.g. `pct exec`):

```bash
pct exec <guest-id> -- passwd root
```

Web `admin` — must run as the service user with the service working
directory, otherwise the CLI silently writes a second database under
`$HOME` (double-DB trap):

```bash
pct exec <guest-id> -- runuser -u filebrowser -- sh -c \
  "cd /usr/local/community-scripts && /usr/local/bin/filebrowser -c fq-config.yaml user set admin"
```

Notes:

- The subcommand is singular: `user set`, not `users set`.
- The CLI prompts for the new password on stdin/TTY.
- Afterwards update the guest credential file and the secret store, then
  verify a real web login.

Scripting login against the API: Quantum does **not** accept a JSON body.
Use `POST /api/auth/login?username=<user>` with headers
`X-Password: <url-encoded password>` and `X-Secret: <secret-or-empty>`.
A JSON-body attempt returns 401 even with the correct password.

## 7. Daily operations

```bash
systemctl is-active filebrowser
systemctl restart filebrowser
journalctl -u filebrowser -n 50 --no-pager
/usr/local/sbin/fbq-mountguard.sh   # manual guard check, exit 0 = 12/12
```

The guard runs as `ExecStartPre`: at service start it verifies, per source,
that the expected host path is present, mounted read-write, and not the
guest rootfs. Failure blocks startup (fail-closed). It is a start-time
check only; it does not detect a stale NFS mount appearing later.

If the service refuses to start, fix the mount first (host NFS, then LXC
bind), re-run the guard to see the exact failing source, and only then
restart the service.

## 8. Backup, snapshots, restore

- **PBS guest backup:** keep the guest in the enabled daily `vzdump` job.
  Bind-mounted NAS data is not part of the guest backup. Before a manual
  backup, move any plaintext credential copies out of the guest; restore
  them afterwards from the secret store instead.
- **TrueNAS snapshots:** one recursive periodic task on the data pool
  (hourly schedule, 2-week retention in the verified deployment) covers all
  twelve datasets. Snapshots are point-in-time protection on the same pool,
  not an independent off-host backup; no replication target is configured.
  Single-file recovery uses the dataset `.zfs/snapshot/<snap>/...` path.
- **Isolated restore test:** restore to a temporary guest on a down link
  with binds removed, verify config/DB and that the guard fails closed,
  then destroy the temporary guest. Never restore over the production
  guest for a test.

## 9. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Console `Login incorrect` | Template `root` is locked | `pct exec <guest-id> -- passwd root`, then log in at tty1 |
| Web login 401 with the file password | DB password differs, or JSON-body login attempt | Rotate with `user set` (section 6); use header login for API |
| Service will not start | Guard found a missing/ro/wrong mount | Run guard manually; repair host NFS or LXC bind; restart |
| Write fails on one dataset only | TrueNAS ACL on that dataset root | Grant the service group on that root only, non-recursive; no `chmod 777` |
| Admin CLI changes seem ignored | Double-DB trap (ran as root / wrong cwd) | Re-run as `filebrowser` from `/usr/local/community-scripts` |
| Index grows large | `tmp/sql/index_all.db` tracks every file (~0.5 KB/file) | Normal; watch rootfs size, the app DB stays small |

## 10. Trial-only Compose (NextExplorer / FileX, NOT production)

The challengers were measured as official Docker images in disposable
guests and then destroyed; the production guest runs no Docker. If you need
to re-trial them, use disposable paths only — never bind production
datasets read-write into a trial:

```yaml
# nextexplorer (trial only, disposable bench path)
services:
  nextexplorer:
    image: nxzai/explorer:v4.0.1
    restart: unless-stopped
    ports: ["3000:3000"]
    environment:
      PUID: "3000"
      PGID: "3000"
      VOLUME_ROOT: /srv/bench
    volumes:
      - /srv/nx-config:/config
      - /srv/nx-cache:/cache
      - /srv/bench:/srv/bench
```

```yaml
# filex (trial only, disposable bench path)
services:
  filex:
    image: ghcr.io/brf-tech/filex:slim-v0.68.1
    restart: unless-stopped
    ports: ["5212:5212"]
    environment:
      FILEX_DEFAULT_STORAGE_DRIVER: local
      FILEX_DEFAULT_STORAGE_PATH: /srv/bench
    volumes:
      - /srv/filex-data:/data
      - /srv/bench:/srv/bench
```

Docker inside an unprivileged LXC needs `nesting=1,keyctl=1`. Trial editing
of these snippets is a new change: pinning, volumes, and the 12-volume/secondary-storage wiring were never
proven (see the comparison document).
