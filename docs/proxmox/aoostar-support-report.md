# AOOSTAR support report: WTR PRO (AMD 5825U) `ata3` SATA downgrade

Status: support-ready evidence bundle and draft, dated `2026-12-11`. Local
documentation only: no host change was made, and nothing was sent or posted
externally; the live evidence below was collected read-only.

| Item | Value |
|---|---|
| Product | AOOSTAR WTR PRO, AMD Ryzen 7 5825U variant |
| Affected port | `ata3` / `host2`, port 1 of AHCI function `0000:05:00.1` |
| Local evidence | [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md), [sata-link-recovery-plan.md](sata-link-recovery-plan.md), [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md), [sata-aoostar-response-analysis.md](sata-aoostar-response-analysis.md) |
| Upstream thread | [realworldtec/Aoostar-WTR#1](https://github.com/realworldtec/Aoostar-WTR/issues/1) (operator issue `2026-12-09`; SESNut reply `#issuecomment-7612649885` `2026-12-11`; operator follow-up `#issuecomment-7613519350` `2026-12-11`) |
| Redaction | Placeholders only for serials and private addresses; see the private copy note at the end |

## 1. Evidence bundle (public-safe)

### 1.0 Hardware and tools inventory

Everything measured on this unit, read-only on `2026-12-11` unless a section
says otherwise. Serial numbers are placeholders here; the real values are in
the private copy (see the note at the end). Values marked `NOT VERIFIED` were
not measured on this unit.

| Component | Detail | Source |
|---|---|---|
| CPU | AMD Ryzen 7 5825U with Radeon Graphics, 8 cores / 16 threads, 1 socket | `lscpu`, `dmidecode -s processor-version` |
| System / BIOS | TianBei WTR PRO; AMI BIOS `0.33`, `02/06/2025` | `dmidecode -s system-manufacturer` / `system-product-name`, `-s bios-*` |
| RAM | 62 GiB total | `free -h` |
| SATA controllers | 2x AMD FCH SATA Controller [AHCI mode] rev 81 (1022:7901): `05:00.0` owns ata1/ata2, `05:00.1` owns ata3/ata4; behind bridge `00:08.2`; `05:00.1` on IRQ 38 | `lspci`, `lspci -vv -s 05:00.1` |
| Data disks (x4, identical) | Seagate Exos X16 `ST14000NM001G-2KJ103`, 14 TB, SATA 3.3, 7200 rpm, 3.5 inch, 512e/4Kn, firmware `SN04` | `smartctl -i`, `lsblk -d -o NAME,MODEL,SIZE,TRAN` |
| Disk on ata1 (healthy) | same model as above, CRC 0, serial `<DISK_SERIAL_ATA1>` | `smartctl -A/-H` |
| Disk on ata2 (healthy) | same model as above, CRC 0, serial `<DISK_SERIAL_ATA2>` | `smartctl -A/-H` |
| Disk on ata3 (suspect) | same model as above, CRC 7570, serial `<DISK_SERIAL_SUSPECT>` | `smartctl -A/-H` |
| Disk on ata4 (healthy) | same model as above, CRC 0, serial `<DISK_SERIAL_ATA4>` | `smartctl -A/-H` |
| Boot drive | ASint AS806 1TB NVMe (`nvme0n1`); serial not collected | `lsblk -d -o NAME,MODEL,SIZE` |
| Network | 2x Intel Ethernet Controller I226-V rev 04 | `lspci` |
| Power adapter rating | `NOT VERIFIED` on this unit (owner field notes say external 120 W; label photo pending) | - |
| Chassis DMI | Desktop, power supply state Safe, 1 cord; manufacturer/version/serial/asset all `Default string` | `dmidecode -t chassis` |

Tools used for every measurement in this bundle (host side):

| Tool | Version | Used for |
|---|---|---|
| `smartctl` (smartmontools) | 7.5, 2025-04-30, r5714 | `-i`, `-A`, `-H`, `-l sataphy`, `-l error`, `-l selftest`; CRC read with `awk` field 10 of `smartctl -A` |
| `journalctl` (systemd) | 257 (257.13-1~deb13u1) | `-k -b <boot-id>`, `--list-boots` (live `dmesg` ring had rotated: 0 ata3 lines) |
| `dd` (coreutils) + `ionice` (util-linux) | 9.7 / 2.41.5 | benchmark reads: `ionice -c3 dd bs=1M iflag=direct` |
| `dmidecode` | 3.6 | BIOS, system, chassis, processor strings |
| `lspci` (pciutils) | 3.13.0 | controller IDs, `-vv` IRQ/link state |
| kernel sysfs | kernel `7.0.14-30-pve` | `/sys/class/ata_link/link<N>/sata_spd{,_limit}`, `/sys/class/scsi_host/host<N>/link_power_management_policy`, `/sys/module/ahci/parameters`, `/proc/cmdline`, `/sys/block/*/device` links |
| `disk-health.sh` (repo script) | installed copy, cron daily 06:17 | CRC baseline log; alert delivery `NOT VERIFIED` |
| `systemctl` | 257 | `sata-lpm-max.service` enabled/active state |

All host access was read-only SSH (BatchMode). No measurement changed host
configuration; the only writes anywhere were these documents.

### 1.1 Host and firmware

| Field | Value | Source |
|---|---|---|
| Manufacturer / product | `TianBei` / `WTR PRO` | `dmidecode -s system-manufacturer`, `-s system-product-name` |
| CPU | AMD Ryzen 7 5825U with Radeon Graphics | `dmidecode -s processor-version` |
| BIOS vendor / version / date | American Megatrends International, LLC. / `0.33` / `02/06/2025` | `dmidecode -s bios-vendor`, `-s bios-version`, `-s bios-release-date` |
| Host serial | `<HOST_SERIAL>` (see note below) | `dmidecode -s system-serial-number` |
| System UUID | `<HOST_UUID>` | `dmidecode -s system-uuid` |
| Kernel | `7.0.14-30-pve` | `uname -r` |
| Proxmox VE | `pve-manager/9.3.1/4cbab754a7da645d` | `pveversion` |
| Boot under measurement | `2026-11-25 16:42:45`, still up at collection on `2026-12-11` | `uptime -s`, `uptime -p` |

The host serial fields return the placeholder string `Default string` on this
unit (system, baseboard, and chassis serials are all unset). AOOSTAR will need
the purchase order / invoice or a photo of the case label to identify the unit;
the system UUID and the BIOS version above are the machine-readable fallback.

### 1.2 Port map and link state

Two AMD FCH SATA controllers (rev 81, AHCI mode): `05:00.0` owns `ata1`/`ata2`
(hosts 0/1), `05:00.1` owns `ata3`/`ata4` (hosts 2/3). The suspect disk is on
`ata3`: its device path resolves to `.../ata3/host2/target2:0:0/2:0:0:0`, and
`pci-0000:05:00.1-ata-1` follows the same port.

| Link | `sata_spd` | `sata_spd_limit` | LPM policy | Disk CRC |
|---|---|---|---|---|
| link1 (ata1) | `6.0 Gbps` | `<unknown>` | `max_performance` | 0 |
| link2 (ata2) | `6.0 Gbps` | `<unknown>` | `max_performance` | 0 |
| link3 (ata3) | `1.5 Gbps` | `1.5 Gbps` | `max_performance` | `7570` |
| link4 (ata4) | `6.0 Gbps` | `<unknown>` | `max_performance` | 0 |

Only the `ata3` link is downshifted, and only its disk carries CRC errors.
Commands: `cat /sys/class/ata_link/link<N>/sata_spd{,_limit}`,
`cat /sys/class/scsi_host/host<N>/link_power_management_policy`,
`readlink -f /sys/block/<DEV>/device`.

### 1.3 SMART and PHY state

Suspect disk: Seagate Exos X16 `ST14000NM001G-2KJ103`, 14 TB, SATA 3.3,
firmware `SN04` (the other three disks are the same model and firmware);
serial `<DISK_SERIAL_SUSPECT>`.

| Counter | Suspect (`ata3`) | Other three disks |
|---|---|---|
| `UDMA_CRC_Error_Count` (199) | `7570` | `0` |
| `Reallocated_Sector_Ct` (5) | `0` | `0` |
| `Current_Pending_Sector` (197) | `0` | `0` |
| `Offline_Uncorrectable` (198) | `0` | `0` |
| Overall health | `PASSED` | `PASSED` |
| Temperature | 37 C | 35-38 C |
| Power-on hours | 15197 | 17659-18065 |

PHY event counters on the suspect disk (`smartctl -l sataphy /dev/<DEV>`):
ICRC `3206`, R_ERR device-to-host data FIS `3239`, R_ERR device-to-host
non-data FIS `1829`, R_ERR host-to-device `0`. Errors are device-to-host only.
Full SMART attribute dumps, the `dmesg` extract, and the disk serials belong in
the private bundle sent to support, not in this public copy.

### 1.4 Kernel error signature

Current boot (`2026-11-25` to `2026-12-09`, `journalctl -k -b`; the live `dmesg`
ring had already rotated, so the journal is the record):

| Signal | Count / value |
|---|---|
| `ata3.00: exception` | `3005` (first `Nov 25 16:43:41`, last `Dec 09 05:01:30`) |
| `hard resetting link` (ata3) | `3005` |
| Failed `READ FPDMA QUEUED` | `8847` |
| Failed `WRITE FPDMA QUEUED` | `44` |
| Exceptions in the last 24 h at collection | `0` |
| Signature | `Emask 0x10 (ATA bus error)`, `SError: { RecovData UnrecovData 10B8B BadCRC }`, `irq_stat 0x08000000, interface fatal error`, `action 0x6 frozen`, then `SATA link up 1.5 Gbps (SStatus 113 SControl 310)`, `configured for UDMA/33` |

The challenge for support is the split between media and transport: CRC/PHY
errors grow under load, the link trains at 6.0 Gb/s at boot and downshifts to
1.5 Gb/s after error bursts, and the disk itself passes SMART with zero
reallocated or pending sectors.

### 1.5 Behaviour under load and idle

- Idle: a 20 GB direct read (`dd iflag=direct`, `ionice -c3`) at 1.5 Gb/s added
  zero CRC and zero PHY errors; the counter stayed at `7570` before and after
  (see [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md)).
- Under normal pool load: the CRC counter grew over the documented timeline
  (`7411` -> `7485` -> `7570` between `2026-12-07` and `2026-12-09`); it has
  not grown since. The link has stayed at 1.5 Gb/s since `2026-11-26 05:02`
  on this boot (see 6.2), with zero new exceptions in the 24 hours before
  collection.
  Compare deltas over a known interval, never the absolute cumulative value.

## 2. Change log: what was tried

| Date | Change | Result |
|---|---|---|
| `2026-12-07 ~16:41` | LPM policy set to `max_performance` on the suspect port, then persisted on all four ports and at boot via `sata-lpm-max.service` (oneshot, enabled and active at collection; the kernel option `ahci.mobile_lpm_policy=1` is ignored on these ports, so a runtime write is used) | One trigger removed (18.3 clean hours, then a 14-minute burst of 72 hard resets); the CRC counter still moved `7485` -> `7570`. LPM did not prevent the downshift on this unit |
| `2026-12-08` | Host-side daily monitor installed (`disk-health.sh`, cron `17 6 * * *`): one log line per disk, syslog alert on CRC growth or non-zero media counters | First run recorded `crc=7485(+0)` on the suspect disk and `crc=0(+0)` on the others; delivery of the syslog alert is not verified |
| `2026-12-09` | Runtime attempt to raise the link: `echo "3.0 Gbps" > sata_spd_limit` | `Permission denied` (file is `-r--r--r--` on kernel `7.0.14-30-pve`); the limit is read-only at runtime in libata and is read only at link configuration/reset, so a boot parameter (`libata.force=<port>:<gen>`; token to verify on the host before use) plus a reboot is the only route. No reboot was performed: the test is `BLOCKED` on operator approval |
| `2026-12-09` | The same 20 GB idle read at 1.5 Gb/s (final confirmation) | Zero new CRC/PHY errors; link stayed at 1.5 Gb/s |
| `2026-12-11` | This report assembled; live values re-collected read-only | CRC still `7570`; BIOS `0.33`; no `libata.force` on the command line; no host change made |

Not tried, and not authorized by this document: a `libata.force` boot cap, any
disk/bay swap, reseating connectors, or fitting a replacement backplane. Each
is gated in [sata-link-recovery-plan.md](sata-link-recovery-plan.md) and
[ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md).

## 3. Questions for AOOSTAR

1. **Bay numbering.** Community reports say the fault is always the second bay
   from the top, and field notes put bay 1 at the bottom and bay 4 at the top,
   so second-from-top would be bay 3. Is `ata3` (port 1 of `05:00.1`) bay 3 on
   the AMD WTR PRO? We have not proved the physical bay number on this host
   (the LED/blink test in [sata-link-recovery-plan.md](sata-link-recovery-plan.md)
   is still pending) and are asking for the official port-to-bay map so we can
   verify the alignment.
2. **Revised backplane revision.** SESNut reports that AOOSTAR sent replacement
   backplanes to affected owners and that they do not fix the fault because it
   is a design error. Does a revised backplane revision exist, or are
   replacements the same board? If a revised revision exists, what is its part
   revision code and how is it identified on the board silkscreen?
3. **Case handling for Italy.** The after-sales address published on
   aoostar.com is `aoostar-shop@outlook.com`, with a 12-month warranty and
   the buyer bearing return shipping after six months (see 6.5). Please
   confirm coverage and shipping for this purchase, whether a part can be
   shipped instead of returning the whole unit, and which evidence bundle
   you want filed: host serial (note ours is unset, see 1.1), BIOS version,
   kernel/dmesg extract, CRC delta over a known interval, photos of the
   backplane, purchase invoice.
4. **3.0 Gb/s cap validation.** No public WTR-specific report confirms that a
   forced 3.0 Gb/s cap is a stable permanent fix (see 6.4 and 6.5); the
   `libata.force=3:3.0G` syntax itself is kernel-documented. With a 14 TB HDD
   (well under 3 Gb/s sequential) a stable 3.0 Gb/s cap would remove the
   throughput loss at 1.5 Gb/s. Has AOOSTAR validated that workaround on the
   AMD board, and is it supported? On this unit 3.0 Gb/s held for only about
   21 seconds during the November cascade (see 6.2).
5. **Firmware fix.** Is any BIOS/firmware update planned or available for the
   backplane trace or the AHCI link training on the AMD WTR PRO, and if so
   which version addresses `ata3`? Two related BIOS questions: should
   `Aggressive SATA Device Sleep` be Disabled (field dumps show it at Auto),
   and which build of BIOS `0.33` is current, given the two build dates in
   the field (ours `02/06/2025`, another unit `01/28/2026`)?

## 4. Ready-to-send email draft

To: aoostar-shop@outlook.com
Subject: WTR PRO 5825U support case: ata3 at 1.5 Gb/s with CRC errors (order <ORDER_NUMBER>)

Hello AOOSTAR support team,

I bought a WTR PRO with the Ryzen 7 5825U (order <ORDER_NUMBER>). I would
like to open a support case for a SATA port fault. This email is long
because I measured the fault before writing, and I would rather answer the
usual questions now than trade messages for a week.

Unit and drives. AMD Ryzen 7 5825U (8 cores, 16 threads), TianBei WTR PRO,
AMI BIOS 0.33 dated 02/06/2025, 62 GiB RAM. Two AMD FCH SATA controllers in
AHCI mode: 05:00.0 drives ata1 and ata2, 05:00.1 drives ata3 and ata4.
Four identical data disks, Seagate Exos X16 ST14000NM001G-2KJ103, 14 TB,
firmware SN04, 7200 rpm, in a TrueNAS pool under Proxmox VE 9.3.1 (kernel
7.0.14-30-pve). The drive on ata3 (host2, port 1 of 05:00.1, serial
<DISK_SERIAL_SUSPECT>) negotiates 1.5 Gb/s. The other three run at 6.0 Gb/s.
Full command list and tool versions are in the attached bundle (section
1.0): smartctl 7.5, journalctl/systemd 257, dd 9.7 with ionice 2.41.5,
dmidecode 3.6, lspci 3.13.0, plus kernel sysfs readings.

Measurements (sections 1 and 6 of the attached bundle):

- UDMA_CRC_Error_Count is 7570 on the ata3 drive and 0 on the other three.
  I recorded 7411, then 7485, then 7570 between Dec 7 and Dec 9, 2026. It
  has not moved since Dec 9.
- PHY counters on the ata3 drive read ICRC 3206, R_ERR device-to-host 3239
  for data FIS and 1829 for non-data FIS, and 0 host-to-device. A healthy
  drive of the same model reads 0 on every one of those counters.
- SMART reports PASSED on all four drives, with zero reallocated, pending,
  and offline uncorrectable sectors on each. The ata3 drive error log is
  empty, its short self-test passed, and its two extended self-tests ended
  "Interrupted (host reset)", which matches the link resetting mid-test.
- This boot, the kernel logged 3005 ata3 exceptions and 3005 hard resets.
  First Nov 25 at 16:43, last Dec 9 at 05:01, and none in the 24 hours
  before I collected the evidence on the morning of Dec 11. Failed commands
  this boot: 8847 READ FPDMA QUEUED and 44 WRITE FPDMA QUEUED.
- The link trains at 6.0 Gb/s when the host boots. On Nov 26 at 05:02,
  during an error burst, it stepped down to 3.0 Gb/s, then to 1.5 Gb/s
  21 seconds later, and it has stayed at 1.5 Gb/s since.
- A direct sequential read of 2048 MiB (idle I/O priority, one stream) took
  15.8 seconds on the ata3 drive, 136 MB/s. The other three took 7.7 to
  7.9 seconds, 271 to 280 MB/s. Those reads, and a 20 GB idle read on
  Dec 9, added no CRC errors. The counter grew during normal pool load.
  Media counters are zero on all four drives. The counters that moved are
  link counters.

What I have ruled out, and what I have not done. I set link power
management to max_performance on all four ports and persisted it at every
boot. The CRC counter still moved from 7485 to 7570 after that. I tried to
raise sata_spd_limit at runtime on Dec 9 and the kernel refused the write:
the file is read-only in libata, so a 3.0 Gb/s cap needs
libata.force=3:3.0G on the kernel command line plus a reboot. I have not
rebooted with that parameter, swapped drives between bays, reseated
connectors, or opened the chassis. The pool is live, and I would rather
follow a procedure you specify than guess at one. Cold-boot inrush also
looks unlikely here: the four 14 TB drives are under the 22 TB rating you
publish for this box, and the unit cold boots without hangs.

Other owners have reported similar faults on the AMD model. SESNut writes
that it is always the second bay from the top and that replacement
backplanes did not fix it. Field notes from another owner put bay 1 at the
bottom and bay 4 at the top, which would make the second bay from the top
bay 3. That owner's bay 3 case happened with link power management on,
under a burn-in tool. Ours happened with power management off. Two owners
also report that AOOSTAR confirmed a power limit on the SATA backplane and
said the backplane cannot be upgraded. Those are owner reports, and I have
written them here as reports, so please correct me where they are wrong.

Questions:

1. Can you confirm the official port-to-bay map? Is ata3 physically bay 3?
   I can run the LED test with the storage guest stopped and record the bay
   on this unit if that helps.
2. Is there a revised backplane revision for the 4-bay SATA board? If yes,
   what is the part or revision code, and how do I identify it on the
   board? If replacements are the same board, what remedy do you offer for
   this fault under warranty?
3. Is a forced 3.0 Gb/s cap, libata.force=3:3.0G, validated or supported on
   the AMD WTR PRO? On this unit 3.0 Gb/s held for about 21 seconds during
   the November cascade, which is why I want your position before I reboot
   a live pool with that parameter.
4. Two BIOS questions. Should Aggressive SATA Device Sleep be set to
   Disabled on this board? Field dumps of the 5825U BIOS show it at Auto
   for both ports. And which build of BIOS 0.33 is current: mine is dated
   02/06/2025, and one other owner's 0.33 is dated 01/28/2026. Is a newer
   BIOS available for SATA link training?
5. I bought this unit in Italy on <PURCHASE_DATE>. Please confirm warranty
   coverage and return shipping costs, and whether a replacement part can
   be shipped instead of returning the whole unit.

If you want a test run first, tell me which one and I will run it in a
planned window: the LED bay test, a single-variable drive and bay swap
with the pool exported, backplane photos with the board revision, or a
boot with libata.force=3:3.0G and a bracketed read test. I have a written procedure
ready and I will follow the steps you specify.

One identification problem on my side: the DMI serial fields on this unit
(system, baseboard, chassis) all read "Default string". I identify the
unit with the order invoice, a photo of the case label, and the system
UUID <HOST_UUID> in the attached bundle. Disk serials for all four drives
are in the bundle as well. Please assign a case number and tell me if you
need anything else.

Regards,
<YOUR_NAME>

Designed HTML rendering (MJML 5.4.1, strict validation): source
`/tmp/aoostar-email/aoostar-support-case.mjml`, compiled
`/tmp/aoostar-email/aoostar-support-case.html`, placeholders only.
The plain text above is the recommended format to send: support desks
file plain mail reliably, and nothing in the HTML version adds a fact.

## 5. NOT VERIFIED list

- **Physical bay number of `ata3` on this unit.** Linux names the port, not the
  bay; no enclosure service exists on this chassis, and the LED/blink test is
  still `BLOCKED` on a stopped-storage-guest window with the operator at the
  chassis. The "second bay from the top" alignment from the community thread
  is therefore `UNCONFIRMED` here.
- **Backplane as the cause on this unit.** Not opened, swapped, or measured on
  this host; the fault could still follow the drive, the connector, or the
  cable. Only the gated physical swap in
  [sata-link-recovery-plan.md](sata-link-recovery-plan.md) separates them.
- **Replacement outcome.** No replacement backplane has been fitted or measured
  here, and none is documented as arriving; whether a revised revision exists
  is question 2 above.
- **Intel variant behaviour.** Only the AMD variant is affected per community
  reports; Intel behaviour is not testable on this host.
- **Syslog alert delivery** of the host `disk-health` monitor (the alert is
  handed to syslog; delivery is not verified).

## 6. Annex: benchmark, per-boot timeline, external research (2026-12-11)

Collected read-only on `2026-12-11` (~09:03 +01:00) for this report: benchmark
reads are reads only, no write benchmark was run on the live pool. Host load
was high during the benchmark (load average ~23/29/61, guest running); the
sequential reads are disk-bound, but treat absolute numbers as indicative.

### 6.1 Sequential read benchmark (2048 MiB direct read per disk)

Command per disk: `ionice -c3 dd if=/dev/<DEV> of=/dev/null bs=1M count=2048
iflag=direct`, CRC/PHY counters read immediately before and after.

| Disk | Port | Throughput | CRC before -> after | ICRC before -> after | `ata3` exceptions during run |
|---|---|---|---|---|---|
| `<DEV_A>` | ata1 | 271 MB/s (7.93 s) | 0 -> 0 | 0 -> 0 | n/a |
| `<DEV_B>` | ata2 | 279 MB/s (7.69 s) | 0 -> 0 | 0 -> 0 | n/a |
| `<DEV_SUSPECT>` | ata3 | **136 MB/s (15.77 s)** | 7570 -> 7570 | 3206 -> 3206 | 0 |
| `<DEV_D>` | ata4 | 280 MB/s (7.66 s) | 0 -> 0 | 0 -> 0 | 0 |

Reading the table: the suspect disk delivers about half the sequential
throughput of the other three identical-model disks (all four drives share
model, firmware `SN04`, and healthy SMART). A single idle-priority sequential
read again added zero CRC on `ata3`, replicating the 20 GB idle result of
`2026-12-09`: errors grow under pool load, not under one idle sequential
stream. No benchmark was run under concurrent synthetic load on the live
pool; that remains gated.

### 6.2 Per-boot timeline (`journalctl -k`, by boot ID)

The current boot is not a training-at-boot failure. `ata3` trains at 6.0 Gb/s
at boot and only downshifts after an error burst; a 3.0 Gb/s step is visible
in the cascade but does not hold.

| Time (current boot) | Event |
|---|---|
| `2026-11-25 16:42:55` | `ata3: SATA link up 6.0 Gbps (SStatus 133 SControl 300)` |
| `2026-11-25 16:43:41` | First `ata3.00: exception` (`SErr 0x2c0100`), link retrains at 6.0 Gb/s |
| `2026-11-26 05:02:09` | Exception burst begins (`SErr 0xc0101`) |
| `2026-11-26 05:02:27` | First `SATA link up 3.0 Gbps (SStatus 123 SControl 320)` |
| `2026-11-26 05:02:48` | First `SATA link up 1.5 Gbps (SStatus 113 SControl 310)` - 21 s after the 3.0 step |
| whole boot | 3015 link-ups at 1.5 Gb/s, 4 at 3.0 Gb/s, 5 at 6.0 Gb/s; 3005 exceptions |

An earlier short boot on `2026-11-25` (~16:39) already shows `ata3` at 1.5 Gb/s
with 1 exception, so after the first degradation the link may also come up
slow on later boots. Whether a cold boot retrains 6.0 Gb/s first is `NOT
VERIFIED` without a new reboot, which stays gated.

### 6.3 SMART/PHY comparison, suspect vs healthy twin

`smartctl -l sataphy` on the suspect disk: ICRC `3206`, R_ERR device-to-host
data FIS `3239`, R_ERR device-to-host non-data FIS `1829`, COMRESET-induced
data FIS `3250`, host-to-device `0`. On a healthy identical disk (same model,
same firmware `SN04`): ICRC `0`, all R_ERR `0`, COMRESET count `9`. The
suspect disk SMART error log reports `No Errors Logged`, and its extended
self-tests end `Interrupted (host reset)` (twice) while the short test
completed without error - consistent with the link resetting mid-test, not
a media defect. Controller `0000:05:00.1` is an AMD FCH SATA (AHCI 1.0),
1022:7901 class, behind bridge `00:08.2`; `ahci.mobile_lpm_policy` reads `-1`
(kernel default), so the persisted `max_performance` is applied by the
runtime service described in section 2.

### 6.4 External research findings (owner reports; `NOT VERIFIED` on this host)

- **No public port-to-bay map found.** Searched the upstream thread, the
  OdinsEntropy passthrough-fix repository, and general web sources on
  `2026-12-11`: no reliable map confirms `ata3` as second bay from the top
  (`ata3` is a Linux port name, not a bay number - the same caution the
  search results repeat). Question 1 in section 3 stands.
- **No public revised-backplane revision identified.** Owner reports on the
  Unraid forum thread relay that AOOSTAR said the backplane cannot be
  upgraded (power-draw limit when four HDDs spin up) and that replacements
  were sent in individual cases; none of this names a revised board revision.
  Both Reddit threads cited in
  [sata-aoostar-response-analysis.md](sata-aoostar-response-analysis.md)
  returned empty on direct fetch (bot wall), so nothing here is quoted from
  them beyond what that analysis already recorded. Question 2 stands.
- **No WTR-specific permanent 3.0 Gb/s cap success found in public reports.**
  The `libata.force=<port>:<gen>` syntax is kernel-documented, and our own
  timeline (6.2) shows 3.0 Gb/s held for only ~21 s during the degradation
  cascade on this unit. A forced cap would prevent the 1.5 Gb/s step-down but
  may keep resetting under load; it remains a gated reboot test, not a
  validated fix. Some owners instead report `max_performance` alone stopping
  CRC growth; on this host it did not (section 2).
- **OdinsEntropy fix is a different fault.** That repository fixes CPU
  throttling when both controllers are passed through (bus-reset hangs the
  SMU), verified on a unit with BIOS `0.33` dated `01/28/2026`, drives
  detached. It says nothing about bays, backplane revisions, or CRC caps.
  The different BIOS build date for the same version number `0.33` is worth
  one line to AOOSTAR: which `0.33` build is current for this board?
- **Workaround of last resort (owner reports):** routing around the onboard
  SATA/backplane with an M.2 SATA adapter or external HBA, with separate
  drive power. Not tested here and not proposed in the email draft.

### 6.5 Deep online research (2026-12-11, primary sources read directly)

GitHub search (`gh search repos/issues/code` for AOOSTAR WTR SATA/backplane/
`libata.force`) returned no other issue or repository on this fault: the
realworldtec field-notes repo and the OdinsEntropy passthrough fix are the
only substantive hits, plus display/fan projects. The Rocky Linux WTR PRO
guide covers installation only. Everything below was read at the source,
not via search snippets, unless marked as such.

**Bay order (realworldtec/Aoostar-WTR `docs/hardware.md`): bay 1 is the
bottom bay, bay 4 the top; `sdX` follows SATA ports, not bays.** This pins
the numbering convention but still does not map `ata3` to a bay on this unit.
If SESNut (`second bay from the top`) and this convention both hold, the
suspect bay would be bay 3 - the same bay in their own CRC case:

- Their bay-3 drive built up thousands of CRC (SMART 199) under ShredOS burn-
  in with LPM on (`med_power_with_dipm`) and fell 6.0 -> 1.5 Gb/s; the other
  three stayed at 0. One-hour reads then showed no new errors on a known-good
  drive in bay 3 or on the suspect drive in bay 4, and the drive was replaced
  (successor certified clean with LPM off). Difference from this host: LPM
  was on during their failure and is persisted off here, yet `ata3` still
  downshifted - so `max_performance` is not sufficient on this unit, and
  their drives were 24/28 TB against our 14 TB.
- AOOSTAR confirmed to them a design limit on cold-boot inrush: the 120 W
  adapter cannot spin up four 28 TB drives at once (POST hang), the box is
  rated for drives up to 22 TB, and Seagate low-current spin-up (`ultra`)
  is their fix. Power-path design limits on this chassis are therefore
  documented with the manufacturer, in their own words to two owners.

**Unraid forum, thread 185123 (read directly, owner pras1011):** the SATA
backplane cannot take the power draw of four drives spinning up together
(server reboots, larger PSU does not help, AOOSTAR confirmed the power
restriction), and AOOSTAR told him the backplane cannot be upgraded. This
is a spin-up power fault, not our link fault, but it is a second direct
record of AOOSTAR confirming a backplane design limit and refusing a board
upgrade.

**Proxmox forum, thread 160039 (read directly):** the passthrough CPU-
throttling fault (different defect, same chassis). Reporting owners relay
that AOOSTAR is aware via Discord, and one rep statement that it `cannot
be and will not be fixed due to how APU is built`. Owner-relayed, not an
AOOSTAR publication; noted only as precedent for how this chassis's design
limits have been answered.

**BIOS settings dump (markuspabst/OptimizedAoostarWtrProBiosSettings,
5825U):** SATA Configuration offers `SATA Mode: AHCI`, per-controller
`SATA0/SATA1 Port0/Port1: Auto`, and `Aggressive SATA Device Sleep
Port0/Port1: Auto`. No per-port link-speed option appears in that dump.
Worth adding to the support questions: should Aggressive SATA Device Sleep
be Disabled on this board, given `max_performance` did not hold the link?

**Official AOOSTAR channels (aoostar.com, read directly 2026-12-11):**

- After-sales/returns email: `aoostar-shop@outlook.com` (Return & Warranty
  Policy page). This answers question 3's channel part: the draft in
  section 4 can be sent there today.
- Warranty: 12 months; 30-day returns; DOA report within 7 days. For a
  malfunction, AOOSTAR covers return shipping if the order is under six
  months old, the buyer pays beyond six months; returns must be requested
  by email first, nothing accepted unsolicited.
- Contact-information page lists a German address in Leverkusen - the only
  EU contact found. No Italy-specific channel, portal, or EU warranty terms
  were found on the official site; do not assume Italian consumer-law terms
  apply automatically to a direct aoostar.com purchase.
- Accessories collection lists only eGPU docks: no spare backplane or SATA
  board SKU exists in the store, consistent with prior research.
- Drivers page lists a `5825U WTR PRO BIOS` download (seen in search
  results; the page itself returned no readable content on fetch, so its
  version/date is `NOT VERIFIED`). Combined with the two different `0.33`
  build dates seen in the field (ours `02/06/2025`, OdinsEntropy's
  `01/28/2026`), which build is current remains an open question for
  support.

**Kernel syntax, verified at torvalds/linux `kernel-parameters.txt`:**
`libata.force=[PORT[.DEVICE]:]VAL` - PORT/DEVICE are decimal numbers
matching the ATA ID printed on the console, so the suspect port token is
`3` (`libata.force=3:3.0G`); forceable link speeds are `1.5Gbps` and
`3.0Gbps`. The staged libata downshift and read-only `sata_spd_limit`
remain as documented in sections 1-2 and
[ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md).

## Private-copy note

Host serials, disk serials, the system UUID, and the private host address
were collected read-only on `2026-12-11` and are held in the operator's
private copy (`/tmp/aoostar-support-private.md`, mode 600), never in Git. In
this public document they appear as `<HOST_SERIAL>`, `<HOST_UUID>`,
`<DISK_SERIAL_SUSPECT>`, and in the email draft also `<ORDER_NUMBER>`,
`<PURCHASE_DATE>`, and `<YOUR_NAME>`. Disk model and firmware are public
values and are stated openly. The
public document was privacy-scanned and its relative links verified before
the local commit; nothing was pushed, merged, posted, or sent.
