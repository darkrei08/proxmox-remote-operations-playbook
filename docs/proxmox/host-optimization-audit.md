# Host optimization audit

Read-only inventory of the AOOSTAR WTR Pro node `pve.example`, reconciled against the
older documents in this directory. Nothing here authorizes a live change: every
recommendation is a proposal with a rollback value.

Measurements were collected over SSH in four read-only batches. Each figure below was
produced by a command on the running host; anything that could not be measured is
marked `NOT VERIFIED` rather than guessed.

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
| Guests | 12 running: VM 101 (TrueNAS), VM 136 (Windows), 10 containers |

## Storage

- One 1 TB NVMe holds everything: the `pve` VG on `/dev/nvme0n1p3` is 952.87 GiB with
  about 8 GiB free. Thin-pool exhaustion would be a host-wide outage.
- No ZFS pool on the host. `zfs-zed` runs anyway, the host ARC sits at about 49 MiB,
  and the module default `c_max` is 65 GB with nothing to cache.
- 4x 14 TB HDDs are passed through to VM 101 (TrueNAS) as `scsi1-4`.
- TrueNAS serves NFS back to the other guests: storage for the guests depends on a
  guest that lives on the same physical disk it exports. This is a circular
  dependency, not only a performance question.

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

`overcommit_memory=1` with a full swap file is the highest-risk combination on this
host: the kernel will hand out memory it cannot back, and the failure mode is an OOM
kill of an arbitrary process rather than a refused allocation.

### Double-counting correction

Guest memory is reported three different ways and they must not be added:

- `free -h` "used" already counts guest memory once.
- Summing per-guest cgroup `memory.current` (VM 101 17.4 GiB, VM 136 6.7 GiB) plus
  top-level `kvm` RSS (22.2 GiB and 6.9 GiB) counts the same pages twice.
- Nested QEMU inside a container is counted once in the container's cgroup and again
  as a `kvm` process.

The reconciled total is the sum of guest cgroups plus host-resident processes, with
each page attributed to exactly one owner. Historical documents that added RSS to
cgroup totals overstated usage.

## Hardware faults

- One HDD passed to TrueNAS reports 7570 UDMA CRC errors, a SATA link at 1.5 Gb/s,
  and interrupted extended self-tests. ATA bus ICRC errors appear in `dmesg` in
  bursts. Cause is likely cable, backplane, or that disk; not yet isolated.
- Physical disk replacement is out of scope for this map; it is tracked as a
  hardware item.

## Network

- One NIC (`eno1`) is up, carrying `vmbr0` and a VLAN 10 bridge. The second port
  (`enp3s0`) is down.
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
| Guest list limited to the test guests in `README.md` | 12 guests run, including production NAS and containers | stale, needs a refresh |
| Retention and Docker planning in `retention-plan.md` | usage measured again in this audit | superseded by measurement |

Issue references in these documents are corrected by the map ticket
[H00: Live host inventory and historical evidence reconciliation](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/20).

## What this audit does not establish

- No restore has been tested. Backup independence is `NOT VERIFIED`.
- No thermal data.
- No I/O latency percentiles: the benchmark plan defines how to take them safely.
