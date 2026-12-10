# CPU, KSM and thermal read-only assessment (issue #33, Ticket H)

Status: `READ-ONLY ASSESSMENT`. Every value below is a read-only sample from
2026-12-10 21:52-21:53 +01:00 on kernel `7.0.14-30-pve` (uptime about 15 days).
No governor, EPP, KSM, microcode, sysctl, service, or package change was made:
no `cpupower set`, no sysfs write, no `systemctl`, no install. Any candidate
change in this document is text only and `WAITING APPROVAL` under its own gate.

Baseline documents read first: issue #33, the threshold section of
[disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)
(Wave B temperature thresholds), Wave F (governor observation) in
[memory-and-swap-policy.md](memory-and-swap-policy.md), and the CPU/KSM lines
of [proxmenux-audit.md](proxmenux-audit.md) and
[community-scripts-audit.md](community-scripts-audit.md) (grep only; those
audits were not re-run). Private values (host address, hostname, serials,
guest identifiers and names) are never recorded; counts and classes only.

Workload state for every sample in this assessment: active agent load.
Load average was about `5.9 / 6.3 / 7.3` at the first sample and
`5.0 / 6.0 / 7.1` at the last, on 16 CPUs. CPU PSI `some` was
1.70 / 2.09 / 2.43 (avg10/60/300) at the second sample. These are busy-host
samples, not idle samples; no idle-window sample was taken.

## CPU

| Field | Observed class/value |
|---|---|
| CPU model class (`lscpu`, classes only) | AMD Ryzen 7 5825U class, AuthenticAMD vendor class, model 80 class |
| Topology | 1 socket, 8 cores, 16 threads (2 threads/core), SMT active and control `on`, NUMA node 0 CPUs 0-15 |
| Scaling driver class | `amd-pstate-epp` (per-policy driver string), `amd_pstate` status `active`, `dynamic_epp` `disabled` |
| Governor, per policy (16 policies) | `performance` on all 16, unchanged between samples (matches the Wave F observation) |
| Available governors | `performance powersave` only. There is no literal `schedutil` or `balance` governor name on this driver |
| EPP (`energy_performance_preference`), per policy | `performance` on all 16 |
| Available EPP preferences (read while governor is `performance`) | `performance` only. Wider EPP preference lists are NOT VERIFIED on this host before any governor switch |
| Boost | per-policy boost flag `1` (enabled class); no global-boost-override surface was present to read |
| Frequency range | `cpuinfo` min/max about 411 MHz / 4548 MHz; live `scaling_min_freq` 1095891 kHz, `scaling_max_freq` 4547946 kHz |
| Scaling class (`lscpu`) | 71% at sample time (issue #33 recorded 62% at its earlier sample; the class moves with load) |
| Idle driver / governor | `acpi_idle` driver, `menu` governor (presence only; no trace run) |
| Idle state classes on CPU 0 | `POLL`, `C1`, `C2`, `C3` present with usage/time counters readable. No residency percentages are claimed from a single counter read |
| Frequency tools | `cpupower` absent, `turbostat` absent, `sensors` absent as commands. Nothing was installed. Temperatures below come from the hwmon sysfs surface the existing collector already reads |

Frequency samples under the current (active, not idle) load. Values are the
per-CPU `scaling_cur_freq` readings in kHz, rounded to MHz classes in the
reading column.

| Sample | Load average (1 min) | Per-CPU frequency class (MHz) | Reading |
|---|---|---|---|
| 1, 21:52 | 5.92 | one CPU at the 1096 MHz scaling minimum, the other 15 at about 3323-3418 | one parked sibling, the rest at a high working clock |
| 2, about 10 s later | 5.37 | 3112-3917 across the 16 CPUs (most at about 3903) | clocks vary per CPU with instantaneous demand; no CPU at the minimum in this sample |
| 3, minutes later | about 5.0 | about 2868-2893 on all 16 | uniform mid-high clock as the load average fell |

Reading: under `performance` the busy CPUs sit well above the scaling
minimum even at a load average of about 5-6 on 16 CPUs. That is the expected
`performance` behaviour and the energy/thermal cost side of the trade-off in
the comparison below. It is not, by itself, evidence of waste: the load is
real agent work, and no idle sample exists to price the low-load cost.

## Thermal

Read from the hwmon sysfs surface (the same surface the deployed disk-health
collector reads; see the threshold section of
[disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)).

| Sensor class | Sample 1 | Sample 2 (minutes later) | Wave B observation (2026-12-10) |
|---|---|---|---|
| CPU package (`k10temp`, `Tctl`) | 67.8 C | 66.6 C | 64 C, then 65 C |
| Integrated GPU edge (same APU die class) | 55.0 C | not re-read in sample 2 | 56 C, then 57 C |
| NVMe composite | 35.9 C | not re-read in sample 2 | 35 C |

| Surface | Verdict |
|---|---|
| Fan / RPM | No fan or PWM hwmon entries are exposed by any of the three hwmon devices present (NVMe, CPU package, GPU). Fan speed is `NOT VERIFIED` from this host's exposed surface |
| Thermal zones | No `/sys/class/thermal` thermal-zone entries are exposed. Cooling-device entries exist, with no values claimed here |
| Throttling counters/flags | No readable throttling counter surface returned values in the classes checked (cpuinfo flag grep, thermal zones). Throttling state is `NOT VERIFIED`; absence of a readable counter is not evidence that throttling never occurs |
| Collector threshold view | The collector's uniform 60/70 WARN/CRIT pair puts the CPU package in `WARN` and within about 2-3 C of its `CRIT` line at these samples. Wave B already established that this pair is too strict for this APU class (recommended 85/95 class, generic datasheet rationale, not yet applied) and too lax for HDDs. The 67.8 C reading is therefore a collector-threshold fact, not a hardware-limit fact |

Comparison with Wave B: the CPU package reads about 2-3 C higher than the
Wave B 64-65 C observation, at a lower load average (about 5-6 now versus
about 11-15 in the Gate A/Wave B windows). Workload shapes differ, so no
thermal-regression claim is made from two unlike windows. The GPU and NVMe
classes are essentially unchanged. Package temperature under current load is
visible and unremarkable for this APU class; it is not near the generic
datasheet-class maximum discussed in Wave B.

## KSM

| Field | Observed value |
|---|---|
| `run` | `0` at both table samples, minutes apart; this is one phase of an oscillation, not a steady state (see the `ksmtuned` row below) |
| `pages_shared` | 507724 pages (1.94 GiB of distinct merged pages) |
| `pages_sharing` | 2143226 pages (8.18 GiB nominal) |
| `pages_unshared` | 1032033 pages (3.94 GiB) |
| `pages_volatile` | 5325108 pages (20.31 GiB) |
| `pages_skipped` | 10507511683 (about 3.0x `pages_scanned`) |
| `pages_scanned` / `full_scans` | 3458346187 / 1553 |
| Kernel `general_profit` | 8202135872 bytes (7.64 GiB, the kernel's own accounting class) |
| Arithmetic saved estimate | (`pages_sharing` - `pages_shared`) x 4 KiB = 6.24 GiB. Reported as a derived estimate, not a kernel counter; it differs from `general_profit` because the two accountings are not the same |
| `sleep_millisecs` / `pages_to_scan` | 25 / 1250 |
| Advisor / flags class | advisor mode `none` (scan-time available), `smart_scan` 1, `merge_across_nodes` 1, `use_zero_pages` 0, `max_page_sharing` 256 |
| Counter movement between samples | None between the two table samples, both taken in `run=0` phase(s): counters freeze only inside about 50 s `run=0` sub-windows. During `run=1` phases `pages_scanned`, `pages_sharing` and `pages_unshared` move; `pages_sharing` fluctuates about 2.141-2.146M pages with no material net growth (independent oscillation observation class) |
| `ksmtuned` | Service active and enabled; process CPU 0.0% at sample time. `/etc/ksmtuned.conf` contains only commented defaults (monitor interval 60, sleep 100 ms, boost/decay/min/max page counts, threshold coefficient 20, threshold constant 2048, PSS metric class); no operator override is in effect. `ksmtuned` runs a 60 s monitor loop and toggles `run` 0/1 by design around its free-memory threshold (observed free about 12.86 GB vs threshold about 13.05 GB class); the two `run=0` samples above fall in off sub-windows of that cycle, not in a permanent off state |
| `ksmd` CPU cost indicator | Kernel thread present; lifetime CPU time 341 minutes and lifetime-average CPU class 1.5% of one CPU (`ps`), instantaneous class 0.0% (`top`) at sample time (a `run=0`-phase sample, not a steady-state cost). Lifetime CPU is a since-boot average over about 15 days, not a current rate |
| Guest count (count only) | 2 VMs, both running; 11 containers running, 17 stopped (28 containers total; 30 configured guests total) |

Reading the KSM numbers honestly:

- The sharing *stock* is large and real: about 6.24 GiB by the arithmetic
  estimate (7.64 GiB by the kernel's `general_profit` accounting) is currently
  held once instead of per-guest. On a 62 GiB host whose swap is essentially
  full (SwapFree was 632 kB at sample time, memory PSI 0.00 at avg10/60/300,
  MemAvailable about 11.9 GiB), a retained stock of that class is material.
- The stock is *historical* and is not proof of current dedup benefit:
  `run` oscillates under `ksmtuned` (see the table above): counters froze
  between the two table samples only because both fell in `run=0`
  sub-windows, while during `run=1` phases `pages_scanned`/`pages_sharing`/
  `pages_unshared` move and `pages_sharing` fluctuates about 2.141-2.146M
  pages with no material net growth. Merged pages stay merged after a
  scanning phase ends until a guest writes to them (copy-on-write
  unsharing), so part of the stock persists between and after scan phases
  (scan phases do run; there is no steady-state zero scan cost) while the
  merged working set stays read-mostly. The 20.31 GiB `pages_volatile` class
  says churn/unmerge activity has been substantial over the host's life, which
  is the counterweight: part of the stock decays as guests write.
- The cost already paid is measurable: 341 minutes of `ksmd` CPU over about
  15 days (about 1.5% of one CPU lifetime-average) bought the current stock.
  That ratio (single-digit GiB retained for a low-single-digit percent of one
  CPU, paid in the past) is favourable, but it describes the past scans, not a
  future run=1 trial.
- `pages_skipped` at about 3.0x `pages_scanned` shows most candidate pages are
  skipped (already-merged, unstable, or unsuitable classes), which is the
  normal KSM funnel and the reason scan CPU buys less than raw scan counts
  suggest.
- Isolation note, stated at class level only: same-page merging across guests
  is a dedup side channel in principle (a guest can in principle probe whether
  a page exists elsewhere). No exploitability claim is made for this host;
  the class-level consequence is that KSM's benefit should be bought only
  with a measured reason, not enabled speculatively on a multi-guest host.

### KSM verdict

**Leave the `ksmtuned` defaults unchanged. Do not enable KSM by hand
(`run=1`) and do not tune `ksmtuned` now.** The ground is flat net sharing
across the `run=1` phases, not scanning being off: `ksmtuned` toggles `run`
0/1 by design around its free-memory threshold (60 s loop, commented-defaults
config above), and during on-phases `pages_sharing` fluctuates about
2.141-2.146M pages with no material net growth, so the *incremental* benefit
of the on-phases is about zero on current evidence. The snapshot sharing
stock (6.24 GiB arithmetic / 7.64 GiB kernel accounting) is retained and
historical; it is not proof of current dedup benefit, and hand-enabling
`run=1` would spend `ksmd` CPU with no measured incremental sharing growth
to weigh against that overhead. The enable condition from issue #33 is
therefore not met: there is no measured *incremental* sharing growth. There
is equally no case now for tuning `ksmtuned` thresholds: it remains present,
active, and free to toggle under its own defaults; its commented-default
config needs no tuning change on this evidence.

Revisit trigger (any one, measured, reopens the KSM decision under its own
gate): `pages_sharing` falls materially over a week of sampling while memory
pressure rises (memory PSI `full` avg300 at or above 1% sustained, per the
Wave F trigger table), or MemAvailable falls below 4 GiB sustained with PSI
evidence. Absent a trigger, leave the `ksmtuned` defaults unchanged (its
0/1 toggling continues by design around the threshold).

## Microcode

| Field | Observed |
|---|---|
| Current microcode revision (`/proc/cpuinfo` and kernel log class) | `0xa500012` |
| Boot-time class note | The kernel log records an early boot-time microcode load from the previous revision (`0x0a50000f` class) to the current one. This is the normal early-load path recorded at boot, not an update action taken in this ticket |
| Firmware update steps | No firmware-update step surface was read in the journal classes checked beyond the microcode line above. No microcode change is proposed; a version string is a class identifier, not a serial |

## Existing modifications touching CPU/KSM/governor

From the prior audits (grep only, not re-audited
per [proxmenux-audit.md](proxmenux-audit.md) and
[community-scripts-audit.md](community-scripts-audit.md)) plus the
read-only presence checks of this ticket:

| Surface | State |
|---|---|
| Community Scripts scaling-governor helper | Absent on this host per the prior audit (no script, no governor cron; `performance` verified then). This ticket's unit/cron greps found no governor, cpupower, EPP, or custom KSM-run writer in the cron and systemd surfaces checked, other than stock `ksmtuned` itself toggling KSM `run` 0/1 under its commented defaults (see the KSM table) |
| ProxMenux units present | A bridge-tuning unit (network rp_filter/log_martians class) and a monitor-dashboard unit. Neither touches CPU frequency, governor, EPP, or KSM |
| Power tooling units/commands | No cpupower unit, no tuned service command surface, no power-profiles command. `ksmtuned` is the stock KSM tuner above, and a SATA ALPM unit also exists in `/etc/systemd/system` (writes `scsi_host` link policy only; it does not touch governor/EPP/KSM). No power tooling was found that persistently writes governor/EPP, and no KSM writer other than stock `ksmtuned` was found |
| sysctl surface | No KSM entries in the sysctl files checked. Governor persistence, if any ever applied, would need its own new unit; none exists in the candidate below |

Conclusion: the `performance` governor and `performance` EPP are the live
defaults in effect, not an installed customisation. Nothing persistent was
found that would fight a future runtime trial or its rollback.

## Governor comparison: `performance` (current) vs the `powersave` candidate

On this driver the candidate name is `powersave`. Under `amd-pstate-epp`,
`powersave` is the utilisation-tracking governor path (schedutil-class
behaviour driven by the EPP machinery); there is no separate governor
literally named `schedutil` or `balanced` to choose, and the observed EPP
preference list contains only `performance` while the governor is
`performance`. An EPP-only trial (leaving the governor alone) is therefore
`NOT VERIFIED` as a standalone path on this host: whether wider preferences
appear after a governor switch must be read inside the approved trial, not
assumed here.

| Dimension | `performance` (current, all 16 policies) | `powersave` under `amd-pstate-epp` (candidate, not applied) |
|---|---|---|
| Burst latency | Lowest ramp latency: busy CPUs already sit at 2.9-3.9 GHz in the samples above. Best protection for short agent/NFS bursts | Ramp latency on sudden bursts: clocks follow utilisation, so the first milliseconds-to-tens-of-ms of a burst may run slower. Effect size on this host is unmeasured |
| Sustained throughput | Highest sustained clocks until thermal/power caps; no throughput headroom left on the table for long multi-core work | Sustained all-core throughput is expected to be close (the work, not the governor, is the limit), with any loss concentrated in ramp-up phases. Unmeasured here |
| Low-load energy/heat | Poorest: the scaling minimum is effectively unused under load classes like the samples above, and package temperature already reads 66.6-67.8 C at load about 5-6 | Expected improvement concentrated at low load: lower clocks and deeper idle residency when agent concurrency is low. No idle sample exists in this ticket to price the saving |
| Agent responsiveness risk | Current state; the risk baseline | Main risk of the candidate: latency variance for bursty agent work and any latency-sensitive network service. This is what the A/B probe below exists to measure before any persistence |
| Thermal effect | Current package class 66.6-67.8 C under load about 5-6 | Expected lower package temperature at equal low load; at equal high load, little change. To be measured via the existing collector, not assumed |

## Smallest reversible candidate change set (TEXT ONLY, WAITING APPROVAL)

Nothing below was executed. The set changes exactly one variable (the
governor), at runtime only, with no persistence unit, no KSM change, and no
microcode change.

1. Record the pre-trial state read-only: governor and EPP per policy (today:
   `performance` / `performance` on all 16), available governors and EPP
   preferences, frequency and temperature samples under the then-current load.
2. In the approved window only, write `powersave` as the governor of every
   cpufreq policy (text shape: one governor write per policy sysfs file,
   values enumerated from the recorded pre-trial state, not assumed).
3. Immediately re-read, read-only: the governor per policy, the EPP value and
   the now-available EPP preferences per policy. If wider preferences appear,
   record them; do not change the EPP in this first trial (one variable).
4. Run the A/B plan below. Persistence (a unit or cron re-applying the
   governor at boot) is a separate decision after a passing trial and is not
   part of this candidate.

KSM candidate: none. The KSM half of the smallest set is "no change" (leave
the `ksmtuned` defaults unchanged; no hand `run=1` enable), per the verdict
above. If a future trigger
reopens KSM, its smallest reversible text shape is a runtime `run` write to
the KSM sysfs file inside its own gate, with rollback writing `0` back and
confirming `run=0` with counters paused during that phase (counters freeze
only inside `run=0` sub-windows, and `ksmtuned` may toggle `run` again on
its 60 s loop); that shape is recorded here for
completeness and is not proposed now.

### A/B measurement plan (not executed)

- Arms: A = current `performance` (baseline shape already sampled above;
  refresh with a 1 h baseline before any trial). B = the `powersave`
  candidate above. Same workload profiles for both arms, in order: (1) normal
  load (NAS client traffic plus services, no induced burst); (2) a defined
  agent burst at the fixed concurrency from the admission-gate design in
  [agent-admission-control.md](agent-admission-control.md). 30 min settle plus
  4 h soak per arm, at least one full burst cycle per arm.
- Latency-sensitive probe (per arm): a timed short-operation probe class
  (repeated small synchronous operations and a scheduling-latency class
  measurement), summarised as p50/p95/max. No endpoint, address, or guest is
  recorded; bucketed classes only.
- Throughput probe (per arm): a fixed CPU-bound multi-threaded timed workload
  of fixed size, plus one NAS-client-class operation bucketed
  fast/normal/degraded.
- Temperature logging: the existing disk-health collector's hwmon lines (CPU
  package class), read at its normal cadence plus the per-sample reads in the
  sampler below. Collector WARN/CRIT lines are recorded as-is; the abort
  line uses the hardware class below, not the collector's 70 C line.
- Sampler (every 60 s, both arms): load average, CPU PSI avg10/60/300 and
  totals, memory PSI, per-policy governor/EPP read-back (drift check),
  per-CPU frequency class, hwmon CPU package temperature class.
- Pass bar: B replaces A only if p95 probe latency does not worsen beyond
  noise (same bucket), throughput probe is within noise, CPU PSI `some`
  avg300 rises by no more than 1 percentage point, and either package
  temperature or low-load frequency class measurably falls. Anything else
  keeps `performance` and closes the candidate.
- Abort conditions (any one aborts arm B and starts rollback): CPU package
  temperature at or above 85 C sustained over 3 samples (the Wave B
  hardware-class WARN recommendation, used here as the safety line);
  p95 latency probe in a worse bucket for 3 consecutive samples; CPU PSI
  `some` avg300 above 10%; load average above 24.0 for 10 min on 16 CPUs;
  any guest stall report, NAS client latency complaint, or governor/EPP
  read-back drift.
- Rollback (exact values): write `performance` back as the governor of every
  cpufreq policy (the recorded pre-trial value on all 16 policies today), and
  if the EPP was touched in any side experiment, write `performance` back as
  the EPP of every policy. Confirm read-only: governor `performance` and EPP
  `performance` on all 16 policies, available governors `performance
  powersave`, frequencies back in the arm-A class, collector temperatures
  back in the arm-A class. For the KSM path (not proposed here): write `0`
  back to the KSM `run` sysfs file and confirm `run=0` with the KSM counters
  paused during that `run=0` phase (`ksmtuned` may toggle `run` again
  afterwards on its 60 s loop).
  No persistence artifact exists to remove, because the candidate creates
  none; a reboot also returns the host to its boot-time governor default.

## Verification

| Command | Result |
|---|---|
| Markdown relative-link check from [CONTRIBUTING.md](../../CONTRIBUTING.md) | `PASS` (see final report) |
| `git diff --check` | `PASS` (see final report) |
| `bash scripts/checks/privacy-scan.sh docs/proxmox/cpu-ksm-assessment.md docs/proxmox/README.md` | `PASS` (see final report) |

## NOT RUN

| Item | Reason |
|---|---|
| Any governor or EPP write (`powersave`, `balance_*`, or other) | Forbidden by this ticket; candidate recorded as text only, `WAITING APPROVAL` |
| Any KSM enable/disable (`run` write), ksmtuned config edit, or `madvise` change | Forbidden by this ticket; KSM verdict is leave the `ksmtuned` defaults unchanged (no hand `run=1` enable) |
| Microcode update or firmware change of any kind | Forbidden by this ticket; current revision recorded read-only |
| `cpupower`/`turbostat`/`sensors` install or execution | Absent on the host; installing was out of bounds. Idle core C-state residency beyond counter presence is therefore `NOT VERIFIED` |
| Idle-window frequency/temperature sample | The host was under active agent load for all samples; no quiet window was induced |
| A/B benchmark arms and probes | Design only in this ticket; execution needs the approval gate above |
| Package installs of any kind | None needed for read-only sysfs/proc reads |
| `git push`, merge, or tag | Forbidden by this ticket; the branch stays in `DEVELOPMENT` pending explicit merge authorization |
