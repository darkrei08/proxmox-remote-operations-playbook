# Offline backup preparation: Proxmox, PBS, TrueNAS and restic

Status: **DESIGN + SYNTHETIC TESTS ONLY**. The synthetic restic pilot in
[tests/restic-pilot/run.sh](../../tests/restic-pilot/run.sh) ran `PASS`
(section 4). Every production step below is `NOT RUN`: no PVE, PBS or
TrueNAS configuration was backed up, exported or restored for this
preparation, and no repository was initialized on any host.

This document prepares the offline copies that
[backup-inventory.md](backup-inventory.md) found missing (PVE host
configuration, PBS configuration/keys, NAS configuration export) and the
independent destination it called for. It does not repeat that inventory
or [pbs-restore-drill.md](pbs-restore-drill.md); it adds the preparation
procedures and the restic decision those documents left open. Issues:
OPS-07 to OPS-11 (including #26 and #46).

## Verified baseline (read-only, 2026-12-10)

Read-only checks only; no file contents, keys or resolved storage/user
names were recorded. Host identifiers are placeholders.

| Item | Observed | Status |
|---|---|---|
| PVE version | `pve-manager/9.3.1` line | PASS (recorded) |
| `/var/lib/pve-cluster/config.db` | exists on the PVE host | PASS (recorded) |
| `sqlite3` CLI on the PVE host | present at the standard system path | PASS (recorded) |
| PBS version | `proxmox-backup-server 4.2.14-1`, running `4.2.14` | PASS (recorded) |
| PBS `/etc/proxmox-backup` file **names** | `acl.cfg`, `acme/` (directory), `authkey.key`, `authkey.pub`, `csrf.key`, `datastore.cfg`, `domains.cfg`, `proxy.key`, `proxy.pem`, `prune.cfg`, `token.shadow`, `token.shadow.lock`, `user.cfg` | PASS (names only; contents never read) |
| PBS client-side encryption key file | no file with an encryption-key name appears in the list above | PASS (absence by name; see section 2) |
| restic on this preparation host | `restic 0.20.0` | PASS (synthetic pilot only) |
| `sqlite3` CLI on this preparation host | absent, so the pilot ran its plain-files variant | PASS (recorded; the pilot states which variant it ran) |

## 1. Proxmox (PVE) configuration backup procedure

### Scope

One root-only staging bundle containing exactly:

- `/etc/pve` cluster configuration, captured as a consistent SQLite dump
  of `/var/lib/pve-cluster/config.db` (primary copy, see rationale below),
  including the logical storage, network (cluster-visible), firewall,
  datacenter and guest configurations stored in that database.
- Host network configuration not held in the cluster database:
  `/etc/network/interfaces` and `/etc/network/interfaces.d/`.
- Host firewall includes outside `/etc/pve`, if any are added later by an
  operator (none assumed).
- SSH server configuration: `/etc/ssh/sshd_config` and
  `/etc/ssh/sshd_config.d/`.
- Kernel tuning: `/etc/sysctl.d/` and `/etc/sysctl.conf` if present.
- Operator cron/systemd units: `/etc/cron.d/`, the root crontab export,
  and operator units/timers under `/etc/systemd/system/` (system-vendor
  units under `/lib/systemd/system/` are **excluded**: they are restored
  by reinstalling the same packages).
- Package inventory: `pveversion --verbose` output and a sorted
  installed-package list, so a reinstall can match the package set.
- A manifest: file list plus `sha256sum` of every staged file, generated
  before encryption.

Excluded by design: guest disks, PBS datastore content, `/var/lib`
service state, logs, and any file whose only copy belongs in a password
manager (section 1, secret handling).

### Consistency rationale

`/etc/pve` is a FUSE view (`pmxcfs`) over `/var/lib/pve-cluster/config.db`
on the PVE host; Proxmox documentation and tooling treat the database as
the cluster configuration store
(<https://pve.proxmox.com/pve-docs/latest/pve-admin-guide.html>). Each
read from `/etc/pve` is materialized from the live database, so a plain
recursive copy of `/etc/pve` can straddle multiple commits, and a raw
byte copy of the live `config.db` file can capture a torn, mid-write
database. SQLite's online `.backup` command instead produces a
transactionally consistent copy of a hot database without stopping the
service. That is why the scope above takes `/etc/pve` **through**
`sqlite3 ... .backup` and verifies the result with `PRAGMA
integrity_check`, rather than copying either the FUSE tree or the live
file directly.

### Proposed commands (NOT RUN; gate P1)

Run as root on the PVE host, staging outside `/etc/pve` and outside any
guest filesystem:

```bash
install -d -m 700 /root/backup-prep/staging
sqlite3 /var/lib/pve-cluster/config.db \
  ".backup /root/backup-prep/staging/config.db"
sqlite3 /root/backup-prep/staging/config.db "PRAGMA integrity_check;"
cp -a /etc/network/interfaces /etc/network/interfaces.d \
      /etc/ssh/sshd_config /etc/ssh/sshd_config.d \
      /etc/sysctl.conf /etc/sysctl.d /root/backup-prep/staging/ 2>/dev/null || true
install -d -m 700 /root/backup-prep/staging/systemd-operator
cp -a /etc/cron.d /root/backup-prep/staging/ 2>/dev/null || true
crontab -l > /root/backup-prep/staging/root.crontab 2>/dev/null || true
cp -a /etc/systemd/system/. /root/backup-prep/staging/systemd-operator/ \
  2>/dev/null || true
pveversion --verbose > /root/backup-prep/staging/pveversion.txt
dpkg-query -W -f='${Package}\t${Version}\n' | sort -u \
  > /root/backup-prep/staging/packages.tsv
(cd /root/backup-prep/staging && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
```

The `cp` lines are a design sketch: at execution time the operator lists
`systemd-operator/` first and stages only operator-added units, never the
vendor tree. This preparation ran none of these commands on the host.

### Transport to an independent destination (BLOCKED)

The finished bundle (or a restic repository holding it, section 4) must
go to a destination **independent of the PVE node and of the NAS VM** -
a second failure domain, encrypted in transit and at rest. That
destination is **BLOCKED per OPS-05**: no independent destination has
been decided or approved yet, so there is nowhere approved to send this
bundle. Staging it only on the PVE host would recreate the single-node
failure recorded in [backup-inventory.md](backup-inventory.md). Do not
substitute the existing PBS datastore or the NFS dump storage: both live
behind the same node and pool.

### Restore outline on a reinstall (NOT RUN; gate P4)

1. Reinstall the same PVE major version on replacement hardware and
   apply security updates; match the package inventory.
2. Stop the cluster filesystem service, place the dumped `config.db`
   at `/var/lib/pve-cluster/config.db` with root ownership, verify
   `PRAGMA integrity_check` again, and restart the service. (Cluster
   membership/corosync state beyond a single node is `NOT VERIFIED`
   for this deployment and is out of scope until a second node exists.)
3. Restore `/etc/network/interfaces`, sshd and sysctl files, operator
   cron/systemd units; reload `systemd` and restart only the affected
   services.
4. Re-join or re-create storage definitions from the restored database,
   then verify with read-only status commands before starting guests.
5. Record elapsed time and any mismatch against the manifest hashes.

### Secret handling

The bundle encryption password and any SSH/PBS private keys needed for
recovery are stored in the operator's password manager **plus one sealed
offline copy**, never beside this repository and never beside the backup
destination itself (a password stored with its ciphertext protects
nothing). The repository records only that the copies exist and where
the password-manager entry lives, by name.

## 2. PBS configuration recovery

### Scope

The PBS container root filesystem holds its configuration under
`/etc/proxmox-backup`. By name (contents never read in this preparation;
section baseline lists them): `acl.cfg`, `authkey.key`, `authkey.pub`,
`csrf.key`, `datastore.cfg`, `domains.cfg`, `proxy.key`, `proxy.pem`,
`prune.cfg`, `token.shadow`, `user.cfg`, and the `acme/` directory.

Supported read-only dumps for the logical configuration (run inside the
PBS container; outputs go to the same encrypted staging bundle as
section 1, never into this repository):

```bash
proxmox-backup-manager datastore list
proxmox-backup-manager user list
proxmox-backup-manager acl list
proxmox-backup-manager prune-job list
proxmox-backup-manager verify-job list
proxmox-backup-manager notification matcher list
```

These are proposed commands for gate P2; this preparation verified only
that the first three subcommands exist and answer read-only syntax
checks on PBS 4.2.14, and recorded no resolved names in this document.

### Client-side encryption status procedure

Procedure (gate P2, existence-only):

1. List `/etc/proxmox-backup` file **names** and look for an
   encryption-key file name. The 2026-12-10 name list contains none.
2. Check the PVE-side storage definition for an `--encryption-key`
   option (presence only, never the key-file path value or content).

Status: **NOT VERIFIED** beyond step 1. A `proxmox-backup-manager
encryption-key list` command was tested read-only and does **not** exist
in PBS 4.2.14 (the manager reports no such command), so no key-list
command is proposed until a future version provides one; do not invent
one. The earlier inventory likewise recorded no client-side encryption
on the PVE storage. Enabling client-side encryption is a separate
decision with its own gate - it changes what a restore needs (the client
key) and is not part of this preparation.

### Recovery outline (NOT RUN; gate P5)

1. Reinstall PBS at the same major/minor version in a fresh container
   or VM on the recovered PVE node.
2. Restore `/etc/proxmox-backup` configs and keys from the encrypted
   bundle; regenerate TLS material only if the originals are lost, and
   re-issue client trust if regenerated.
3. Re-add each datastore with `proxmox-backup-manager datastore create`,
   pointing at the surviving datastore directory; confirm with
   `datastore list` before running any prune/GC job.
4. Restore users/ACLs from the dumps where the manager supports them
   (`user`/`acl` commands), then run the verification design in
   [pbs-restore-drill.md](pbs-restore-drill.md) under its own gates
   before trusting any snapshot.

## 3. TrueNAS configuration export procedure

Status: **NOT VERIFIED** for this deployment. The NAS version inside the
NAS VM was not accessed for this preparation and must not be accessed
without a separate authorization; the steps below are the generic
native procedure only.

Native procedure (gate P3, at execution time):

1. In the TrueNAS web UI, open the system settings / general section
   and use the native **Save Config** export.
2. Select the encrypted export option and set an export password held
   in the password manager (never in this repository).
3. Keep the secret-seed inclusion option **selected** for the offline
   recovery copy: without it, configurations that depend on the machine
   secret seed (for example saved encryption material) cannot be fully
   restored onto replacement media. Store the downloaded file only in
   the encrypted staging bundle.
4. Verify by file size and hash in the manifest, not by opening the
   export in this repository.

What it includes and excludes:

- Included: the system configuration database - network, users/groups,
  services, shares, scheduled tasks definitions, and (only when the
  secret seed is included) the secret seed needed to decrypt
  seed-protected settings.
- Excluded: all dataset **data**. A config export is not a backup of
  pool contents, snapshots or replication data; the PBS datastore and
  guest data still need the volume-level backups in
  [backup-inventory.md](backup-inventory.md).

Official documentation root: <https://www.truenas.com/docs/scale/>.
Exact menu labels vary by version; resolving them is part of gate P3.

## 4. restic decision

Research basis: restic documentation
(<https://restic.readthedocs.io/en/stable/>, forget/prune and check
pages linked there), rest-server
(<https://github.com/restic/rest-server>), and the Backrest upstream
repository (<https://github.com/garethgeorge/backrest>, image also on
Docker Hub). Local binary facts: `restic help`/`forget --help`/`check
--help`/`init --help` on restic 0.20.0 (global `--password-file` and
`--password-command` options, `forget --keep-daily/--keep-weekly/
--keep-monthly` with optional `--prune`, `check` with `--read-data`).

### Native restic + systemd vs Backrest wrapper

| Criterion | Native restic + systemd timer | Backrest wrapper |
|---|---|---|
| Moving parts | binary + unit files only | + web UI service, its config volume, first-run auth |
| License | BSD-2-Clause (restic) | GPL-3.0 (verified in upstream `LICENSE`) |
| Scheduling | systemd timer, operator-owned | built-in scheduler/UI |
| Failure surface | small; scriptable and auditable | extra HTTP auth surface on loopback |
| Repo passwords | `--password-file` (root `0600`) or `--password-command` | stored/referenced in Backrest config volume |
| Exit cost | none; repos are plain restic | none for repos; config volume must be backed up |

**Recommendation: native restic + systemd first.** It is the simplest
design that satisfies the retention and encryption requirements, and the
synthetic pilot below already proves the core loop. The prepared
Backrest stack in [stacks/backrest](../../stacks/backrest/README.md) is
the fallback if the operator later wants a UI; deploying it needs its
own approval and backup of its config volume (see that README). Backrest
upstream facts (verified 2026-12-10): image
`ghcr.io/garethgeorge/backrest`, pinned here as
`v1.15.0@sha256:1622d039cb77c35146409b6e3aa5f0455d7055eaeb24f35db8b1b8af4368c1db`;
GPL-3.0; first-run username/password setup; no Docker socket needed for
plain file backups (the socket is only for optional Docker lifecycle
hooks); unauthenticated `GET /readyz` exists for healthchecks.

### Transport comparison

| Transport | Notes | Verdict |
|---|---|---|
| Local repository path | simplest; only as good as the disk it is on | use only on the independent destination's machine/path |
| SFTP direct (`sftp:`) | restic-native, SSH keys, no extra server; restrict the key with a forced command to the repo dir | **recommended default** once OPS-05 names the destination |
| rest-server (`rest:`) | `--append-only` mode verified upstream: clients can create but not delete/modify existing data; adds a server, TLS and `.htpasswd` management, plain HTTP by default | comparison only; adopt only if append-only against a compromised client is required |
| rclone (`rclone:`) | many backends, but another config/credential surface | not needed while SFTP suffices |
| Garage (S3) | an S3 store solely for this backup | **rejected while there is no S3 need**; revisit only if another workload needs S3 |

### Retention proposal

Aligned with the existing PBS policy
([backup-inventory.md](backup-inventory.md)):

```bash
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
restic check            # structural check on the same schedule
restic check --read-data  # full data read monthly, or after any doubt
```

`forget` without `--prune` only drops snapshot references; `--prune`
reclaims the data. Never run `forget`/`prune` against the only copy
until a restore from a retained snapshot has been tested (gate R2).

### Synthetic pilot results (PASS)

[tests/restic-pilot/run.sh](../../tests/restic-pilot/run.sh) creates
everything under one `mktemp` directory and removes it: source files,
a local encrypted repo initialized with a password file inside the temp
dir, a first backup, one modified file plus one added file, an
incremental backup, `restic check`, a restore to a second temp dir, a
`sha256sum` comparison of every file, a wrong-password restore attempt,
and a plaintext-marker scan across the repository. It refuses any
argument, never writes outside its temp dir, and exits 2 with `NOT RUN`
if restic is absent (it installs nothing).

Run on 2026-12-10 with restic 0.20.0 on the preparation host, in its
plain-files variant (`sqlite3` CLI absent there; had it been present,
the pilot creates a small SQLite database in the source instead - the
script prints which variant ran):

- snapshots: exactly 2 after the incremental backup
- `restic check`: PASS
- restore compare: `sha256sum` matched for every source file
- wrong password: restore failed as required
- plaintext marker: absent from every file in the repository
- overall: `PASS restic-pilot`

This proves the restic mechanics only. It says nothing about SFTP,
append-only servers, Windows, or performance at host scale.

## 5. Approval gates and NOT RUN list

Each gate is a separate explicit approval; approval for one step does
not carry to the next.

| Gate | Production step | Covers |
|---|---|---|
| P1 | Stage the PVE config bundle | Section 1 proposed commands on the PVE host, staging only |
| P2 | Stage PBS config dumps + encryption-status check | Section 2 name list and manager list dumps, outputs into the encrypted bundle |
| P3 | TrueNAS config export | Section 3 native encrypted export, including any first access to the NAS VM UI |
| P4 | Restore PVE config onto a reinstall | Section 1 restore outline |
| P5 | Restore PBS config/keys | Section 2 recovery outline |
| R1 | Create the first production restic repository | After OPS-05 names the independent destination; init + first backup of the staged bundles |
| R2 | Retention enforcement | First `forget --prune` run, only after a tested restore at gate R3 |
| R3 | Restore test | Restoring a production snapshot to a scratch location and hash-comparing |
| B1 | Deploy the Backrest stack | [stacks/backrest](../../stacks/backrest/README.md) compose, its volumes and loopback port |

NOT RUN for this preparation:

- Any staging command on the PVE host (section 1), any `sqlite3` dump of
  the live cluster database, and any copy of `/etc/pve`.
- Any PBS config dump beyond read-only existence/version/name queries,
  any client-side encryption change, and any PBS restore.
- Any access to the NAS VM, any TrueNAS config export, and any statement
  about the NAS version.
- Any production `restic init`/`backup`/`forget`/`prune`, any SFTP or
  rest-server setup, and any Garage/rclone remote.
- Starting (or deploying) the Backrest container; only
  `docker compose config` was validated (section 4/Backrest README).
- Any network write, package installation, or change outside the
  isolated preparation worktree.

NOT VERIFIED:

- TrueNAS version and exact Save Config menu labels (section 3).
- Any PBS key-list command (none exists in 4.2.14; tested read-only).
- Single-node cluster restore details beyond the outline (section 1).
- restic behaviour over SFTP/rest-server and at production scale; only
  the local synthetic pilot ran.
- The OPS-05 independent destination: transport encryption to it cannot
  be designed further until it is named.
