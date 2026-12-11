# Optimization benchmark: coherent before/after design (issue #36, Ticket L)

Status: **DESIGN ONLY, with one executed read-only baseline**. No heavy
benchmark was executed for this ticket: no `fio` hammering, no OCR or
synthetic load beyond the profiles defined below, no multi-hour run, no
host or guest mutation. **P0 busy-window executed 2026-12-11** (dated
subsection in section 1): a read-only light sample under the stated busy
conditions; it is **not** a quiet-host/idle P0. Quiet-host P0 is still
`NOT RUN`, profiles P1-P4 are `NOT RUN`, and every B arm in section 4 is
`NOT RUN` until its change is separately approved and applied. This
document defines the one coherent before/after measurement for the gated
changes charted in [host-optimization-audit.md](host-optimization-audit.md);
it adds no new change proposal and authorizes none.

Relationship to [benchmark-plan.md](benchmark-plan.md): that plan remains the
general rulebook (one change at a time, baseline first, warm-up discarded,
aborted runs never averaged). Where this ticket defines tighter caps or a
smaller profile set, this document governs the optimization before/after for
Tickets D-K items; the S1-S8 scenario list is superseded for that purpose by
profiles P0-P4 below. Issue #36 also names boot time and restore drill as
evidence lines: boot time is **NOT RUN** (no boot was induced or timed in
waves A-K) and the one timed restore drill already executed is recorded in
section 1 as a dated fact, not re-run here.

Baseline sources, all read-only light samples from waves A-K on 2026-12-10
(host clock, +01:00 unless UTC is stated): [guest-inventory.md](guest-inventory.md)
(Gate 3, daytime), [memory-and-swap-policy.md](memory-and-swap-policy.md)
(16:14-16:16 host samples and the Wave F section, 21:29-21:31),
[truenas-arc-analysis.md](truenas-arc-analysis.md) (Wave D, 20:06:33Z-20:08:08Z),
[guest-rightsizing.md](guest-rightsizing.md) (Wave E, 21:19),
[cpu-ksm-assessment.md](cpu-ksm-assessment.md) (Wave H, 21:52-21:53),
[thin-pool-reconciliation.md](thin-pool-reconciliation.md) (Wave I, 17:01-17:02
and 22:07-22:10), [retention-classification.md](retention-classification.md)
(Wave G, 2026-12-10), [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)
(Waves A/B), [pbs-restore-drill.md](pbs-restore-drill.md) (Gate 2A/2B, A1, A3),
and [agent-admission-control.md](agent-admission-control.md) (Wave C spec).
No fresh host sample was taken for Ticket L: this worktree session held no
usable host alias (repository values are placeholders by design), and no
endpoint was guessed. The "now" date-stamp is therefore the wave date,
2026-12-10; every arm must re-sample at its own pre-flight (section 5)
before any before/after claim.

## 1. Baseline table (before-state, dated, sourced)

All waves sampled a host **under active agent load**, at different times and
loads. There is no true idle sample in waves A-K: the idle-ish column below
is the quietest observed class, honestly labelled. Numbers are kept per
source and never averaged across unlike windows.

| Signal | Before-state value / class | Source (doc, date/time) |
|---|---|---|
| Platform | AOOSTAR WTR Pro class, Ryzen 7 5825U 8C/16T, 62.22 GiB RAM, PVE 9.3.1, kernel `7.0.14-30-pve`, 13 running guests (11 LXC + 2 VMs) in Wave E/F counts | host-optimization-audit; Wave E 2026-12-10 21:19 |
| `MemAvailable` (quietest observed, still agent load) | 16.83 GiB at 16:14:36, 16.69 GiB at 16:15:30 | memory-and-swap-policy dated section, 2026-12-10 |
| `MemAvailable` (evening agent load) | 11.48/11.39 GiB (Wave F pair); 11.04 GiB (Wave E); 10.28-10.63 GiB across Wave D window; 11.34-11.52 GiB at Gate 2B hard gates | memory-and-swap-policy Wave F; guest-rightsizing; truenas-arc-analysis 20:06-20:08Z; pbs-restore-drill section 10, all 2026-12-10 |
| `MemAvailable` excursion | 8.1-8.5 GiB at 19:26-19:28, re-sampled 6.1-7.5 GiB minutes later (below the 8 GiB PBS gate) | pbs-restore-drill section 9, 2026-12-10 |
| True idle `MemAvailable` | `NOT VERIFIED` — no idle-window sample was taken in waves A-K | Wave F status; Wave H workload note |
| Swap occupancy | 16.00 GiB disk swap, 15.997 GiB used (99.99%, 2.2 MiB free) at 16:14; 15.97 GiB used, about 31 MiB free at 21:29-21:31; about 14 MiB free at 21:19 | memory-and-swap-policy dated + Wave F; guest-rightsizing, 2026-12-10 |
| Swap traffic class (`si`/`so`) | Near zero: 127 s delta `pswpin` +84 pages (0.66/s), `pswpout` +0; live `vmstat` `si` 0 in almost every second (isolated 16-32 KiB/s), `so` 0 throughout. Occupancy, not traffic, is the condition | Wave F, 2026-12-10 21:29-21:31 |
| Memory PSI now | `some`/`full` avg10/60/300 all 0.00 in dated, Wave E, Wave F and Wave D samples | memory-and-swap-policy; guest-rightsizing; truenas-arc-analysis, 2026-12-10 |
| Memory PSI cumulative | `full` 8.505e9 us = 2.36 h since boot (16:14 sample), 2.37 h at 21:29; `some` 2.63 h. Past stalls exist; no timestamp, no attribution to current windows | memory-and-swap-policy dated + Wave F |
| IO / CPU PSI now | IO `some` avg300 0.00 (avg10 0.03-0.08 in some samples); CPU `some` avg300 2.54 (16:15), 3.3-3.9 (Wave F), 2.43 (Wave H); one busy-evening CPU `some` avg10 21.21 | memory-and-swap-policy; cpu-ksm-assessment 21:52, 2026-12-10 |
| Load average (16 CPUs) | 8.42/7.51/7.77 (16:14); 9.50/9.86/11.06 (Wave E); 7.6-10.3 (Wave F windows); about 5-7 (Wave H); 11.93-12.55 at Gate 2B; evening peaks 22-24 recorded at Gate 2B refresh/A3 | dated section; guest-rightsizing; Wave F; cpu-ksm-assessment; pbs-restore-drill sections 7/10, 2026-12-10 |
| CPU temp (`k10temp` Tctl) | 64 C then 65 C (collector runs); 67.8 C then 66.6 C at load about 5-6 (Wave H). Collector WARN line is 60 C: permanent WARN noise, not a hardware limit | disk-health-deployment-evidence Waves A/B; cpu-ksm-assessment, 2026-12-10 |
| NVMe temp | 35 C composite (collector); 35.9 C (Wave H sample 1) | disk-health-deployment-evidence; cpu-ksm-assessment, 2026-12-10 |
| HDD temps | 34-37 C across 4 disks (SMART 194, collector runs). Attribute 190 device Min/Max history 30-43 C is lifetime history, not a current reading | disk-health-deployment-evidence Wave B, 2026-12-10 |
| GPU edge temp | 56-57 C (collector); 55.0 C (Wave H sample 1) | disk-health-deployment-evidence; cpu-ksm-assessment, 2026-12-10 |
| Thin pool | 816 GiB pool; data 75.02% (audit batch), 75.05% (2026-12-10 12:45-12:50), 75.06% (17:01), 75.16% (22:07), all reproduced; metadata 2.66% in every reproduced read. The 81.95% reading of 2026-12-08 was **not reproduced** and is `NOT VERIFIED`, excluded from trends | thin-pool-reconciliation sections 1-2 + Wave I, 2026-12-10 |
| VG free | 8.00 GiB of 953 GiB VG, unchanged across all reproduced readings (pool-internal unallocated about 203-204 GiB is a separate figure) | thin-pool-reconciliation sections 1, 4 + Wave I |
| ARC inside NAS guest | size 17.69 GiB, target `c` 18.86 GiB (93.8%), `c_max` 21.85 GiB, module param 24.00 GiB (25,769,803,776 B); data 14.37 GiB, metadata 2.56 GiB. Gate 3 daytime read: size 18.48 GiB, `c` 18.78 GiB — same-evening sample difference, Wave D governs | truenas-arc-analysis Wave D 2026-12-10 20:06-20:08Z; guest-inventory Gate 3 |
| ARC hit classes (since boot, 15.18 d) | Overall 99.84%; demand data 99.65%, demand metadata 99.997%, prefetch data 40.3%; ghost hits 0.02% of hits; `deleted` 3,184,672 since boot, unchanged over the 94 s window | truenas-arc-analysis Wave D |
| L2ARC byte return | 26.27 GiB read back / 331.70 GiB written since boot = **7.9% byte return** (12.6 B written per byte read); lookup hit ratio 46.3%; writes average 21.85 GiB/day, reads 1.73 GiB/day (15.18 d averages, include initial fill) | truenas-arc-analysis Wave D |
| Guest RAM configured vs observed (running) | Configured sum 99.42 GiB (159.8% of RAM); leaf resident sum 54.23 GiB (16:15 read) to 54.44 GiB (21:19); leaf swapped sum 15.03 to 14.99 GiB; resident+swapped demand 69.26-69.43 GiB | memory-and-swap-policy dated guests table; guest-rightsizing Wave E, 2026-12-10 |
| Largest guest classes | NAS VM: 23.44 GiB configured (balloon 0), resident 14.42 GiB (16:15) / 14.10 GiB (21:19), swapped 1.93 / 2.59 GiB. Agent-pool protected guest: 37.61 GiB configured, resident 28.30 / 29.91 GiB, swapped 10.20 / 9.59 GiB (host-level leaf only, inside `NOT VERIFIED` by boundary) | memory-and-swap-policy; guest-rightsizing |
| Backup last-run class | Enabled 02:00 `vzdump` to PBS: 2026-12-10 run 02:00:06-02:49:05 (49.0 min) and 2026-12-09 run (66.9 min) both ended **job errors**: 27 of 28 guests OK, 1 guest failed instantly on a stale `backup` lock from 2026-12-08. GC 03:00 OK (about 20 min, 0 pending), prune 03:30 OK. Class: partial failure, not a clean pass; lock removal is a separate gated proposal, `NOT RUN` | pbs-restore-drill section 8 (A1), 2026-12-10 |
| PBS verify status | Exactly one job configured: `weekly-verify`, `Sun 05:00`, ignore-verified true, outdated-after 30, read-threads 1, verify-threads 4. **Configured, never run**: 0 snapshots verified by Gate 2A; first scheduled run 2026-12-13 05:00 if unchanged | pbs-restore-drill sections 6, 9, 2026-12-10 |
| Restore drill (executed once, for context) | Gate 2B PASS 2026-12-10: timed restore 13.71 s to thin target, disconnected boot, sentinel MATCH, guest destroyed and verified absent. One-time approval; proves one small-guest restore inside the single-host failure domain only | pbs-restore-drill section 10, 2026-12-10 |
| Disk-health CRC class | Suspect disk cumulative 7,570; +85 vs the 2026-12-08 baseline in the 17:53 run, +0 at the 19:12 re-run; other 3 disks +0; reallocated/pending 0 on all 4. CRC delta "today" is the pre-flight read from the collector log (section 5), never a fresh SMART write | disk-health-deployment-evidence Waves A/B; pbs-restore-drill section 6 |
| Governor / KSM state | `performance` governor + `performance` EPP on all 16 policies; available governors `performance powersave` only. KSM `run=0` at Wave H table samples inside `ksmtuned` 0/1 oscillation; sharing stock 6.24 GiB arithmetic (7.64 GiB kernel `general_profit`), `pages_sharing` flat about 2.141-2.146M in on-phases | cpu-ksm-assessment Wave H, 2026-12-10 |
| Docker-host guest journald (Wave G P1 baseline) | 0.07 GiB used, distro defaults only (no `SystemMaxUse`/`RuntimeMaxUse`/`MaxRetentionSec`): `UNBOUNDED` by config, sink for 16 services / 40 containers' logs | retention-classification section 2, 2026-12-10 |
| Admission decisions today | NOT APPLICABLE: admission is implemented off-by-default in its owning repo (per Ticket L brief; playbook spec in agent-admission-control.md Wave C) and is not activated on this host. No admission log exists to baseline | agent-admission-control.md OPS-20 rollout; this ticket |

Reading rules for this table: configured RAM is a ceiling sum, never usage;
resident and swapped are leaf cgroup figures (one owner per page, never add
QEMU RSS on top); cumulative PSI totals prove past stalls and attribute
nothing to current windows; the 81.95% thin reading and all `NOT VERIFIED`
items above are excluded from every trend and days-to-full estimate.

### P0 executed 2026-12-11 — busy-window baseline (read-only)

Append-only dated record. This subsection does not edit or replace the
2026-12-10 baseline table above. Master-collected by host ssh,
2026-12-11 10:00 CET, read-only. **Busy-window caveat: this is NOT a
quiet-host baseline.** Label it `busy-window P0` everywhere it is cited;
the quiet-host/idle P0 defined in section 2 is still `NOT RUN`.

| Signal | Busy-window P0 value (2026-12-11 10:00 CET) |
|---|---|
| Condition | **BUSY window**: host up 15d17h; load average 23.60 / 18.84 / 19.67; 6 logged users; multiple agent sessions active; `vmstat` cpu idle 0-2%. Baseline honesty: this is NOT a quiet-host baseline; label `busy-window P0` |
| Memory (`free -m`) | MemTotal 63715 MiB; used 59145 MiB; free 852 MiB; buff/cache 7790 MiB; available 4570 MiB |
| Swap | Total 16383 MiB, used 16383 MiB, free ~0 (184 KiB); single swap partition prio -1, 100% used. `vmstat 1s x4`: si 0-66 KiB/s, so 0-103 KiB/s (swap FULL but near-zero swap traffic in the sample) |
| PSI (host) | Memory `some` avg10=0.08 avg60=0.16 avg300=0.22; io `some` avg10=1.14 avg60=0.50 avg300=0.44, `full` ~0; cpu `some` avg10=23.91 avg60=21.40 avg300=17.00 |
| Thin pool / VG free | data_percent 75.38, metadata_percent 2.67 (2026-12-11) vs 75.06/2.66 (2026-12-10); VG free 8.00 GiB of 952.87 GiB. Two points ~1 day apart: days-to-full still NOT ESTIMABLE (do not project) |
| CPU governor / KSM | `performance` (policy0 sampled; #33 recorded `performance` on all policies). KSM run=1 (`ksmtuned`) |
| Host ZFS ARC | `zfs_arc_max=0` (default); host ARC size ~49 KiB because no pools live on the host (NAS pool is inside `<truenas-vm>`) |
| TrueNAS VM pools (guest agent) | main pool 50.9T size, 3.99T alloc, 7% cap; boot-pool 31G, 23.0G alloc, 74% cap |
| Guests running at sample time | truenas VM + windows VM; LXC pihole1, ts1, degoog, cloudflared, dockge-role docker host, app guests, apt-cacher-ng, zot-registry, herdr, setup-ai-debian-test, pbs (full list in [guest-inventory.md](guest-inventory.md); no IDs recorded here) |

Recorded verdict for this sample: **P0 executed (busy-window)**,
2026-12-11. It does not satisfy the idle definition in section 2 (agent
sessions were active), so it must never be cited as a quiet-host or true
idle baseline. Quiet-host P0: `NOT RUN`. Profiles P1-P4: `NOT RUN`.
Every B arm in section 4: `NOT RUN`.

### Per-guest resource snapshot 2026-12-11 — instantaneous (busy window)

Append-only dated record, 2026-12-11 midday. Master-collected read-only
(`pvesh /cluster/resources`, ~12:20 CET, busy window), top 14 running
guests sorted by CPU descending. This is an **instantaneous snapshot**,
not peaks over time: measured RRD peaks for the four dominant guests
follow the snapshot table below; the remaining guests' peaks remain
`NOT RUN` (fog, section 6). Role labels use only the placeholders
vocabulary of [guest-inventory.md](guest-inventory.md) and
[service-dependency-graph.md](service-dependency-graph.md); no guest
IDs, addresses, or hostnames are recorded. A row is mapped to a role
only where (type, configured memory) is unique for that type in the
2026-12-10 running-guest inventory
([gate3-readonly-inventory.md](gate3-readonly-inventory.md), corroborated
by [guest-rightsizing.md](guest-rightsizing.md)); every other row is
labelled `unmapped` where its (type, configured memory, uptime) tuple
does not pin a single role. Row 1 is therefore identified, not guessed:
`lxc` at 38512 MiB matches exactly one running guest in those docs.

| # | Type | CPU | Mem used / configured (MiB) | Uptime | Role (match basis) |
|---|---|---|---|---|---|
| 1 | lxc | 74.9% | 24368 / 38512 | 15d | Protected Herdr guest (agent-pool) — only 38512 MiB `lxc` |
| 2 | qemu | 14.4% | 3235 / 8192 | 13d | Windows test VM — only 8192 MiB `qemu` |
| 3 | qemu | 3.7% | 21007 / 24000 | 15d | `<truenas-vm>` — only 24000 MiB `qemu` |
| 4 | lxc | 0.8% | 890 / 16256 | 10d | `<docker-host>` — only 16256 MiB `lxc` |
| 5 | lxc | 0.4% | 29 / 512 | 15d | unmapped lxc guest (512 MiB shared by 3 running `lxc` guests) |
| 6 | lxc | 0.4% | 40 / 2048 | 15d | unmapped lxc guest (2048 MiB shared by 4 running `lxc` guests) |
| 7 | lxc | 0.3% | 29 / 512 | 15d | unmapped lxc guest (512 MiB shared by 3 running `lxc` guests) |
| 8 | lxc | 0.2% | 37 / 2048 | 2d | unmapped lxc guest (2048 MiB shared by 4 running `lxc` guests) |
| 9 | lxc | 0.2% | 79 / 1024 | 5d | unmapped lxc guest (1024 MiB alone does not pin a role: no per-guest uptime for the candidate role is recorded in the inventory docs) |
| 10 | lxc | 0.1% | 17 / 2048 | 13d | unmapped lxc guest (2048 MiB shared by 4 running `lxc` guests) |
| 11 | lxc | 0.1% | 885 / 4096 | 10d | unmapped lxc guest (two 4096 MiB rows in this snapshot vs one 4096 MiB running `lxc` guest in the 2026-12-10 inventory: ambiguous) |
| 12 | lxc | 0.0% | 43 / 2048 | 15d | unmapped lxc guest (2048 MiB shared by 4 running `lxc` guests) |
| 13 | lxc | 0.0% | 17 / 512 | 13d | unmapped lxc guest (512 MiB shared by 3 running `lxc` guests) |
| 14 | lxc | 0% | 0 / 4096 | 0d | unmapped lxc guest (two 4096 MiB rows in this snapshot vs one 4096 MiB running `lxc` guest in the 2026-12-10 inventory: ambiguous) |

Observation at sample time: one LXC guest dominates CPU (74.9%) and
memory footprint (24368 of 38512 MiB allocated; 38512 MiB = 37.6 GiB
configured); the two VMs are modest (14.4% and 3.7% CPU); every other
row in this top-14 sample is below 1% CPU. This says nothing about
peaks over time; measured RRD peaks for the four dominant guests are
recorded in the dated record immediately below.

#### Per-guest RRD peaks 2026-12-11 — cf=MAX (busy window)

Append-only dated record, 2026-12-11 ~13:2x CET. Master-collected
read-only (`pvesh rrddata`, busy window load ~27). RRD `cf=MAX` over
the hour/day windows as labelled; these are peaks of period averages,
not instant peaks. Role mapping is the same (type, configured memory)
mapping as the snapshot table above; no guest IDs, addresses, or
hostnames are recorded.

| Role | Type / configured (MiB) | Hour MAX cpu | Hour MAX mem (MiB) | Day MAX cpu | Day MAX mem (MiB) |
|---|---|---|---|---|---|
| Protected Herdr guest (agent-pool) | lxc / 38512 | 83.5% | 27004 | 95.0% | 30548 |
| Windows test VM | qemu / 8192 | 17.8% (60 samples) | 3281 (60 samples) | not recorded | not recorded |
| `<truenas-vm>` | qemu / 24000 | 4.9% (60 samples) | 18977 (60 samples) | not recorded | not recorded |
| `<docker-host>` | lxc / 16256 | 8.0% | 1434 | 18.5% | 2057 |

Interpretation: the agent-pool guest is the host's dominant load (day
peak 95.0% cpu, 30548 MiB, ~30 GiB mem), consistent with load averages
20-30 while all other measured guests stay <=18.5% cpu in their recorded
windows (`<docker-host>` day peak 18.5%; Windows test VM and
`<truenas-vm>` hour peaks 17.8% and 4.9%). The remaining guests' peaks
remain `NOT RUN` (all <1% instantaneous at snapshot).

## 2. Workload profiles (comparable, repeatable)

One coherent profile set replaces the S1-S8 list for optimization
before/after. Every profile runs under the same safety caps and the same
sampler (section 3). A profile run is **observation** unless it says it
induces load; induced load exists only in P2 and only inside the caps.

### Common safety caps (abort beats completion)

Abort the run immediately and record it `ABORTED (<reason>)` — never average
an aborted run into a result — on any of:

- `MemAvailable` below 6 GiB at any sample (tighter than the admission Stop
  line of 4 GiB and the Wave F benchmark line; chosen for this design).
- Thin-pool data at or above 85% (the admission Throttle row), or metadata
  at or above 60%.
- Memory PSI `full` avg300 above 5%.
- Any temperature class above 85 C (CPU package class per Wave H; the
  collector's uniform 60/70 pair is recorded as-is but is not the abort
  line).
- Any OOM kill, guest stall report, NFS client timeout, or `dmesg`/journal
  I/O error during the window.

### P0 — Idle observation (10 min)

- Duration cap: 10 min, plus a 2 min unrecorded settle.
- Load: none induced. No agent launch, no backup, no `apt`, no guest start
  or stop. Other host use is recorded from load/`vmstat` and disqualifies
  the run as "idle" if an agent burst or backup overlaps (record as P1
  instead, honestly).
- Purpose: the missing true-idle baseline of section 1; reference arm for
  the Wave H governor trial and for pre-flight state in every other arm.
- Execution record: **busy-window P0 executed 2026-12-11** (section 1 dated
  subsection). That run had multiple agent sessions active, so it is NOT
  this idle P0; label it `busy-window P0`. Quiet-host P0 remains `NOT RUN`.
- Repeat: minimum 2 runs per arm (section 5).

### P1 — Normal guest/Docker activity (30 min)

- Duration cap: 30 min.
- Load: normal production use only — running guests, Docker services, NAS
  client traffic as they occur. Nothing is induced, started, or queried
  inside guests beyond the read-only sampler. Record load average class so
  a quiet and a busy P1 are never compared as if equal.
- Purpose: the representative arm for ARC (Wave D), right-sizing (Wave E),
  journald cap (Wave G P1) and pool alerting read-outs (Wave I).

### P2 — Agent burst, fixed synthetic (15 min hard cap)

- Concurrency: exactly **6** parallel Pi sessions, the Wave C global cap
  (`ADM_GLOBAL_MAX_ACTIVE = 6`), all `MEDIUM` footprint class (1.0 GiB
  launch estimate each; 6 GiB reserved estimate against the 8 GiB agent-pool
  reserve). Never 8: the older benchmark-plan S5 count of 8 is superseded by
  the admission cap. If admission is not activated (today's state), the
  operator enforces the count of 6 manually and records that enforcement
  was manual; launches stop at the first common safety cap above.
- Task (fixed, read-mostly, identical every run): each session reads the
  same repository documentation set and answers from it; no host mutation,
  no build, no package install, no guest exec. Wall-clock per session and
  completion count are the user-facing numbers.
- Duration cap: 15 min wall clock hard stop per run; sessions still running
  at the cap are terminated by the benchmark operator as logged teardown
  (never a policy kill) and recorded as unfinished.
- Purpose: reference arm for right-sizing and conditional zswap; latency
  arm for the governor trial. Warm-up: one discarded warm-up run before the
  measured runs of each arm.

### P3 — Backup window observation (scheduled 02:00 run only)

- Duration cap: the scheduled run's own length (49.0 min on 2026-12-10;
  record actual start/end). No extra backup is started for measurement.
- Load: the enabled 02:00 `vzdump` job plus whatever follows in the
  03:00 GC / 03:30 prune chain, observed read-only. P3 is never combined
  with P2 or P4 in the same window.
- Purpose: covariate arm — ARC trial soak must include backup windows
  (section 4), and right-sizing of the Docker host must soak through one
  backup window before any deeper cut (Wave E). Record per-guest-class
  completion class (OK / locked / failed) from task logs, never guest IDs.
- Note: until the stale-lock proposal of pbs-restore-drill section 8 is
  separately approved and executed, P3 is expected to record the known
  27-of-28 partial class; a clean 28-of-28 run is a change result, not a
  baseline assumption.

### P4 — NAS bounded probe (read/write, role dataset only)

- Duration cap: 10 min total per run; total data touched capped at
  4 GiB written and 8 GiB read, whichever binds first.
- Target role only: one designated scratch file on a backup-role dataset
  class of the NAS guest (the hypervisor-backup or backup-appliance NFS
  dataset role), created and deleted inside the trial's own approval gate.
  No production share, no media share, no dataset property change.
- Shape, fixed every run: (a) sequential read, 1 MiB blocks, over the
  scratch file; (b) sequential write of the same bounded size class;
  (c) random read/write 70/30 at 4 KiB and 128 KiB block classes
  (`fio randrw` shape from truenas-arc-analysis). Tool presence
  (`fio`, `iostat`) is checked read-only at pre-flight; if absent, the run
  is `NOT RUN (tool absent)` — nothing is installed for a benchmark.
- Purpose: reference arm for the ARC trial latency/throughput clauses and
  for any future discard observation (Wave I), where pool data% before and
  after one known approved free-space event is the measured pair.

## 3. Metric set per profile

Same sampler, every profile, every arm. Samples every 60 s unless a metric
says otherwise; rates are deltas over the stated window, never lifetime
averages presented as current rates.

| Metric | Source (read-only) | Profiles |
|---|---|---|
| `MemAvailable`, `SwapFree`, major faults (`pgmajfault` delta) | `/proc/meminfo`, `/proc/vmstat` | P0-P4 |
| Swap used + `si`/`so` rates | `swapon --show`, `vmstat 1`, `pswpin`/`pswpout` 5 min deltas | P0-P4 |
| Memory/IO/CPU PSI avg10/60/300 + total deltas | `/proc/pressure/memory`, `/proc/pressure/io`, `/proc/pressure/cpu` | P0-P4 |
| CPU util + frequency class, load average | `/proc/loadavg`, per-policy `scaling_cur_freq` class read | P0-P2 (P3/P4 record load only) |
| Storage latency class (`await`) | `iostat -x 1 5` **if present** at pre-flight; class aggregations only (device roles, never device serials). If `iostat` is absent, record `await: NOT AVAILABLE (tool absent)` — latency then comes only from P4 client-side timing classes. Presence on this host is `NOT VERIFIED` in waves A-K | P3, P4; recorded if available in P1/P2 |
| Temps via disk-health log | tail of the collector log + last run block (CPU/NVMe/HDD classes); no fresh SMART write-mode command | P0-P4 |
| Error counts | `journalctl -p err` count class per window; `dmesg` I/O/OOM error class count; collector exit code of the last daily run | P0-P4 |
| Thin data%/metadata%, VG free | `lvs` thin-pool row, `vgs` (the Wave I daily-line shape; read-only) | P0-P4 (pre/post at minimum) |
| Guest aggregates | leaf cgroup resident/swapped sums by role class (Wave E method; protected guest host-level leaf only) | P1, P2 |
| ARC counters (trial windows only) | NAS-guest `arcstats` deltas: demand hits/misses, ghost hits, `deleted`, `size`/`c`/`c_max`, L2ARC read/write deltas — read inside the guest only under that trial's gate | P1, P4 during Wave D trial |
| Admission decisions | Wave C decision log **if and when activated**; today `NOT APPLICABLE` (mode off / not activated here), recorded as such in every run header until activation | P2 |

Read-only sampler shape (placeholders substituted locally at execution,
never committed; this is the design's command list, not an executed log):

```bash
grep -E '^(MemAvailable|SwapFree|SwapCached|Zswap|Zswapped):' /proc/meminfo
cat /proc/pressure/memory /proc/pressure/io /proc/pressure/cpu
grep -E '^(pswpin|pswpout|pgmajfault|oom_kill) ' /proc/vmstat
cat /proc/loadavg
vmstat 1 5
command -v iostat fio || true
iostat -x 1 5   # only if the presence check above found it
lvs --noheadings -o data_percent,metadata_percent -S 'segtype=thin-pool'
vgs --noheadings -o vg_free
tail -n 50 /var/log/disk-health.log
journalctl -p err --since '<run-start>' --no-pager | wc -l
```

One sample set is also recorded immediately before (`t-0`) and immediately
after (`t-end`) every run, so window edges are never interpolated.

## 4. Change-at-a-time matrix

Hard rule: **never benchmark multiple variables together.** One gated change
per arm pair; soaks below are part of the arm, not optional extras. A change
is kept only if it improves its target metric without pushing any guard
metric outside its noise band (section 5); otherwise rollback to the
recorded value.

| Gated change | Re-measure profiles | Expected effect (direction + size class) | Pass thresholds | Regress / rollback trigger |
|---|---|---|---|---|
| **Wave D — ARC 16 GiB trial** (`zfs_arc_max` 25,769,803,776 → 17,179,869,184 B in NAS guest; no VM resize, no L2ARC change in the same step) | P1 + P4 per arm; soak includes P3 windows and the Sunday 00:00 scrub as logged covariates; **7-day soak incl. one Sunday scrub** after 30 min settle + two 60 min runs per arm-shape | ARC `size` falls about 1.69 GiB inside guest (about 1.55 GiB physical class); **0 GiB to the host** while balloon stays off and RAM stays 24000 MiB; hit ratios expected to hold (huge headroom in section 1) | Interval demand data hit ratio degradation ≤ 0.5 pp and ≥ 99.0%; metadata ≥ 99.9%; ghost-hit rate < 1% of demand hits; p95 latency +≤ 20% per P4 phase, throughput ≥ 90% of baseline, zero NFS timeouts; guest PSI `full` avg60 stays 0.00; ARC `size` actually settles at/below new target | Any abort cap (section 2); data hit < 99.0% or metadata < 99.9% over a full run; p95 regression > 20% twice. Rollback: restore param 25,769,803,776 via the in-window-confirmed persistence mechanism, verify `c_max` class returns |
| **Wave E — conservative right-sizing set** (tunnel A 2048→1024 MiB, application A 2048→1024 MiB, Docker host 16256→12288 MiB; all LXC ceilings, no restart; extended rows are later separate gates) | P1 + P2 per arm; Docker-host row additionally soaks through one P3 backup window and one docker build-class window before any deeper step | Configured sum falls 5.88 GiB; resident returned today expected **0 GiB** (current use already below new ceilings) — the gain is budget headroom, not instant reclaim; host `MemAvailable` class unchanged expected | No guest-internal OOM events; leaf `memory.peak` stays below each new ceiling through the soak; no new swap-rate class in P1/P2; `MemAvailable` min not below the 6 GiB cap | Peak at/above a new ceiling, or any OOM event in a cut guest. Rollback per row: `pct set` back to 2048 / 2048 / 16256 MiB |
| **Wave H — `powersave` governor trial** (runtime only, all 16 policies, no EPP change, no persistence in the same step) | P0 (low-load price) + P2 (burst latency) per arm; 30 min settle per arm shape from Wave H | Low-load frequency class and package temp expected down at equal low load; sustained throughput expected near-equal; burst ramp latency is the risk direction (unmeasured) | p95 short-operation probe not worse bucket; throughput probe within noise; CPU PSI `some` avg300 rises ≤ 1 pp; **and** temp or low-load frequency measurably falls (else no benefit, keep `performance`) | Temp ≥ 85 C on 3 consecutive samples; p95 worse bucket 3 samples; CPU PSI `some` avg300 > 10%. Rollback: write `performance` back on all 16 policies, verify read-back |
| **Wave F — conditional bounded zswap ONLY if triggers fire** (`zswap.enabled=1 max_pool_percent=5 compressor=lzo`, same disk swap; text shape only) | P1 + P2 in the Wave F A/B shape: same sampler 60 s, 30 min settle + 4 h soak per arm, ≥ 1 burst cycle per arm. This arm shape supersedes the short P1/P2 caps inside its own gate | If triggered: memory PSI `full` avg300 and 5 min swap rate expected down vs arm A; `MemAvailable` min may fall by at most the 3.11 GiB pool cap; CPU cost expected up within guard | B beats A on both PSI `full` avg300 and swap rate in same profile; CPU PSI avg300 +≤ 1 pp; `SwapFree` under 100 MiB after 30 min of B is a fail for B (zswap does not drain parked disk pages) | Trigger absence = arm never starts. Triggers (any one, at normal load, per Wave F): mem PSI `full` avg300 ≥ 1% sustained 10 min in ≥ 2 windows; swap rate > 100 pages/s sustained 5 min; `pgmajfault` > 10/s sustained 10 min with rising IO PSI `full` avg60; `MemAvailable` < 4 GiB for 5 min with PSI `full` avg300 > 0. Rollback: remove the three cmdline params, guest-stop reboot, confirm pre-trial record |
| **Wave G P1 — Docker-host guest journald cap** (drop-in: `SystemMaxUse=512M`, `RuntimeMaxUse=256M`, `MaxRetentionSec=14day`; then guest journald restart) | P1 + P2 per arm (log-generating windows); journal size read before/after each run | Guest journal bounded at 512M class (today 0.07 GiB, defaults only); no host-memory effect expected; effect appears only if log volume grows | `journalctl --disk-usage` in guest ≤ 512M class after a P2 window; guest services unaffected; retention bound reads back in config | Journal exceeds bound, or restart breaks logging. Rollback: remove the drop-in, restart guest journald (defaults return) |
| **Wave I-a — capacity alerting** (two read-only `lvs`/`vgs` reads in the existing daily collector run; thresholds data 80/85/90%, metadata 50/60/80%, VG free 48/24/12 GiB) | P0 pre-flight read-outs + daily collector runs during any soak; no load profile needed | One log line per day per signal; VG-free rows expected to fire immediately at today's 8.00 GiB (design truth, not a regression); data/metadata rows silent at 75.16%/2.66% | Log lines appear in the daily run; failed read logs `UNKNOWN`, never healthy; collector exit contract unchanged | Alert spam from the VG rows before the reserve decision, or a failed read shown healthy. Rollback: remove the two reads from the collector copy-install (Wave K baseline shape) |
| **Wave I-b — discard enablement, LXC class first** (host-config discard per class, then mounts/timer re-read; trim test only if separately approved) | P4 (bounded write/free pair in one guest class) + pool reads before/after; P1 during soak | Direction: freed guest blocks return to pool after a known free event (today return is `NOT VERIFIED`, mechanism largely absent in LXC class); size class unmeasured — no GiB figure is promised | Pool data% falls after the approved free-space event by more than one `lvs` resolution step (0.01 pp ≈ 0.08 GiB), metadata unchanged class; no guest filesystem errors | No return observed (recorded as NOT PROVEN, class stays broken), or any metadata growth class. Rollback: restore prior discard config values per guest class |

Explicitly **not** in this matrix, each under its own later gate if ever
proposed: ARC steps below 16 GiB, the NAS VM RAM resize, L2ARC removal,
Wave E extended rows, zram (never stacked with zswap), KSM hand-enable
(Wave H verdict is leave `ksmtuned` defaults), per-sensor temperature
thresholds, and the Wave B notification hook.

## 5. Execution protocol

### Pre-flight checklist (every run, recorded in the run header)

- [ ] No active backup, GC, prune, or verify task (PVE/PBS task lists empty
      of heavy tasks; P3 is the only profile allowed to overlap the 02:00
      chain, and it observes rather than launches).
- [ ] Thin-pool data below 85% and metadata below 60% on a fresh read.
- [ ] `MemAvailable` at or above the 6 GiB cap **on a sample taken
      immediately before launch** (section 9 of pbs-restore-drill records a
      pass decaying below gate within minutes; a stale pass is no pass).
- [ ] CRC delta today noted from the last disk-health log block (last run
      date, per-disk delta class, any new jump aborts storage-touching
      profiles P3/P4).
- [ ] Memory PSI `full` avg300 at or below 5%; no OOM in the current boot
      window check.
- [ ] Current state read-backs recorded: governor/EPP per policy, ARC
      param/`c`/`c_max` (Wave D arms), zswap state (Wave F arms), guest
      running count and configured sum class.
- [ ] Tool presence checked read-only (`fio`, `iostat`, `vmstat`); absent
      tool = affected metric `NOT AVAILABLE`, never installed mid-benchmark.
- [ ] Sunday scrub / Saturday-night verify overlaps for the window looked
      up and recorded as covariates (scrub Sun 00:00 data pool per Wave D;
      verify job Sun 05:00 once it has run, section 1).

### Repetition, variability, verdicts

- Minimum **2 measured runs per profile per arm**, after 1 discarded
  warm-up run for P2 and P4. Report **median and range** for every metric;
  with 2 runs the median is the mean of the pair and the range is the
  honesty check, so both numbers always appear.
- Variability rule: if the ranges of arm A and arm B overlap on the target
  metric, the verdict is **NO CLAIM (within noise)** — keep the recorded
  rollback value unless another metric passes cleanly. Single runs are
  anecdotes and are labelled as such.
- An `ABORTED` run is recorded with its reason and repeated only after the
  abort cause clears; aborted runs never enter a median.
- Every cell that could not be measured is `NOT RUN` or `NOT AVAILABLE`
  with the reason. A green unit test is not a benchmark result.

### Data recording template (fill per run; headers ready)

| Field | Value |
|---|---|
| Run ID / profile / arm (A=before, B=after) | |
| Date-time window (start/end, +01:00) | |
| Change applied before this arm (exact recorded value) | |
| Pre-flight checklist result (all items) | |
| Guest count / load class during window | |
| `MemAvailable` min / median (GiB) | |
| Swap used (GiB) + `si`/`so` mean class | |
| `pswpin`+`pswpout` rate (pages/s, 5 min) + `pgmajfault` delta/s | |
| Memory PSI `full` avg300 (min/median) + total delta | |
| IO PSI `full` avg300 + CPU PSI `some` avg300 | |
| CPU freq class (min/max observed) + governor read-back | |
| Temps: CPU / NVMe / HDD max class in window | |
| Thin data% / metadata% / VG free (pre, post) | |
| Storage latency class (`await` if available, else NOT AVAILABLE) | |
| P2 only: sessions finished / started, wall-clock class | |
| P4 only: phase timing classes (seq-read, seq-write, randrw) | |
| Error counts (journal err class, dmesg I/O/OOM class) | |
| Admission decisions (NOT APPLICABLE until activation) | |
| Verdict (PASS / NO CLAIM / REGRESS / ABORTED + reason) | |

### Honest default

Until a change is separately approved **and** applied, its B arm stays
`NOT RUN` and the before-state of section 1 remains the only recorded
state. This document must never be edited to back-fill a result that was
not measured in a window matching these profiles.

## 6. Status today

Optimization-complete claims exist **only** for items implemented and
verified as recorded; everything proposed stays in the not-implemented
list. No completion percentages are used anywhere in this document.

Implemented + verified (recorded evidence; dates per row):

| Item | State | Evidence |
|---|---|---|
| Disk-health collector deployed and verified at runtime | `DEPLOYED / VERIFIED RUNTIME`: checksum-verified install, daily 06:17 cron, manual cycle exit 1 on real CRC growth (+85 vs 2026-12-08), re-run exit 0 (+0), 4 disks reported, no `UNKNOWN` | disk-health-deployment-evidence.md Waves A/B |
| PBS verify job configured, not run | Exactly one `weekly-verify` job (Sun 05:00, outdated-after 30, read 1 / verify 4 threads); 0 snapshots verified; first scheduled run 2026-12-13 05:00 if unchanged | pbs-restore-drill.md sections 6, 9 |
| One isolated restore drill executed | Gate 2B PASS once (13.71 s timed restore, disconnected boot, sentinel MATCH, cleanup verified); one-time approval, does not carry over | pbs-restore-drill.md section 10 |
| Agent admission (Wave C) | Implemented off-by-default in its owning repo per the Ticket L brief; **not activated on this host** — decisions are `NOT APPLICABLE` in every profile until a separate activation gate. The playbook-side spec remains design evidence | agent-admission-control.md OPS-20 rollout |
| Ansible `pve-host-baseline` (Wave K) | Offline authoring + local validation only (syntax/lint/check-mode on localhost); no real-host run. Manages only the two already-approved items above (collector install, PBS read-back) | ansible-automation.md Ticket K |
| P0 busy-window baseline (2026-12-11) | `EXECUTED (busy-window, read-only)`: master-collected host-ssh sample at 2026-12-11 10:00 CET under stated busy conditions (load 23.60/18.84/19.67, cpu idle 0-2%). NOT a quiet-host/idle baseline; quiet-host P0 still `NOT RUN`; every B arm still `NOT RUN` | section 1 dated subsection `P0 executed 2026-12-11` |

Not implemented — every item below is `WAITING APPROVAL`, text only, each
under its own gate (section 4 gives the measurement each one owes):

- Wave D: ARC 16 GiB trial (and ranks 2-4 below it), NAS VM resize, L2ARC
  change.
- Wave E: conservative set, extended rows, any Windows balloon change.
- Wave F: conditional bounded zswap (triggers have not fired on Wave F
  evidence: memory PSI `full` avg300 0.00, swap delta 0.66 pages/s);
  zram rejected until disk-swap latency is measured dominant.
- Wave G: proposal P1 journald cap for the Docker-host guest (and P2-P8).
- Wave H: `powersave` governor trial or persistence; KSM remains
  `ksmtuned` defaults by verdict.
- Wave I: capacity alerting reads in the collector, discard enablement
  per class, VG reserve creation, snapshot-residual deletion, any
  second-NVMe split (`NOT JUSTIFIED NOW` on current evidence).
- Wave B designs still open: per-sensor-class temperature thresholds,
  notification delivery hook (local journal only today).
- PBS stale-lock removal (pbs-restore-drill section 8 proposal) and the
  first scheduled verify run's result read-back (due 2026-12-13 05:00).

Unresolved fog carried forward: busy-window P0 executed 2026-12-11
(section 1 dated subsection); **quiet-host P0 still `NOT RUN`** (true idle
baseline remains fog), storage latency percentiles (no `fio`/`iostat` row
run yet), boot time, per-guest peaks measured for the four dominant
guests (RRD cf=MAX, 2026-12-11, section 1 dated peaks record;
remaining guests' peaks NOT RUN, all <1% instantaneous at snapshot),
guest-internal pressure of the Windows VM and
protected guest (`NOT VERIFIED` by boundary), ARC persistence mechanism
on the NAS guest build, thin-pool days-to-full (not estimable from two
points ~1 day apart), and end-to-end discard return.

## Verification (for this document)

Run from the repository root; results are reported in the ticket summary,
not asserted here before they are run:

```bash
python3 - <<'PY'
import re
from pathlib import Path
root = Path('.')
for md in root.rglob('*.md'):
    for target in re.findall(r'\]\(([^)#]+)', md.read_text(encoding='utf-8')):
        if '://' in target or target.startswith('mailto:'):
            continue
        if not (md.parent / target).exists():
            raise SystemExit(f'{md}: missing {target}')
print('PASS: Markdown relative links')
PY
git diff --check
bash scripts/checks/privacy-scan.sh docs/proxmox/optimization-benchmark.md docs/proxmox/README.md
```

## NOT RUN

- Profiles P1-P4, quiet-host P0, and every B arm in section 4 (`NOT RUN`).
  P0 busy-window was executed read-only on 2026-12-11 (section 1 dated
  subsection); that is not a quiet-host/idle P0 and closes no B arm.
- `fio`, `iostat` latency rows, OCR, boot timing, any new backup, verify,
  GC, restore, trim, or SMART self-test.
- Any host or guest mutation, any scheduler or admission activation.
- Merge or tag for this P0 record: not performed by this execution; the
  `dev`-targeted PR (`Refs #36`) recording it stays pending explicit
  merge authorization.
