# AOOSTAR support email (final, sendable)

Canonical single copy of the support email for the WTR PRO `ata3` case.
This file is the one to send from: private values needed by support are
filled in (system UUID, all four disk serials, order #11423, purchase date
October 26, 2025; configuration as ordered: 64G RAM, 1T SSD, EU warehouse).
Home address, phone, payment details, and carrier tracking are deliberately
excluded: support does not need them to identify the order. LAN address and
hostname are excluded for the same reason. Designed rendering of this same text:
[aoostar-support-email.html](aoostar-support-email.html) (MJML source:
[aoostar-support-email.mjml](aoostar-support-email.mjml), same folder).
Evidence bundle: [aoostar-support-report.md](aoostar-support-report.md).

Operator decision recorded 2026-12-11: real serials and UUID are committed
in this file in the public repository, overriding the placeholder
convention used in the evidence report.

---

To: aoostar-shop@outlook.com
Cc: support@aoostar.shop
Subject: WTR PRO 5825U support case: ata3 at 1.5 Gb/s with CRC errors (order #11423)

Hello AOOSTAR support team,

I bought a WTR PRO with the Ryzen 7 5825U (order #11423). I would
like to open a support case for a SATA port fault. This email is long
because I measured the fault before writing, and I would rather answer the
usual questions now than trade messages for a week.

Unit and drives. AMD Ryzen 7 5825U (8 cores, 16 threads), TianBei WTR PRO,
AMI BIOS 0.33 dated 02/06/2025, 62 GiB RAM. Two AMD FCH SATA controllers in
AHCI mode: 05:00.0 drives ata1 and ata2, 05:00.1 drives ata3 and ata4.
Four identical data disks, Seagate Exos X16 ST14000NM001G-2KJ103, 14 TB,
firmware SN04, 7200 rpm, in a TrueNAS pool under Proxmox VE 9.3.1 (kernel
7.0.14-30-pve). The drive on ata3 (host2, port 1 of 05:00.1, serial
ZL283M14) negotiates 1.5 Gb/s. The other three run at 6.0 Gb/s.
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
   this fault under warranty? And if a replacement board does not resolve
   it, please confirm the next remedy (replacement unit or refund) in
   advance, so the case does not restart from zero.
3. Is a forced 3.0 Gb/s cap, libata.force=3:3.0G, validated or supported on
   the AMD WTR PRO? On this unit 3.0 Gb/s held for about 21 seconds during
   the November cascade, which is why I want your position before I reboot
   a live pool with that parameter.
4. Two BIOS questions. Should Aggressive SATA Device Sleep be set to
   Disabled on this board? Field dumps of the 5825U BIOS show it at Auto
   for both ports. And which build of BIOS 0.33 is current: mine is dated
   02/06/2025, and one other owner's 0.33 is dated 01/28/2026. Is a newer
   BIOS available for SATA link training?
5. I bought this unit in Italy on October 26, 2025, shipped from your EU
   warehouse (64G RAM, 1T SSD configuration). That puts the purchase
   inside the two-year minimum legal guarantee period for EU consumers.
   Please confirm coverage under that guarantee or your 12-month policy,
   who bears return shipping, and whether a replacement part can be
   shipped instead of returning the whole unit.

If you want a test run first, tell me which one and I will run it in a
planned window: the LED bay test, a single-variable drive and bay swap
with the pool exported, backplane photos with the board revision, or a
boot with libata.force=3:3.0G and a bracketed read test. I have the
procedure written down and I am not asking you to approve my wording, only
the steps.

One identification problem on my side: the DMI serial fields on this unit
(system, baseboard, chassis) all read "Default string". I identify the
unit with the order invoice, a photo of the case label, and the system
UUID 03000200-0400-0500-0006-000700080009 in the attached bundle. Drive serials by port: ata1 ZL2Q4STM, ata2 ZL2Q519L, ata3 ZL283M14
(suspect), ata4 ZTM0D5HG. I can attach the order confirmation for #11423 as
proof of purchase, and send full smartctl output for the suspect drive and
one healthy drive, a journal extract, photos of the unit, and backplane
photos after a planned power-down. Please assign a case number and tell me if you
need anything else.

Regards,
Emanuele Andrisani
