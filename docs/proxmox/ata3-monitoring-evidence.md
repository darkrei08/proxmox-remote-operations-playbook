# ATA link monitoring evidence: `ata3` downshift

Status: evidence recorded. The host-side monitor is installed as one host
configuration change; the bay/LED test stays `NOT RUN`.

> **HARD GATE:** the bay mapping still needs the storage VM exported and
> stopped, a verified pool export, and an operator physically present at the
> chassis. Nothing here authorizes pulling a disk or stopping a guest.

Private values (host address, disk serials, guest IDs, guest names, storage and
volume-group names, pool name) are replaced with placeholders, following
[retention-plan.md](retention-plan.md). The real mapping stays in the operator's
private notes.

## Provenance

| Item | Value |
|---|---|
| Local issue | none: derived from read-only host and guest measurements |
| Source issue | none |
| Measurement date | `2026-12-08`, read-only SSH to the host and `qm guest exec` reads inside `<VM_STORAGE_ID>` |
| Document retrieval date | `2026-12-08` |
| Redaction | Placeholders only. No private hostname, private IPv4 address, credential, guest ID, disk serial, storage or volume-group name is copied |

## Status vocabulary

| Status | Meaning |
|---|---|
| `PASS` | A recorded observation with its command supports the claim |
| `BLOCKED` | The action is gated by a pool export, a backup, or an operator at the chassis |
| `NOT RUN` | The command or change was not executed |
| `NOT VERIFIED` | Source evidence is absent, incomplete, or conflicting |

## Confirmed observations

Read-only on the host unless stated otherwise.

| Claim | Command | Evidence | Verdict |
|---|---|---|---|
| The suspect disk sits on `ata3` / `host2` | `readlink -f /sys/block/<DEV>/device` | resolves to `.../ata3/host2/target2:0:0/2:0:0:0` | `PASS` |
| The same disk is the first passthrough slot of `<VM_STORAGE_ID>` | `qm config <VM_STORAGE_ID>` | `scsi1` points at the by-id path of `<SERIAL_SUSPECT>` | `PASS` |
| The suspect disk is `<SERIAL_SUSPECT>` | `udevadm info --query=property --name=/dev/<DEV>` | `ID_SERIAL_SHORT` matches the serial in `scsi1` | `PASS` |
| No enclosure service is available | `ls /sys/class/enclosure`, `ls /dev/ses*`, `lsscsi -g` | both paths absent (`rc=2`), zero enclosure lines | `PASS` |
| Link speeds are `6.0 / 6.0 / 1.5 / 6.0` Gbps | `cat /sys/class/ata_link/link<N>/sata_spd` | only the `ata3` link is downshifted | `PASS` |
| Link power management is `max_performance` | `cat /sys/class/scsi_host/host2/link_power_management_policy` | `max_performance` | `PASS` |
| `lsscsi` can be filtered by PCI address | `lsscsi -g` | prints `[H:C:T:L]`, no PCI address column | `NOT VERIFIED` |

`lsscsi` prints `[2:0:0:0]` for this disk, so the PCI address is not a usable
filter; `readlink -f` is.

## Guest-side SMART gap

Measured inside `<VM_STORAGE_ID>` with read-only `qm guest exec` calls.

| Observation | Command | Value |
|---|---|---|
| SMART capability over the passthrough disks | `smartctl -i /dev/<DEV>` | `SMART support is: Unavailable - device lacks SMART capability` |
| Middleware view | `midclt call disk.query` | `smartctl: null` for every disk |
| SMART daemon | `systemctl is-active smartd` | `inactive` |
| Scheduled SMART tests | `midclt call smart.test.query` | `Method does not exist` on `25.10.8` |
| by-id names of the passthrough disks | `ls /dev/disk/by-id/` | `scsi-0QEMU_QEMU_HARDDISK_drive-scsi<N>`, no serial |
| Disk identity in the guest | `midclt call disk.query` | serial is present, so map disks by serial, not by-id |
| Mail destination for alerts | `midclt call mail.config` | `fromemail` and `outgoingserver` empty |

Consequence: the storage guest cannot see link or media errors, so its alerts
are blind to `UDMA_CRC` growth and reallocated sectors. Monitoring has to live
on the host. The guest also has no SMART test history and no mail destination.

## Pool and system state

| Item | Observed | Command |
|---|---|---|
| Data pool | `raidz2` with 4 members plus one L2ARC device, `ONLINE`, 0 errors | `zpool status -v` |
| Scrub | weekly, Sunday `00:00`; last run `2h24m`, 0 repaired, 0 errors | `midclt call pool.scrub.query` |
| Alerts | `alert.list` empty; `SNMP Trap` and `E-Mail` services enabled at `WARNING` | `midclt call alert.list`, `midclt call alertservice.query` |
| Dataset properties | `compression=lz4`, `atime=off`, `recordsize=128K`, `dedup=off`, `autotrim=off`, 142 datasets | `zfs get`, `zpool get` |
| ARC | `system.advanced.config` reports `arcsize: null`; the module parameter is `25769803776` (`24Gi`) on a VM with `24Gi` RAM | `cat /sys/module/zfs/parameters/zfs_arc_max` |
| Cache thinpool | `81.95%` of `816Gi` | `lvs -o lv_name,data_percent` |
| Host memory | `46Gi` used of `62Gi`, swap `13Gi` of `15Gi` | `free -g` |
| Media counters of the suspect disk | reallocated `0`, pending `0`, `UDMA_CRC` `7485`; the other three disks are at `0` | `smartctl -A` |

The thin-pool figure above and the `75.02%` in [host-optimization-audit.md](host-optimization-audit.md) read the same 816 GiB pool but were taken at different times and are not reconciled; the current value is `NOT VERIFIED`. The `UDMA_CRC` counter is cumulative and only grows: `7411` -> `7485` -> `7570` across this evidence, [sata-link-recovery-plan.md](sata-link-recovery-plan.md) and [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md). Those are a timeline, not conflicting measurements; compare deltas over a known interval, never the absolute value.

## Host monitor

[`scripts/proxmox/disk-health.sh`](../../scripts/proxmox/disk-health.sh) runs
daily from `/etc/cron.d/disk-health` (`17 6 * * *`). It writes one line per disk
to `/var/log/disk-health.log`, keeps the last `UDMA_CRC` value per serial in
`/var/lib/disk-health/`, and emits a `disk-health` syslog alert when the counter
grows or when reallocated or pending sectors are non-zero.

First run recorded `crc=7485(+0)` for `<SERIAL_SUSPECT>` and `crc=0(+0)` for the
other three disks, with all media counters at `0`.

The current script reads SMART through `smartctl -j` and needs `jq`, with `flock`
for a bounded lock. A missing dependency, an unreadable identity, a missing
attribute or a SMART command failure is reported as `UNKNOWN` (exit 2), never as
a pass, and a failed collection leaves the previous CRC baseline in place. Exit
codes are 0 healthy, 1 alert, 2 unknown and 3 both. The alert is handed to
syslog; delivery is not verified. Whether the copy installed on the host matches
this repository version is `NOT VERIFIED`: no approved host access existed in the
session that edited the script, and nothing on the host was changed.

## Test matrix

| Test | Command | Status |
|---|---|---|
| Host monitor, first run | `/usr/local/bin/disk-health.sh` | `PASS` |
| SMART short self-test per disk | `smartctl -t short /dev/<DEV>` then `smartctl -l selftest /dev/<DEV>` | `PASS` on all four disks, including the suspect one (`Completed without error`) |
| Bay/LED mapping | plan phase 2 to 4 | `BLOCKED`: needs the operator at the chassis |
