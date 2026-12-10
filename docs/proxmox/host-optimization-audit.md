# Host optimization audit

Read-only inventory of the AOOSTAR WTR Pro node `pve.example`, reconciled against the
older documents in this directory. Nothing here authorizes a live change: every
recommendation is a proposal with a rollback value.

Measurements were collected over SSH in four read-only batches against the live host.
Each figure below was produced by a command on the running host; anything that could
not be measured is marked `NOT VERIFIED` rather than guessed.

Every measurement carries its source command, the batch timestamp, and its exit code
in the raw batch output attached to the map ticket. A command that failed is reported
as failed, never as an empty result. Redaction is limited to private addresses,
hostnames and credentials: no measurement is removed to make the picture cleaner.

## Platform

| Item | Observed |
|---|---|
| Model | AOOSTAR WTR Pro |
| CPU | AMD Ryzen 7 5825U, 8C/16T, Zen3, Radeon iGPU |
| RAM | 62 GiB |
| Proxmox VE | 9.3.1 (`proxmox-ve` 9.3.0) |
| Kernel running | `7.0.14-30-pve` |
| Kernel installed, not booted | `7.0.14-32` |
| Kernel retained | `6.8.12-43`, `6.8.12-25`, `6.8.12-23` |
| Uptime at audit | about 14 days |
| Guests | 12 running: <truenas-vm> (TrueNAS), <windows-vm> (Windows), 10 containers |

## Storage

- One 1 TB NVMe holds everything. Three different figures are often conflated and
  must be read separately:
  - **VG free extents**: VG `pve` is 952.87 GiB with 8.00 GiB free (2049 extents).
    This is the headroom for new LVs, snapshots, or growing a thin pool.
  - **Thin-pool data**: pool `data` is 816.21 GiB, 75.02% used, so roughly 204 GiB is
    still unprovisioned inside the pool. Guest writes consume this space first, and a
    pool at 100% data rejects writes host-wide even while VG extents remain.
    [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md) recorded 81.95% of the
    same pool on 2026-12-08 with `lvs -o lv_name,data_percent`; the two reads differ
    and the current value is `NOT VERIFIED` until both commands run in the same minute.
  - **Thin-pool metadata**: 2.66% used. Metadata exhaustion is a separate failure
    mode with its own alarm; 2.66% is comfortable today.
  Individual thin volumes are also near their own size limit (several guests above
  97%), which is a guest-filesystem problem, not a pool problem.
- No ZFS pool on the host. `zfs-zed` runs anyway, the host ARC sits at about 49 MiB,
  and the module default `c_max` is 65 GB with nothing to cache.
- 4x 14 TB HDDs are passed through to <truenas-vm> (TrueNAS) as `scsi1-4`.
- TrueNAS serves NFS back to the host and to its guests. Verified from the running
  host:
  - <truenas-vm> (`truenas`) is defined on this host with four physical HDDs passed through
    (`scsi1-4`) and a 64 GiB cache volume on `<local-storage>`.
  - The host mounts NFS from that VM: `/mnt/pve/<truenas-storage>`, `/mnt/pve/<pbs-storage>`,
    `/mnt/<nas-storage>` and its sub-datasets.
  - `/etc/pve/storage.cfg` declares the NAS export for `images, rootdir, snippets,
    iso, backup, vztmpl`, and a second NFS-backed datastore for PBS.
  - <pbs-ct> (`pbs`) bind-mounts the PBS NFS path; <nas-ct-1> and <nas-ct-2> mount NAS paths.
  So the NAS VM, the NFS server and the storage those guests depend on are behind the
  same host, and the HDDs exported are the ones passed through to that same VM. A NAS
  outage or a host reboot takes the NFS storage down with it. Because the export is
  declared with `backup` content, a vzdump job aimed at it would also write the NAS
  VM's own backup onto storage the NAS serves.

## Memory and pressure

| Signal | Observed | Meaning |
|---|---|---|
| Swap | `/dev/dm-0`, 16 GiB, 100% used (16.4 of 16.7 GiB) | swap exhausted at rest |
| `zswap` | disabled (`max_pool_percent=20`, `lzo`) | configured but not active |
| `zram` | none | no compressed RAM block device |
| `swappiness` | 10 | low, but swap is already full |
| `overcommit_memory` | 1 | heuristic overcommit check disabled |
| `min_free_kbytes` | 67584 | about 66 MiB |
| `watermark_scale_factor` | 10 | default |
| KSM | `run=0`; `ksmtuned` running; 1.5M pages shared historically | no dedup today |
| PSI memory (since boot) | some 9.4e9 us, full 8.5e9 us | real stalls happened |
| PSI CPU (since boot) | some 1.5% | CPU is not the bottleneck |
| OOM kills (14 days) | none | pressure is absorbed by swap, for now |

`overcommit_memory=1` with a full swap device is the highest-risk combination on this
host: the kernel will hand out memory it cannot back, and the failure mode is an OOM
kill rather than a refused allocation. The victim is not arbitrary: the kernel scores
each task from its memory footprint and `oom_score_adj`, so the kill tends to land on
the largest-RSS task (a `kvm` guest or a Pi agent) or on a service that raised its own
score. The point is that the host no longer chooses when it fails; the kernel does.

### Double-counting correction

Guest memory is reported three different ways and they must not be added:

- `free -h` "used" already counts guest memory once.
- Summing per-guest cgroup `memory.current` (<truenas-vm> 17.4 GiB, <windows-vm> 6.7 GiB) plus
  top-level `kvm` RSS (22.2 GiB and 6.9 GiB) counts the same pages twice.
- Nested QEMU inside a container is counted once in the container's cgroup and again
  as a `kvm` process.

The reconciled total is the sum of guest cgroups plus host-resident processes, with
each page attributed to exactly one owner. Historical documents that added RSS to
cgroup totals overstated usage.

## Hardware faults

- One of the four HDDs passed to TrueNAS (block device, see Device ownership) reports
  7570 UDMA CRC errors, a SATA link at 1.5 Gb/s, and interrupted extended self-tests.
  ATA bus ICRC errors appear in `dmesg` in bursts. Cause is likely cable, backplane, or
  that disk; not yet isolated. The counter is cumulative and was already `7485` on
  2026-12-08; the growth, not the absolute value, is the signal.
- Physical disk replacement is out of scope for this map; it is tracked as a
  hardware item.

## Device ownership

Read from `/etc/pve/*/*.conf` and `/sys/bus/pci/devices/*/driver`:

- No PCI passthrough (`hostpci`) in any guest config. Every PCI device is bound to a
  host driver: NVMe to `nvme`, both NICs to `igc`, the iGPU to `amdgpu`, both SATA
  controllers to `ahci`, USB controllers to `xhci_hcd`.
- The TrueNAS VM (<truenas-vm>) receives four 14 TB SATA HDDs as block devices by
  `/dev/disk/by-id/ata-ST14000NM001G-*`, while the host AHCI controller keeps owning
  the disks. The host can read their SMART data; the guest sees them as virtio-scsi.
- `/dev/ttyUSB0` and `/dev/ttyUSB1` are bind-mounted into six containers
  (six guests, including <pbs-ct> and <docker-host>).
- The iGPU stays on the host (`amdgpu`), so no guest gets it. Giving it to a guest is a
  separate passthrough change with its own risk.

## Network

- One NIC (`<nic-a>`) is up, carrying `<bridge>` and a VLAN-tagged bridge. The second
  port (`<nic-b>`) is down.
- Management, NFS storage, and agent traffic share the same link.
- The host address is local-only and is deliberately absent from this repository.

## Power and CPU

- `amd_iommu=on iommu=pt` on the kernel command line.
- No `lm-sensors`: package temperatures are `NOT VERIFIED`.
- Scaling at about 62% of nominal with boost enabled.

## Software and services

- Helper scripts in `/usr/local/bin`: `disk-health.sh`, `update-lxcs.sh`, `menu`,
  `pve-apply-hookscript.sh`, `pve-remove-nag.sh`, `log2ram`.
- Cron: weekly `update-lxcs.sh`; `/etc/cron.d/disk-health`.
- systemd: `sata-lpm-max.service`, `proxmenux-fwbr-tune.service`,
  `log2ram-daily.timer`.
- Running: ProxMenux monitor, `patchmon-agent`, `fail2ban`, `log2ram` (512M tmpfs),
  `samba`/`nmb`/`winbind`, `postfix`, `multipathd`, `rrdcached`.
- Nine `sysctl.d` files (`99-custom`, `99-fs`, `99-kernelpanic`, `99-maxkeys`,
  `99-maxwatches`, `99-memory`, `99-network`, `99-proxmenux-ip-forward`, `99-swap`).
- 12 packages upgradable, including `dbus`, `libc` and `locales` security updates.

## Reconciliation with older documents

| Claim in this directory | Current observation | Verdict |
|---|---|---|
| Guest list limited to the test guests in `README.md` | 12 guests run, including production NAS and containers | superseded by this audit; the old document is kept as history |
| Retention and Docker planning in `retention-plan.md` | usage measured again in this audit | superseded by measurement; not deleted |

Older documents are corrected by adding a superseding note, not by rewriting or
removing the original evidence.

Issue references in these documents are corrected by the map ticket
[H00: Live host inventory and historical evidence reconciliation](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/20).

## What this audit does not establish

- No restore has been tested. Backup independence is `NOT VERIFIED`.
- No thermal data.
- No I/O latency percentiles: the benchmark plan defines how to take them safely.
