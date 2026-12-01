# PVE RAM and retention plan

Status: planning only. This document records read-only measurements and source
review. It is not a cleanup runbook, a resize plan, or an authorization to change
the host.

> **HARD GATE:** nothing here authorizes cleanup, resize, prune, snapshot
> removal, script execution, package installation, or service change. A
> separate approved work unit with a verified backup, explicit exclusions, a
> recorded baseline, and a rollback path is required before any mutation.

The plan applies to the operator-designated Proxmox VE host and its
memory-constrained LXC workload. Host addresses, guest IDs, storage volume
names, and operator-specific paths are replaced with placeholders.

## Provenance

| Item | Value |
|---|---|
| Local issue | [#5](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/5) |
| Source issue | [#137](https://github.com/darkrei08/pi-herdr-orchestration/issues/137) |
| Source state at retrieval | `CLOSED` at `2026-11-29T18:32:55Z`; the local issue body still labels it `OPEN` and is stale |
| Planning findings | [#137 comment 7259533993](https://github.com/darkrei08/pi-herdr-orchestration/issues/137#issuecomment-7259533993) |
| Measurement date | `2026-11-29`, read-only SSH; not re-executed for this document |
| Document retrieval date | `2026-11-29` |
| Redaction | Placeholders only. No private hostname, private IPv4 address, credential, guest ID, volume name, or operator-specific path is copied |

The source issue carried the original acceptance criteria, including a
PASS/BLOCKED/NOT RUN matrix with exact commands and exit codes. The source
findings recorded values and verdicts but not per-command exit codes. That gap
is preserved below as `NOT VERIFIED`; it is not reconstructed.

## Status vocabulary

| Status | Meaning |
|---|---|
| `PASS` | A recorded read-only observation or source inspection supports the claim |
| `BLOCKED` | The action is explicitly gated by a separate approval and backup |
| `NOT RUN` | The command or change was not executed in this work unit |
| `NOT VERIFIED` | Source evidence is absent, incomplete, or conflicting |
| `DO NOT RUN` | Source review shows the action is unsafe for the described target |

## Measurement snapshot

### Host

| Metric | Recorded value |
|---|---|
| Memory total | `62Gi` |
| Memory used | `51Gi` |
| Memory free | `1.5Gi` |
| Buff/cache | `11Gi` |
| Swap used | `15Gi` of `16Gi` |
| Load average | `4.39 5.17 5.11` |

The values are rounded by `free -h` and do not sum exactly. They still show
full swap and little immediately free memory.

### Largest configured and observed consumers

| Workload | Configured memory | Observed RSS | Note |
|---|---:|---:|---|
| Storage VM `<VM_STORAGE_ID>` | `-m 24000` | ~`21 GB` | Largest RSS consumer |
| Windows VM `<VM_WINDOWS_ID>` | `-m 8192` | ~`8.3 GB` | Separate guest |
| Nested Windows QEMU inside `<CT_ID>` | `-m 8G` | ~`6.5 GB` | Runs inside the container |
| Pi and BrowserOS processes | Not recorded | ~`300-900 MB` each | Several processes |

Configured maxima alone total `72,896 MB` (`24,000 + 8,192 + 8,192 + 32,512`)
before Pi/BrowserOS and host services, against a `62Gi` host (~`63,488 MiB`).
That is consistent with memory overcommitment, but it is a hypothesis: balloon state,
per-guest reclaim, and host memory composition were not recorded.

RSS values overlap with shared pages and page cache. They must not be summed
and presented as host memory usage.

### Container configuration and accounting

| Metric | Recorded value |
|---|---|
| vCPU | `16` |
| Configured memory | `32512 MB` (`31.75 GiB`) |
| Configured swap | `16256 MB` |
| Root filesystem | `187G` on the thin-pool storage |
| `MemTotal` inside the container | `33292288 kB` |
| `MemAvailable` inside the container | ~`13 GB` |
| `SwapFree` inside the container | ~`6.5 GB` of `16 GB` |
| Cgroup `memory.current` | `29257375744` bytes (~`27.2 GiB`) |

`memory.current` is cgroup accounting, not a clean breakdown. Anonymous,
file-backed, shmem, socket, and kernel memory were not separated in the source
evidence.

### tmpfs, root filesystem, and retained artifacts

| Location | Backing | Size | Used | Observation |
|---|---|---:|---:|---|
| `/tmp` in `<CT_ID>` | tmpfs | `32G` | ~`1.7G` | RAM-backed filesystem |
| `<TMPFS_DIR_A>` | tmpfs | Not recorded | `786M` | Retained verification directory |
| `<TMPFS_DIR_B>` | tmpfs | Not recorded | `602M` | Retained verification directory |
| `<EXT4_TMPDIR>` | ext4 root filesystem | Not recorded | Example file `12,958` bytes | Retained tool output, not process RAM |
| `/` in `<CT_ID>` | ext4 on a thin LV | `184G` | `131G` (`74%`) | `47G` reported free |
| `/root` | ext4 | Not recorded | `53G` | Top-level usage |
| `/var` | ext4 | Not recorded | `46G` | Top-level usage |
| `/opt` | ext4 | Not recorded | `15G` | Top-level usage |
| `/home` | ext4 | Not recorded | `12G` | Top-level usage |
| `/usr` | ext4 | Not recorded | `5.1G` | Top-level usage |
| Home cache | ext4 | Not recorded | `2.3G` | Contains the relocated temporary directory |

The phrase "files remain in memory" is ambiguous. The cited example artifact is
on the ext4 root filesystem because `TMPDIR` was deliberately relocated away
from the `32 GiB` tmpfs after an earlier tmpfs exhaustion incident. It is
retained tool output, not process RAM. Deleting it frees filesystem blocks, not
anonymous memory, and may return thin-pool blocks only after discard and
metadata handling. Moving more data into `/tmp` would increase RAM pressure.

### Docker inventory

| Item | Total | Reported reclaimable | Note |
|---|---:|---:|---|
| Images | `36.64 GB` | `8.527 GB` | Docker's own estimate |
| Local volumes | `7.433 GB` | `4.356 GB` | Active-volume references not resolved |
| Build cache | Not recorded | `98.91 MB` | Almost entirely reclaimable per Docker |
| `/var/lib/docker` | `46G` on disk | Not recorded | `du` observation |
| Arithmetic sum of reported reclaimable | - | ~`12.98 GB` | `8.527 + 4.356 + 0.09891` |

The combined figure is arithmetic on Docker's decimal units. `/var/lib/docker`
is a binary-unit `du` observation, so the two must not be compared directly
without normalizing units. The remainder between `46G` and the listed totals is
not explained by the source evidence.

Docker's `Reclaimable` column is an upper bound from Docker's perspective, not
proof that removal is safe. It does not prove that a volume is unused, that a
named volume holds no registered data, or that an image is not needed for a
rollback.

### Thin-pool inventory

| Metric | Recorded value |
|---|---|
| Used | `629427338949` bytes (~`586 GiB`) |
| Total | `876395626496` bytes (~`816 GiB`) |
| Used percentage | `71.82%` |
| Free, by subtraction | `246968287547` bytes (~`230 GiB`) |
| Snapshot LVs | Two: `<SNAPSHOT_VM_A>` nominal `175G`, `<SNAPSHOT_VM_B>` nominal `16G` |

The subtraction is inventory arithmetic, not a reclaim forecast. Thin snapshot
LV sizes are nominal and shared extents mean they cannot be summed as
reclaimable space. Actual exclusive usage and thin-pool metadata consumption
were not recorded, so a safe reclaim estimate is `NOT VERIFIED`.

No snapshot, LV, or thin-pool deletion is authorized.

## Memory semantics

| Layer | What it is | Where it is counted | Reclaim behavior |
|---|---|---|---|
| Process RAM | Anonymous pages, stacks, heap, QEMU guest RAM | RSS and cgroup `anon` | Freed when the process exits, is resized, or is ballooned; not freed by deleting files |
| tmpfs | Files stored in RAM through the page cache/shmem | `df` for the mount, `free` buff/cache, cgroup `shmem` | Freed only by deleting/truncating files or swapping pages out; writing increases pressure |
| Page cache and buffers | File-backed cache of disk reads and writes | Host `buff/cache` | Reclaimed automatically under pressure; dirty pages need writeback first |
| ext4 retained artifacts | Ordinary files on the root filesystem or thin LV | `df`/`du`, not process RSS | Deleting frees filesystem blocks; thin-pool space may return after discard |
| Thin pool | Block allocation for VM/CT disks and snapshots | `lvs`/`vgs` | Reclaimed only by deleting or trimming the owning blocks; snapshots can share extents |
| Swap | Anonymous pages moved to a swap device | `free` swap row | A pressure symptom, not a file-cleanup target; backing device not recorded |

`buff/cache` is not a free-memory reserve. It overlaps with tmpfs/shmem and
contains pages that may need writeback. A host showing `11Gi` buff/cache while
swap is full is under pressure, not holding `11Gi` of immediately usable RAM.

## Retention classes

These classes are adopted from the orchestrator retention model. The default
for an unclassified path is evidence: do not delete.

| Class | Includes | Deletion gate |
|---|---|---|
| Disposable | Scratch output, one-off verification directories, temporary build logs, caches with no citation | Owner death must be proven: the owning process/session/worktree is gone, no open file handles remain, the path is not cited by an active issue/PR, and explicit cleanup approval is recorded |
| Evidence | Command output, logs, and measurements cited by an issue, PR, decision record, or investigation | Retained while cited. Deletion requires the citation to be closed or replaced and explicit owner approval |
| Registered | Git worktrees, named data volumes, snapshot/reference artifacts, and anything listed in an inventory | Worktrees require clean and pushed-or-merged proof. Data artifacts require an owner decision, a verified backup, and a restore check |
| Unclassified | Anything not yet classified | Treat as evidence and retain |

Age is a review trigger, not an authorization. No age threshold is defined
because the source evidence does not establish one.

Before a future cleanup, record for every candidate: placeholder path, class,
owner, owning session/process, creation time, age, size, citation/issue
reference, last access, open-handle check, backup reference, approval, and
rollback step. Wildcard deletion and automatic age-based deletion are excluded.

## Reclaim rules

### Docker

- Exclude volumes attached to any container, running or stopped.
- Exclude images that back any container, including stopped containers.
- Exclude named volumes holding registered data.
- Exclude build cache while a build is active.
- Resolve references with `docker ps -a`, `docker volume inspect`, and image
  history before trusting the `Reclaimable` value.
- Require a recorded snapshot or verified backup of any volume that contains
  data, not just cache.
- `docker prune` is not authorized by this document.

### Thin pool

- Exclude every snapshot referenced by a backup or rollback plan.
- Exclude VM/CT disks, base volumes, and registered data.
- Treat nominal snapshot sizes as virtual, not exclusive.
- Require an inventory of snapshot dependencies and exclusive usage before any
  estimate.
- Snapshot removal and LV removal are not authorized by this document.

### Externalizing data

Moving large disposable data to the existing network storage mount is a
planning option only. It is not implemented here and must not change active
code, sessions, or service behavior. Any move requires the same owner, backup,
and approval gates.

## Candidate scripts and installers

Source was inspected from the raw upstream files, not executed. Several scripts
source a remote telemetry function from the Community Scripts core and call
`init_tool_telemetry`. The payload and network behavior of that telemetry were
not audited, so it is `NOT VERIFIED`. This applies to all five Community Scripts
entries below.

Refresh 2026-12-01: Community Scripts latest indexed release 2026-11-27, Proxmox VE 9.3 released 2026-11-25. Source rows below unchanged, all mutations stay BLOCKED.

| Candidate | Observed source behavior | Safety boundary |
|---|---|---|
| [`clean-lxcs.sh`](https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/clean-lxcs.sh) | Iterates all LXCs, starts stopped non-template containers, deletes files under `/var/cache`, `/var/log`, and `/tmp` on Debian-family guests, runs `apt -y --purge autoremove`, `apt -y autoclean`, `apt update`, then shuts the container down again. Alpine and Red Hat branches differ | `DO NOT RUN` on `<CT_ID>` or any guest with retained evidence, active logs, or service state. Deletes tmpfs and ext4 data, can remove packages, and perturbs container lifecycle |
| [`clean-orphaned-lvm.sh`](https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/clean-orphaned-lvm.sh) | Excludes `data`, `root`, `swap`, `osd-block-*`, thin-pool segment types, and LVs referenced by any node's LXC/QEMU config; then asks `[y/N]` and runs `lvremove -f` | Inventory only. Deletion is `BLOCKED`. The orphan heuristic derives IDs from LV names and is not proof of safety |
| [`kernel-clean.sh`](https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/kernel-clean.sh) | Host-only. Detects the running kernel with `uname -r`, lists installed versioned `proxmox-kernel-*` packages, asks interactively, then runs `apt-get purge -y`, `apt-get autoremove -y`, and `update-grub` | Host-only, boot-affecting package removal. `BLOCKED`; not a container cleanup |
| [`post-pve-install.sh`](https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/post-pve-install.sh) | Requires `pveversion`; supports PVE `8.0-8.9.x` and `9.0-9.3.x`; changes apt repositories and nag settings, reinstalls UI packages, offers HA/Corosync changes, runs `apt update` plus `apt -y dist-upgrade`, and can reboot | Config-changing post-install helper, not an optimization action and not a full Proxmox installer. `BLOCKED` |
| [`storage-share-helper.sh`](https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/storage-share-helper.sh) | Installs packages, runs `pvesm add/remove`, `pct set -mp`, and `pct set -delete mpX`; can enable Samba or NFS services | Storage and service configuration change. `BLOCKED`. Underlying data is not deleted by the helper, but the configuration change is still out of gate |
| [ProxMenux installer](https://proxmenux.com/en/docs/installation/) | Documents PVE `8.x` or later, root, and host Internet access; downloads and executes a remote installer; installs a script tree, a `menu` launcher, and an auto-installed Monitor service with a dashboard on TCP `8008` | Installation is `NOT AUTHORIZED`. It is a separate management tool, changes host services, and adds a listening dashboard |
| [ProxMenux introduction](https://proxmenux.com/en/docs/introduction/) | Documents the Monitor web dashboard on TCP `8008` and a service that starts on boot | Docs `PASS`; whether the port is reachable beyond localhost and the current firewall state are `NOT VERIFIED` |
| [Community Scripts post-install page](https://community-scripts.org/scripts/post-pve-install) | Rendered page showed conflicting version snippets | `NOT VERIFIED`. The raw GitHub source is fresher and is the basis for the version claim above |

### Installer distinction

The official [Proxmox VE ISO download](https://proxmox.com/en/downloads/proxmox-virtual-environment/iso)
and [installation guide](https://proxmox.com/en/products/proxmox-virtual-environment/get-started)
describe the ISO installation path. `post-pve-install.sh` is a post-install
helper, not a full Proxmox installer. This distinction is `PASS`.

## Read-only baseline command sheet

These commands were **not run** for this document. They are the safe baseline a
future approved work unit should record before proposing a change. They do not
mutate state.

```bash
free -h
cat /proc/loadavg
cat /proc/meminfo
cat /proc/pressure/memory

pct config <CT_ID>
qm config <VM_STORAGE_ID>
qm config <VM_WINDOWS_ID>

pct exec <CT_ID> -- sh -c 'free -h; cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.stat'
pct exec <CT_ID> -- findmnt -T /tmp
pct exec <CT_ID> -- findmnt -T <EXT4_TMPDIR>
pct exec <CT_ID> -- df -h /
pct exec <CT_ID> -- du -x -d1 / 2>/dev/null | sort -h

pct exec <CT_ID> -- docker system df
pct exec <CT_ID> -- docker ps -a
pct exec <CT_ID> -- docker volume ls
pct exec <CT_ID> -- docker image ls

lvs -o lv_name,vg_name,lv_size,seg_type,data_percent,metadata_percent
vgs -o vg_name,vg_size,vg_free
pvesm status
```

Each future baseline must record the exact command, exit code, timestamp, and
output. The source evidence did not include exit codes.

## Verification matrix

| Claim or action | Evidence | Status |
|---|---|---|
| Host RAM, swap, and load snapshot | Recorded `free -h` and load average, `2026-11-29` | `PASS`; exit codes not recorded |
| Container config and cgroup current usage | Recorded `pct config` and cgroup value | `PASS`; exit codes not recorded |
| `/tmp` is tmpfs | Recorded `findmnt` and usage | `PASS` |
| `TMPDIR` is on ext4, not tmpfs | Recorded `findmnt -T <EXT4_TMPDIR>` | `PASS` |
| Cited artifact is retained ext4 output, not RAM | Recorded `stat` size `12,958` bytes and filesystem | `PASS` |
| Root filesystem usage and top-level directories | Recorded `df` and `du` | `PASS`; exit codes not recorded |
| Docker image, volume, and build-cache inventory | Recorded `docker system df` | `PASS` |
| Docker reclaim is safe without reference checks | No reference inventory recorded | `NOT VERIFIED` |
| Thin-pool used percentage and free bytes | Recorded `lvs` values; free is subtraction | `PASS` for used/total; free is arithmetic |
| Thin-pool reclaim estimate | Nominal snapshot sizes only; shared extents | `NOT VERIFIED` |
| Per-guest balloon and memory breakdown before resize | Not recorded | `NOT VERIFIED` |
| `clean-lxcs.sh` source behavior | Raw upstream source review | `PASS` source; `DO NOT RUN` on this target |
| `clean-orphaned-lvm.sh` source behavior | Raw upstream source review | `PASS` source; deletion `BLOCKED` |
| `kernel-clean.sh` source behavior | Raw upstream source review | `PASS` source; execution `BLOCKED` |
| `post-pve-install.sh` source behavior and PVE version range | Raw upstream source review | `PASS` source; execution `BLOCKED` |
| `storage-share-helper.sh` source behavior | Raw upstream source review | `PASS` source; execution `BLOCKED` |
| ProxMenux requirements and Monitor port | Rendered upstream docs | `PASS` docs; install `BLOCKED` |
| Community Scripts telemetry behavior | Remote function sourced; payload not audited | `NOT VERIFIED` |
| Community Scripts rendered page version text | Conflicting snippets | `NOT VERIFIED` |
| Official Proxmox VE ISO is the installation path | Upstream Proxmox docs | `PASS` |
| Cleanup, resize, prune, snapshot removal, script execution, package installation, service change | Separate approval absent | `BLOCKED` |
| Post-change reclaim measurement | No change performed | `NOT RUN` |

## Open verification gaps

- No per-guest balloon statistic, host `AnonPages`/`Shmem`/`Cached`/`SUnreclaim`
  breakdown, or memory-pressure stall data was captured.
- `memory.current` was not decomposed into `anon`, `file`, `shmem`, `sock`, and
  `kernel`.
- The host swap backing device was not recorded.
- Docker volume references and image dependencies were not resolved.
- Thin snapshot exclusive usage and thin-pool metadata usage were not recorded.
- The difference between `/var/lib/docker` disk usage and Docker's reported
  totals is unexplained.
- Command exit codes were not preserved.
- Network behavior of the Community Scripts telemetry hook was not audited.

These gaps must be closed by a read-only baseline before any resize or reclaim
estimate is treated as a plan.

## Authorization checklist for a future work unit

1. Open a separate issue that links this plan and names one action only.
2. Record a verified backup or snapshot and prove restore, not just creation.
3. Record the read-only baseline with exact commands, exit codes, and outputs.
4. List every excluded path, volume, image, snapshot, and service.
5. Prove owner death for disposable paths and citation status for evidence.
6. Define a maintenance window, rollback step, and stop condition.
7. Apply `ready-for-agent` only when the ticket is self-contained.
8. Re-measure after each step and stop on regression.
9. Keep all actions in this document `BLOCKED` until that approval exists.

## References

- Local issue: <https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/5>
- Source issue: <https://github.com/darkrei08/pi-herdr-orchestration/issues/137>
- Source planning findings: <https://github.com/darkrei08/pi-herdr-orchestration/issues/137#issuecomment-7259533993>
- Community Scripts `clean-lxcs.sh`: <https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/clean-lxcs.sh>
- Community Scripts `clean-orphaned-lvm.sh`: <https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/clean-orphaned-lvm.sh>
- Community Scripts `kernel-clean.sh`: <https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/kernel-clean.sh>
- Community Scripts `post-pve-install.sh`: <https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/post-pve-install.sh>
- Community Scripts `storage-share-helper.sh`: <https://github.com/community-scripts/ProxmoxVE/blob/main/tools/pve/storage-share-helper.sh>
- ProxMenux installation: <https://proxmenux.com/en/docs/installation/>
- ProxMenux introduction: <https://proxmenux.com/en/docs/introduction/>
- Proxmox VE ISO: <https://proxmox.com/en/downloads/proxmox-virtual-environment/iso>
- Proxmox VE installation: <https://proxmox.com/en/products/proxmox-virtual-environment/get-started>

Related: [Proxmox operations](README.md).
