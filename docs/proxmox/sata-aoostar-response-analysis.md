# AOOSTAR community response analysis: `ata3` SATA downgrade

Status: offline documentation only, dated `2026-12-11`. No host change, reboot,
disk swap, LED test, support-case submission, or external post was made for
this analysis.

| Item | Value |
|---|---|
| Local issues | [#25](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/25), [#19](https://github.com/darkrei08/proxmox-remote-operations-playbook/issues/19) |
| Our evidence base | [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md), [sata-link-recovery-plan.md](sata-link-recovery-plan.md), [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md) |
| Upstream issue | [realworldtec/Aoostar-WTR#1](https://github.com/realworldtec/Aoostar-WTR/issues/1), opened `2026-12-09` |
| Redaction | No host serial, disk serial, or private address is included; values still to collect are marked as such |

## 1. The community response, in brief

SESNut (comment `2026-12-11` on
[realworldtec/Aoostar-WTR#1](https://github.com/realworldtec/Aoostar-WTR/issues/1#issuecomment-7612649885))
says the backplane is a separate replaceable board, AOOSTAR sent replacements
to affected owners, it does not fix the fault because it is an engineering
error, it is always the second bay from the top, and only the AMD version is
affected while Intel is unaffected. In short: "It doesnt fix anything because
its an engineering error."

## 2. Alignment with our measured evidence

| Claim from the response | Our measured evidence | Verdict |
|---|---|---|
| One bay/port is affected | `ata3` is port 1 of controller function `05:00.1` and is the only link at `1.5 Gb/s`, with `UDMA_CRC_Error_Count` growth; the other three links are at `6.0 Gb/s` with zero CRC growth | `PASS` - aligns with a single-port fault |
| Only the AMD version is affected | This host is the AMD Ryzen 7 5825U variant | `PASS` for variant match; Intel behaviour is `NOT VERIFIED` and not testable on this host |
| Always the second bay from the top | The physical bay number of `ata3` is `NOT VERIFIED` in our docs; Linux names the port, not the bay, and the LED/blink test is still pending in [sata-link-recovery-plan.md](sata-link-recovery-plan.md) | `UNCONFIRMED` |
| Backplane is a separate replaceable board | Not opened or verified on this host; our plan only records that no spare backplane SKU was found in the public accessories catalogue | `NOT VERIFIED` on this host |
| Replacement backplanes do not fix it | Owner report from the upstream thread; no replacement has been fitted or measured here | `NOT VERIFIED` on this host |

What would confirm the second-bay claim: the Phase 2 LED/blink test in
[sata-link-recovery-plan.md](sata-link-recovery-plan.md) (pool exported, storage
guest stopped, host still up, read each disk and record which bay flashes), or
the powered-off cable trace, showing that the suspect disk on `ata3` sits in
the second bay from the top. Until that test is run and recorded outside Git,
second-bay-from-top alignment stays `UNCONFIRMED`, however well the other rows
align.

## 3. External corroboration

Owner reports only; none of the Reddit evidence below is `VERIFIED` on this
host.

- Reddit r/homelab thread on WTR SATA ports dying, where the fault follows the
  bay and a replacement backplane may not resolve it:
  <https://www.reddit.com/r/homelab/comments/1y3f6et/my_aoostar_wtrs_sata_ports_are_dying_and/>
- Reddit r/MiniPCs thread on AMD WTR SATA read issues, where
  `libata.force=nolpm` stopped CRC growth for some owners while links stayed
  at `6 Gb/s`:
  <https://www.reddit.com/r/MiniPCs/comments/1nwxxwz/sata_read_issues_with_aoostar_wtr_amd_version/>
- Kernel `libata.force` documentation:
  <https://www.kernel.org/doc/html/latest/admin-guide/kernel-parameters.html>

## 4. Ranked solution candidates

| Rank | Candidate | Gate | Cost | Risk | Evidence it produces |
|---|---|---|---|---|---|
| (a) | Stay at `1.5 Gb/s` with `max_performance` (current state). Idle 20 GB direct read added zero CRC; CRC grew under load. Throughput cost falls only on that disk | None; no action | None | Known: reduced throughput on one disk; CRC growth under load is monitored by host `disk-health` | Continued CRC-delta monitoring is the evidence; no new throughput data |
| (b) | Boot cap with `libata.force=3:3.0G` on `ata3` (port token to verify on the host before use, per [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md)); the only candidate that recovers throughput without hardware change | `BLOCKED`: operator approval plus a stopped-storage-guest window; reboot test procedure already documented in [ata3-3gbps-test-evidence.md](ata3-3gbps-test-evidence.md) | One reboot and a bracketed 20 GB read test | A marginal link at `3.0 Gb/s` may reset under I/O and suspend the live pool; reversible by removing the parameter and rebooting | Whether `ata3` is stable at `3.0 Gb/s`: CRC/PHY counter deltas across the test read |
| (c) | Physical disk/bay swap to prove whether the fault follows the bay | `BLOCKED`: Phase 2/3 of [sata-link-recovery-plan.md](sata-link-recovery-plan.md) - pool export, stopped guest, operator at the chassis | One power-down window with mutual swap and Phase 5 workload | Pool import and guest-start hazards covered by the plan invariants; no hot-plug | Decisive split: fault follows bay (backplane/cable) vs follows drive (drive interface) |
| (d) | Replacement backplane via an AOOSTAR support case | Support reply first (section 5); expect a same-board, no-fix replacement per SESNut unless a revised revision exists | Support-case time and parts handling; downtime to fit the board | New board may perturb all four links; reseating is its own work unit in the plan | Whether a revised board revision exists, and whether the fault changes on a different board |
| (e) | Move the suspect disk permanently to a healthy bay, or accept one bay unused | `BLOCKED`: gated pool change with export/stopped guest, as in (c) | One power-down/pool-change window; possible loss of one bay's capacity if left unused | Permanent topology change must keep guest config invariants; leaving a bay empty proves nothing about the bay | Long-run CRC/link behaviour of the disk in its new permanent bay |

## 5. Support request already sent

On `2026-12-11` the operator account commented on
[realworldtec/Aoostar-WTR#1](https://github.com/realworldtec/Aoostar-WTR/issues/1#issuecomment-7613519350)
asking: confirmation of the bay-numbering map for `ata3`; whether a revised
backplane revision exists or replacements are the same board; the official
Italy/EU support channel and the evidence bundle wanted; and whether AOOSTAR
has validated a `3.0 Gb/s` `libata.force` cap on the AMD board.

Next step on reply: open the formal support case with the evidence bundle -
host serial (`<HOST_SERIAL: to-collect>`), disk serials
(`<DISK_SERIALS: to-collect>`), BIOS version (`<BIOS_VERSION: to-collect>`),
kernel/dmesg extract, CRC delta over a known interval, and backplane photos.
No serial is recorded in this document.

## 6. Decision rule

If support confirms an engineering error with no revised board, the default
remains (a) now, and (b) is proposed to the operator as the only throughput
recovery. Do not reboot, swap, or move disks without operator approval.
