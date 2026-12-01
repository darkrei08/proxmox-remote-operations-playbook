# Proxmox Backup Server verification on PVE 9.3

Status: documentation only. This mapping does not contact a Proxmox host, install PBS, create a datastore or storage, schedule backups, configure exclusions, or run a test backup.

- Local issue: <https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/3>
- Source issue: <https://github.com/darkrei08/pi-herdr-orchestration/issues/63> (CLOSED)
- Scope: preserve the historical official-script version-gate rejection and the read-only evidence recorded by the source issue. The source ticket was later closed after a separately authorized installation; that installation is not reproduced, imported, or treated as verified here.

## Safety rule

No bypass and no live install is authorized by this document. Do not connect to, inspect, mutate, or validate a Proxmox host from this mapping. Do not edit the official version check, substitute a manual LXC, add an unofficial repository, or infer consent from silence. Any future install requires explicit authorization and a fresh read of the official script.

All host, guest, storage, and path values below are placeholders. Commands are illustrative gates and were not executed for this mapping.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `<pve-node>` | Proxmox VE node hostname |
| `<pbs-ctid>` | Planned PBS container ID |
| `<pbs-host>` | PBS UI hostname or address |
| `<nas-host>` | NFS server hostname |
| `<pbs-dataset>` | NFS dataset intended for PBS |
| `<pbs-mount>` | NFS mount point on the PVE node |
| `<pbs-datastore>` | PBS datastore name |
| `<pbs-storage>` | PVE storage ID for PBS |
| `<docker-store-path>` | Large Docker data path inside a guest |
| `<image-cache-path>` | Local image-cache path inside a guest |
| `<test-vmid>` | Disposable test guest ID |

## Historical official script constraint

The source issue recorded the following state before any installation:

- Community Scripts page: <https://community-scripts.org/scripts/proxmox-backup-server>
- Script: `ct/proxmox-backup-server.sh` from `community-scripts/ProxmoxVE`, pinned at `5515363c`.
- `pve_check()` in `core/core.func` accepted PVE 9.0 through 9.2 only and rejected `9.3` with:
  - `This version of Proxmox VE is not yet supported.`
  - `Supported: Proxmox VE version 9.0 – 9.2`
- Result: PBS could not be installed on the PVE 9.3 node with the official script. No datastore, PBS storage, backup schedule, exclusion set, or test backup existed.
- Decision: no bypass was applied. The version check was not edited, and no manual LXC or unofficial package path was substituted.

Refresh 2026-12-01: PVE 9.3 released 2026-11-25, current download 9.3-1, no 9.4 found. Pin 5515363c and 9.0-9.2 gate remain historical. No live install authorized, rows stay NOT RUN.

## Read-only verification that passed

These checks were read-only. They are recorded from the source issue, not re-run for this mapping.

| Check | Observed result | Status |
|---|---|---|
| Node version | `pveversion` reported `pve-manager/9.3.1`; kernel in the `7.0.x-pve` series | PASS |
| Planned PBS container | `pct status <pbs-ctid>` returned `absent` | PASS |
| PBS package availability | `apt-cache policy proxmox-backup-server` returned `Installed: (none)` and `Candidate: (none)` | PASS |
| PBS storage | `pvesm status` showed no PBS storage | PASS |
| NFS dataset | `<pbs-dataset>` had a configured quota; its export was restricted to the PVE node with `maproot root/root`; a separate cache dataset and export remained unchanged | PASS |
| NFS mount | `<pbs-mount>` was an NFSv4.2 `rw` mount from `<nas-host>`; the write test returned `WRITE_TEST=PASS` | PASS |
| APT state | Cleanup and full upgrade completed with no warnings; the node rebooted on the new kernel and no reboot flag remained | PASS |

## Steps NOT RUN for this mapping

| Step | State | Reason |
|---|---|---|
| Official-script PBS install | NOT RUN | Version gate rejected PVE 9.3 and no install was authorized |
| PBS datastore creation | NOT RUN | Requires a running PBS instance |
| PVE PBS storage | NOT RUN | Requires a PBS datastore |
| Backup schedule | NOT RUN | Requires active PBS storage |
| Backup exclusions | NOT RUN | Requires a backup job |
| Test backup | NOT RUN | Requires storage and visible exclusions |
| Full restore test | NOT RUN | Outside the source verification boundary |
| Scheduled guest backups | NOT RUN | No schedule existed |

The source issue's later authorized installation is not evidence for any row above.

## Planned backup exclusions

These rules were planned, not applied:

- Exclude the whole guest when per-storage exclusion is unavailable.
- Exclude guests with large local container or image stores, for example a Docker-heavy LXC with `<docker-store-path>`, an image-store LXC with `<image-cache-path>`, and a VM with passthrough disks.
- For a guest with both configuration data and a large cache path, back up configuration and root filesystem only and exclude `<image-cache-path>`.
- Confirm that every exclusion is visible in the backup job before running a test backup.

## Documented future gates

This sequence is documentation, not an authorization to execute it.

1. Re-read the official Community Scripts page and its `pve_check()`. Require official support for the installed PVE version. If PVE 9.3 is still unsupported, stop.
2. Run read-only preflight checks: `pvesh get /cluster/nextid`, `pvesm status`, and `pveam list local`. Confirm `<pbs-ctid>` is unused and no PBS storage exists.
3. Obtain explicit authorization for installation. Use only the official pinned script and preserve its log. Expected state: CT `<pbs-ctid>` running, `proxmox-backup-manager` present, and the UI reachable at `https://<pbs-host>:8007`.
4. If installation fails, stop and preserve the log. Destroy CT `<pbs-ctid>` only with separate explicit authorization, then verify the result with `pct list`.
5. Create datastore `<pbs-datastore>` under `<pbs-mount>/<pbs-datastore>`, add PVE PBS storage `<pbs-storage>`, and verify that the storage is active.
6. Schedule a daily 02:00 snapshot job with `zstd`, `keep-daily=7`, `keep-weekly=4`, and `keep-monthly=6`.
7. Apply the exclusions and verify that they are visible in the job.
8. Run one test backup after the storage and exclusions are visible:

   ```bash
   vzdump <test-vmid> --storage <pbs-storage> --mode snapshot --compress zstd
   ```

   Require exit code `0`, `TASK OK`, and a visible snapshot.
9. Run a restore test before calling PBS verified end-to-end. This gate was not run.

## Unverified claims

- No command in this document was executed against a Proxmox host for this mapping.
- The source issue's read-only evidence was not re-run; it is recorded, not re-verified.
- The source ticket's later installation and its results were not reproduced here.
- Full restore and scheduled guest backups were not run.
- The official script and its version gate are historical. Re-read both before any future install.
