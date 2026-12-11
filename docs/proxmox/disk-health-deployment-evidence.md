# Disk-health collector deployment evidence

Status: `DEPLOYED / VERIFIED RUNTIME`. The reviewed collector from
[`scripts/proxmox/disk-health.sh`](../../scripts/proxmox/disk-health.sh) replaced
the older installed copy on the Proxmox host under an explicit operator
authorization (Ticket Gate A, OPS-13/15 deployment). The single manual cycle
exited `1` (alert): the script's designed signal for one real condition, a
`UDMA_CRC` increase against a baseline last written on `2026-12-08`, not a
deployment failure. See [ata3-monitoring-evidence.md](ata3-monitoring-evidence.md)
for the host-monitor background.

Private values (host address, hostname, disk serials, device-to-bay or
device-to-guest mapping, guest IDs) are replaced with aggregates or
placeholders, following [retention-plan.md](retention-plan.md). Results below
are counts and ranges only.

## Provenance

| Item | Value |
|---|---|
| Ticket | Gate A (OPS-13/15 deployment, issues #31/#33, explicit operator authorization) |
| Measurement date | `2026-12-10`, SSH to the host |
| Artifact deployed | `scripts/proxmox/disk-health.sh`, installed as `/usr/local/bin/disk-health.sh`, mode `0755` |
| Artifact checksum | `f4b34983bd07` (first 12 hex chars of SHA-256; host-side `sha256sum` matched the worktree file exactly) |
| Offline gate | `bash tests/disk-health/run.sh` passed before any host contact (25 passed, 0 failed) |
| Redaction | Aggregates only. No private hostname, private IPv4 address, serial, or device mapping is copied |

## Pre-deployment state (read-only checks)

| Check | Observation | Verdict |
|---|---|---|
| Existing `/usr/local/bin/disk-health.sh` | Present, 1292 bytes, SHA-256 prefix `156be8340def`, an older shorter variant without hwmon temperatures, `jq` JSON parsing, `flock`, or the `UNKNOWN` exit-2 path | `PASS` (superseded) |
| `/etc/cron.d/disk-health` | Present, exactly one entry: `17 6 * * * root /usr/local/bin/disk-health.sh` | `PASS` (kept unchanged) |
| systemd timer for disk-health | None found | `PASS` |
| Dependencies | `bash`, `smartctl`, `jq`, `flock`, `logger`, coreutils `sha256sum` all present; no package installed | `PASS` |
| State directory | `/var/lib/disk-health` present with one numeric `.crc` baseline file per ATA disk (4 files, last written `2026-12-08`) | `PASS` (preserved, not deleted) |
| Log | `/var/log/disk-health.log` present, 4 lines from the `2026-12-08` run (4 disks, all media counters `0`) | `PASS` |
| Host load snapshot | Load average about `14.9 / 11.5 / 11.0` (1/5/15 min), memory `50 GiB` used of `62 GiB`, swap almost full. Snapshot only; no host tuning was in scope | `NOT VERIFIED` (recorded, not acted on) |

## Backup and deployment

| Step | Evidence | Verdict |
|---|---|---|
| Backup | Existing script and cron file copied to a dated directory under `/root` on the host (`/root/disk-health-backup-20261210-175344`, mode `700`); backup script checksum matched the pre-deployment host copy | `PASS` |
| Install | Repository script installed to `/usr/local/bin/disk-health.sh` mode `0755` (9161 bytes) via a temporary file moved into place; host `sha256sum` prefix `f4b34983bd07` matched the worktree | `PASS` |
| Cron | Existing `17 6 * * *` entry left untouched; verified exactly one matching entry after install. No entry was added because one was already present | `PASS` |
| State preservation | The state directory and its 4 baseline files were not deleted or reset before the first run with the new script | `PASS` |

## Manual cycle results (aggregate)

One controlled run of `/usr/local/bin/disk-health.sh` on the host.

| Measure | Value |
|---|---|
| Exit code | `1` (alert, per the script's exit-code contract: 0 healthy, 1 alert, 2 unknown, 3 both) |
| ATA devices discovered | 4 |
| Per-disk result lines | 4 SMART lines appended, 0 `UNKNOWN` lines |
| Alert-class counts | CRC growth: 1 disk. Reallocated sectors non-zero: 0. Pending sectors non-zero: 0 |
| CRC detail (aggregate) | The alerting disk grew by `+85` against its `2026-12-08` baseline; the other three were `+0`. The `+85` spans the two days with no collector run, and the resulting absolute counter matches the value already recorded in the earlier evidence timeline |
| Temperatures (single readings for CPU/NVMe, range for HDD) | CPU: `64C` (single reading, `WARN` at the 60C threshold, below the 70C critical threshold). NVMe: `35C` (min=max over its sensors). HDD (SMART attribute 194/190): `34C` to `37C` across the 4 disks |
| hwmon lines | 5 sensor lines appended (CPU, NVMe and other sensors), none `UNKNOWN`, none critical |
| Direct sanity read | `smartctl -H` (read-only) reported `PASSED` for all 4 ATA disks, and a direct `smartctl -A` read matched the log: reallocated `0`, pending `0`, and the same absolute `UDMA_CRC` counter on the alerting disk |
| State after run | 4 `.crc` files present, each a single numeric line; mtimes updated to the run time. Baselines now hold current values, so the next scheduled cycle starts from the post-alert baseline |
| Log after run | Appended: 4 lines became 13 (5 hwmon + 4 disk lines) |
| Syslog alert handoff | One `disk-health` alert line for the CRC growth reached the local journal via `logger`. Delivery beyond the local journal is `NOT VERIFIED` |

The exit `1` is the collector working as designed: it surfaced real CRC growth
on the known suspect link (see [sata-link-recovery-plan.md](sata-link-recovery-plan.md))
that the stale baseline dated `2026-12-08`. Rolling back would have hidden that
signal, so the deployment stands and the alert is recorded here instead.

## Schedule

Daily from `/etc/cron.d/disk-health`, unchanged by this deployment:

```cron
17 6 * * * root /usr/local/bin/disk-health.sh
```

Outputs: one line per disk per run to `/var/log/disk-health.log`, CRC baselines
under `/var/lib/disk-health/`, alerts to syslog.

## Rollback (available, not executed)

The pre-deployment script and cron file are preserved on the host in
`/root/disk-health-backup-20261210-175344` (mode `700`). Rollback is:

```bash
cp -a /root/disk-health-backup-20261210-175344/disk-health.sh /usr/local/bin/disk-health.sh
cp -a /root/disk-health-backup-20261210-175344/disk-health.cron /etc/cron.d/disk-health
```

The `.crc` state files use the same one-number-per-serial format in both
script versions, so rollback leaves the state directory in place; no baseline
reset is needed. This procedure was not executed because no deployment step
failed.

## Verification commands

Run in the worktree before and after the host work:

| Command | Result |
|---|---|
| `bash tests/disk-health/run.sh` | `PASS` (25 passed, 0 failed) |
| Markdown relative-link check from [CONTRIBUTING.md](../../CONTRIBUTING.md) | `PASS` |
| `git diff --check` | `PASS` |
| `bash scripts/checks/privacy-scan.sh docs/proxmox/disk-health-deployment-evidence.md docs/proxmox/README.md` | `PASS` |
| Host: `sha256sum /usr/local/bin/disk-health.sh` | Matched the repository artifact (`f4b34983bd07` prefix) |
| Host: one manual run, exit code | `1` (CRC-growth alert, see above) |
| Host: second manual run (Gate A re-verification, 2026-12-10 19:12) | `0` (all CRC deltas `+0` vs the baselines updated by the first run; log 13 -> 22 lines; CPU 65 C WARN vs 64 C in the first cycle) |
| Host: `ls -l` of state directory and log | 4 state files updated, log appended |

## NOT RUN

| Item | Reason |
|---|---|
| SMART self-test (`smartctl -t short`/`-l selftest`) | Explicitly forbidden by this ticket; read-only checks only |
| End-to-end alert-send test beyond local syslog | No mail or messaging destination is configured for the collector; the `logger` handoff to the local journal was observed, external delivery stays `NOT VERIFIED` |
| Second manual cycle | Done under the explicit Gate A authorization (2026-12-10): verified on the host at 19:12 with exit `0`, all CRC deltas `+0` against the baselines set by the first run, `smartctl -H` PASSED on all disks, state files updated, no new journal ALERT. Independent read-only verification confirmed checksum, cron, log lines, CRC baselines, and the earlier 17:53 ALERT in the journal. Classification: `DEPLOYED + VERIFIED RUNTIME` |
| Bay/LED mapping test | `BLOCKED`: needs the operator at the chassis (unchanged hard gate) |
| Package installs | None needed; all required dependencies were already present |
| `git push`, merge, or tag | Forbidden by this ticket; the branch stays in `DEVELOPMENT` pending explicit merge authorization |

## Wave B verification (2026-12-10, issues #55/#31)

Read-only re-verification of the deployed collector against the #55
acceptance criteria, plus temperature-threshold and notification-delivery
design. Host contact was read-only SSH only: no reinstall, no cron or config
change, no notification sent, no SMART self-test, and no counter manipulation
(no write-mode SMART commands were run). Aggregates, counts, and roles only;
no address, hostname, serial, or device mapping is recorded here.

### #55 acceptance check

First block: the four criteria written in the #55 issue body. Second block:
the deployed-artifact checks for this ticket.

| # | Criterion | Evidence (2026-12-10) | Verdict |
|---|---|---|---|
| A1 | Fixture: `--scan` returns only `scsi`, `--scan-open` returns `sat` -> device found and reported | Offline case `scan-open-fallback` passes; host reproduces the condition today (`--scan`: 4 `scsi`, `--scan-open`: 4 `sat`, types counted only) and the deployed script reported all 4 disks | `PASS` |
| A2 | Fixture: both scans empty -> existing fail-closed message and exit code | Offline case `both-scans-empty` passes (exit `2`, message `no ATA devices found by smartctl --scan`) | `PASS` |
| A3 | `bash tests/disk-health/run.sh` passes | 25 passed, 0 failed (the issue anticipated 18 existing plus the new cases; the current suite has 25, including the two scan cases) | `PASS` |
| A4 | `shellcheck -S warning scripts/proxmox/disk-health.sh` passes | Exit `0`, no findings | `PASS` |
| B1 | Installed artifact SHA-256 matches the repository script | Full digest identical on host and in worktree; prefix `f4b34983bd07`, 9161 bytes | `PASS` |
| B2 | Installed mode is `0755` | Host mode `755`; repository file mode `755` | `PASS` |
| B3 | Exactly one scheduler entry | One `disk-health` entry in `/etc/cron.d/` (`17 6 * * * root /usr/local/bin/disk-health.sh`, unchanged); zero matching systemd timers | `PASS` |
| B4 | State persistence across runs | 4 `.crc` baseline files, one numeric line each, mtimes `2026-12-10`; baselines survived the artifact replacement and drove the `+85` / `+0` deltas below; one empty lock file sits alongside | `PASS` |
| B5 | SAT discovery finds 4 ATA / 0 unknown | Last run block: 4 disk lines, whole log contains 0 `UNKNOWN` lines. The fallback path itself is the host's normal path today (4 `scsi` on `--scan`, 4 `sat` on `--scan-open`), so the fallback was exercised by the two manual runs, not only by fixtures | `PASS` |
| B6 | SMART error handling tolerates a failed device without aborting all | Offline cases pass: unsupported attribute, malformed JSON, `smartctl -A` failure (previous baseline preserved, no state write), and alert+unknown exit `3`. Host showed 0 `UNKNOWN` in the last runs. Injecting a device fault on the host was out of bounds for this ticket | `PASS` (host fault injection `NOT VERIFIED`) |
| B7 | CRC delta reporting vs baseline | One `crc=<absolute>(+<delta>)` field per disk line. `2026-12-10 17:53` run: one disk `+85` vs the `2026-12-08` baseline, three `+0`. `19:12` re-run: all `+0` vs the updated baselines. Absolute counters are integers as stored; no rounding is applied by the script | `PASS` |
| B8 | Temperature collection (hwmon CPU + SMART temps) | 5 hwmon lines per run: CPU package (`k10temp`) 64C then 65C, both `WARN`; NVMe composite and both sensors 35C; integrated-GPU edge 56C then 57C. All 4 disk lines carry the SMART attribute 194 temperature, range 34C to 37C | `PASS` (presence; threshold suitability is the next section) |
| B9 | Log retention | Script-internal rotation only: when the log exceeds 1 MiB (`DISK_HEALTH_MAX_LOG_BYTES` default 1048576) it is moved to a single `.1` generation at the next run start (offline case `log-rotation` passes). Current log: 22 lines, 1660 bytes, no `.1` yet. No logrotate entry for this log exists (0 files), so there is no second retention layer | `PASS` (mechanism as designed; one generation only) |
| B10 | Execution time (duration class) | Log timestamps span 1 second per manual run (first hwmon line to last disk line). The script records no explicit duration, so precise wall time is `NOT VERIFIED`; class is seconds | `PASS` (class) |
| B11 | Last scheduled execution timestamp | Journal CRON records show invocations on `2026-12-09 06:17:01` and `2026-12-10 06:17:01` (today). Both predate the `2026-12-10 17:53` install, so they ran the old artifact and produced no log block (consistent with the #55 fail-closed path). The first scheduled run of the deployed artifact is due `2026-12-11 06:17` | `NOT VERIFIED` for the deployed artifact (invocation path itself proven firing daily) |

### Temperature thresholds vs hardware limits

The script applies one uniform pair to every sensor class:
`TEMP_WARN=60`, `TEMP_CRIT=70` (both env-overridable,
`DISK_HEALTH_TEMP_WARN` / `DISK_HEALTH_TEMP_CRIT`). The same pair gates hwmon
readings (CPU, NVMe, GPU) and the ATA SMART temperature (attributes 194/190).
Observed values are from B8 above and a read-only `smartctl -A` temperature
read: HDD attribute 190 shows device Min/Max histories spanning 30C to 43C
across the 4 disks; the NVMe temperature listing returned no threshold values,
so NVMe limits below are generic datasheet class values, labelled as such.

| Sensor class | Current WARN/CRIT | Recommended WARN/CRIT (future change) | Rationale |
|---|---|---|---|
| CPU package (`k10temp`/Tctl, Ryzen 7 5825U class) | 60 / 70 | 85 / 95 | AMD datasheet class maximum operating temperature (Tjmax) for this APU class is 105C (generic datasheet value; not read from device firmware, so confirm against the AMD product brief at change time). Observed 64C to 65C already sits in `WARN` on every run: permanent WARN noise. CRIT at 70C fires 35C below Tjmax, i.e. a routine loaded small-chassis APU temperature would raise a critical alert |
| Integrated GPU edge (same APU die) | 60 / 70 | 85 / 95 | Same silicon class as the CPU package; observed 56C to 57C. Generic junction limits for this class are far above 70C, so the CPU rationale applies |
| NVMe (hwmon composite/sensors) | 60 / 70 | 65 / 75 | Generic NVMe operating range is commonly 0C to 70C with throttling onset in the 70C class; device-specific thresholds were not reported by `smartctl` here (`NOT VERIFIED` on-device). Observed 35C on all sensors. Current pair is conservative-acceptable; 65/75 keeps margin below throttling without crying wolf |
| HDD (SMART 194/190) | 60 / 70 | 45 / 55 | Generic HDD operating maximum is commonly 55C to 60C depending on model (labelled generic; the disks report no explicit limit, only Min/Max history 30C to 43C). CRIT at 70C is above the usual operating maximum: a disk at 65C would be out of spec with only a `TEMP-WARN` log note and no alert. WARN 45 / CRIT 55 sits above the observed history and below the generic maximum |

Verdict: the uniform 60/70 pair is simultaneously too strict for the APU
die and too lax for the HDDs. It is **not** fixed in this ticket, because no
one-line constant can correct both classes: lowering CRIT toward 55 makes
the CPU permanently `CRITICAL` at its observed 64C to 65C, and raising it
toward 95 leaves HDDs unprotected above their operating maximum. The
correct fix is per-sensor-class thresholds (restructuring the hwmon loop and
the HDD branch, with new offline cases), which is out of the one-line scope
for this ticket. The script, its constants, and its tests are unchanged here;
the per-class change is recorded under #31 below.

### Notification mechanisms inventory (read-only)

Counts and types only; no recipient, address, or URL was read into this
document.

| Mechanism | Observed on the host (2026-12-10) | Verdict |
|---|---|---|
| PVE native notification targets | 1 target, type `sendmail`, origin `builtin` (the default target); 1 matcher. Recipient and actual delivery `NOT VERIFIED` | Present, delivery unverified |
| PBS notifications | No `proxmox-backup-manager` binary on this PVE host (PBS runs as a separate guest). The PBS guest evidence in [pbs-restore-drill.md](pbs-restore-drill.md) records 1 builtin matcher routing to the default mail target | Present on the guest, not on this host |
| System mail | `postfix` present and active, `sendmail` shim present; `ssmtp`, `msmtp`, `exim4` absent. Mail queue empty (count class 0). No `MAILTO` in the collector cron file or cron defaults | Present and idle; cron does not mail output today |
| Uptime Kuma guest | Present in the Docker guest inventory ([docker-inventory.md](docker-inventory.md)): restart `always`, role uptime/service monitoring. Not re-probed from the host in this ticket; no push/heartbeat is wired to the collector | `PASS` per inventory (running role), unwired to this collector |
| syslog / journal facilities | `systemd-journald` active (journal about 406 MiB on disk); `rsyslog` inactive. The collector's `logger` alerts land in the journal: 1 `ALERT` line for the 2026-12-10 CRC growth was observed. Delivery beyond the local journal `NOT VERIFIED` | Local only |
| smartd mail directive | `smartmontools` active with 1 `DEVICESCAN` line; active (non-comment) lines mentioning mail: 0. Mail examples exist only as comments | No (`smartd` does not mail today) |

### Recommendation: smallest notification delivery (design only)

Reuse the mail channel that already exists and that both PVE and PBS
builtins already route to: local postfix via the `sendmail` shim, to the
same operator mailbox the PVE builtin `sendmail` target uses. This adds no
new service, container, credential, or network path. Uptime Kuma stays a
different job (dead-man/heartbeat coverage, under #31): a push ping cannot
carry the CRC-delta content an operator needs, and wiring it now would be
the larger change.

Design (not implemented in this ticket):

- Extend `alert()` so that, when `DISK_HEALTH_NOTIFY_CMD` is set in the
host-side cron environment, the alert text is also piped to that command;
  when unset, behaviour is bit-identical to today (`logger` only), and all
25 offline cases keep passing unchanged. A failed notification attempt
must not change the exit-code contract; it is logged via `logger` and the
run continues.
- The recipient literal lives only in a root-only host file (mode `0600`)
pointing the notify command at `/usr/sbin/sendmail` with the fixed
recipient; it never enters the repository.
- Residual gap, stated openly: if the host, cron, or the collector itself
dies silently, no alert fires. That is the dead-man-switch item under #31,
not part of this smallest path.

Synthetic test design (executes nothing real; not executed in this ticket):

1. Offline, in the worktree: reuse the existing fake-`smartctl` harness
pattern with the CRC-growth fixture (current case `crc-growth`), run a
copy of the script with `DISK_HEALTH_STATE` and `DISK_HEALTH_LOG` pointing
at a temporary directory and `DISK_HEALTH_NOTIFY_CMD` pointing at a sink
command that appends its input to a temporary file. Assert: exit `1`,
the sink holds exactly the alert line with the delta, and no real state,
log, or mail path was touched (fake `smartctl` first on `PATH`, so no real
device is read and no SMART counter can change).
2. On-host staging variant (only inside a later gated ticket): same
environment overrides (temporary state/log directories, sink file as the
notify command, fake `smartctl` first on `PATH`), then remove the
temporary directory. Real `/var/lib/disk-health`, `/var/log` paths and the
real `sendmail` binary must not be reachable in this mode.
3. Only after 1 and 2 pass: one operator-approved real delivery through
the installed notify command to the designated mailbox, confirmed by the
operator and by an empty mail queue afterwards. That real-send step is a
gate in the later ticket, not part of this design.

Exact gated install steps (text only, for that later ticket; nothing here
was executed on the host):

1. Operator approves the script change (separate PR: `alert()` notify
   hook plus offline cases) and confirms the designated mailbox (recorded
   only in the root-only host file from step 4).
2. Back up the installed script and `/etc/cron.d/disk-health` to a dated
   directory under `/root` on the host, mode `700` (same pattern as the
   Gate A backup recorded above).
3. Install the reviewed script to `/usr/local/bin/disk-health.sh`, mode
   `0755`, via a temporary file moved into place; verify host `sha256sum`
   equals the repository artifact.
4. Add `DISK_HEALTH_NOTIFY_CMD` to the cron environment in
   `/etc/cron.d/disk-health` (keeping the existing `17 6 * * *` entry)
   naming a notify wrapper whose recipient literal exists only in a
   root-only (mode `0600`) host file; the schedule line itself is unchanged.
5. Run synthetic steps 1 and 2 above; then the single approved real
   delivery (step 3 of the test design) and confirm an empty mail queue.
6. Observe the next scheduled `06:17` run: exit contract unchanged, alert
   present in the journal, notification received, queue empty (class 0).

Rollback for that later change: restore script and cron file from the
step-2 backup, remove the `DISK_HEALTH_NOTIFY_CMD` line and wrapper,
`sha256sum`-verify the restored artifact. State files keep the same
one-number-per-disk format in both versions, so no baseline reset is
needed. Queued test mail, if any, is left for an explicit operator
decision (`postqueue` inspection first); nothing is flushed silently.

### Recommendation on #55, and what remains under #31

#55 criteria are met: A1 to A4 from the issue body all `PASS`, and deployed
checks B1 to B10 `PASS`. B11 is pending only by the calendar: the first
scheduled run of the deployed artifact (`2026-12-11 06:17`) has not happened
yet, while the daily cron invocation path is proven firing. **Recommendation:
close #55**, citing this section, and treat the `2026-12-11 06:17` scheduled
log block as a post-close confirmation under #31 (expected: 4 disk lines, 0
`UNKNOWN`, deltas against the current baselines). Keeping #55 open for the
threshold or notification topics is not recommended: neither was in #55
scope.

Remaining under #31 (monitoring/telemetry minimum):

- Confirm the first scheduled block of the deployed artifact (`2026-12-11
  06:17`, see B11).
- Per-sensor-class temperature thresholds (CPU/GPU 85/95, NVMe 65/75, HDD
  45/55 as recommended above) with offline cases; confirm the CPU Tjmax
  value against the AMD product brief at change time.
- Implement and gated-install the notification delivery designed above,
  including the synthetic tests and the single approved real send.
- The metric/exporter list proper from the #31 body (host exporters, PSI,
  retention, footprint and security notes) and a dead-man heartbeat so a
  silently dead collector is noticed; log retention beyond the single
  script-internal generation can be reviewed there too.

### Verification for this Wave B section

| Command | Result |
|---|---|
| `bash tests/disk-health/run.sh` (script untouched; regression check) | `PASS` (25 passed, 0 failed) |
| `shellcheck -S warning scripts/proxmox/disk-health.sh` | `PASS` (exit 0) |
| Host read-only `sha256sum`, mode, `smartctl --scan` / `--scan-open` type counts, journal CRON and `disk-health` tag reads, `pvesh` notification target/matcher counts, mail queue class, `smartd.conf` active-line counts | Collected as aggregates above; no host write |

NOT RUN in this ticket: the synthetic notification test (design only, by
ticket default), any real notification or mail delivery, any SMART
self-test or write-mode SMART command, the per-class threshold code change
(documented only; no one-line constant is safe, see verdict above),
`git push`, merge, or tag. The branch stays in `DEVELOPMENT` pending
explicit merge authorization.

### N1 implementation note (2026-12-11, issue #31, offline only)

Contract implemented in `scripts/proxmox/disk-health.sh`, following the
Wave B design above (doc wins where wording differed): when
`DISK_HEALTH_NOTIFY_CMD` is set, `alert()` additionally pipes the alert
line on stdin to that command (a single executable path, e.g. a
root-only wrapper that carries any recipient); no argument is passed.
When unset or empty, behaviour is identical to before (`logger` only).
A failing or missing notify command is logged via `logger` (stderr when
`logger` is absent), never recurses into `alert()`, and never changes
the exit-code contract or aborts the run. No recipient, address, or URL
literal was added to the script or the tests.

Test evidence (`tests/disk-health/run.sh`, before: 25 passed, 0 failed;
after: 29 passed, 0 failed, under both `bash` and `sh`): the 25 existing
cases pass unchanged with the hook unset; `notify-sink` asserts the
CRC-growth alert reaches a stdin sink exactly once with no argv and
exit `1`; `notify-failure` (command exits nonzero) and `notify-missing`
(command does not exist) still exit `1` with state written;
`notify-synthetic` is the Wave B synthetic end-to-end (fake `smartctl`
first on `PATH`, sink under the test tmpdir, a fake `sendmail` stub that
records any invocation and was not invoked, so no real mail path was
reachable). `shellcheck -S warning` and `bash -n` on the script: PASS.

Install remains GATED, unchanged from the gated steps above: a separate
approval is required before any host install, the root-only recipient
file and cron-environment wiring, and the single approved real delivery.
Rollback for the code change as implemented: unset
`DISK_HEALTH_NOTIFY_CMD` (restores the previous `logger`-only behaviour
with no state-format change), or restore the previous script version.
Nothing was installed on a host and no real notification was sent in
this ticket.

### N2 implementation note (2026-12-11, issue #31, offline only)

Per-class temperature thresholds implemented in
`scripts/proxmox/disk-health.sh`, replacing the single uniform
`60/70` pair that Wave B (above) already judged simultaneously too
strict for the APU die and too lax for the HDDs. WARN/CRIT semantics
and the exit-code contract are unchanged (hwmon/HDD WARN is a log
note only; CRIT alerts and exits `1`), and the log-line format is
unchanged: only the `threshold=` value now comes from the sensor's
class. No new host session was opened for this ticket; hwmon class
labels (`k10temp` Tctl, NVMe composite/sensors, integrated-GPU edge)
are taken from the Wave B / Ticket H observations recorded above.

Spec sources checked at change time, as Wave B required:

| Class | Primary source | Finding |
|---|---|---|
| AMD Ryzen 7 5825U Tjmax | AMD official support/specifications page for the 5825U, <https://www.amd.com/en/support/downloads/drivers.html/processors/ryzen/ryzen-5000-series/amd-ryzen-7-5825u.html> | `Max. Operating Temperature (Tjmax) 95C`. This contradicts the Wave B working assumption of a 105C-class Tjmax (Wave B labelled that value generic and deferred confirmation to change time); 95C is the exact value found, from AMD itself |
| HDD operating range (3.5-inch class exemplar) | Seagate BarraCuda 3.5 HDD data sheet DS2131.3-US2411, <https://www.seagate.com/content/dam/seagate/en/content-fragments/products/datasheets/barracuda-3-5-hdd/barracuda-3-5-hddDS2131-3-US2411-en_US.pdf> | `Operating (drive reported)`: min `10C`, max `60C` |
| NVMe operating range (class exemplar) | Samsung SSD 990 PRO data sheet Rev. 2.0, <https://download.semiconductor.samsung.com/resources/data-sheet/samsung_nvme_ssd_990_pro_datasheet_rev.2.0.pdf> | `Operating 0C to 70C (Measured by S.M.A.R.T. Temperature ...)` |

Thresholds implemented (old uniform pair -> new per-class pair):

| Sensor class (code path) | Old WARN/CRIT | New WARN/CRIT | Rationale vs Wave B recommendation |
|---|---|---|---|
| CPU package, hwmon `k10temp` | 60 / 70 | 85 / 90 | Wave B recommended 85 / 95 on the assumed 105C Tjmax. AMD's official 95C Tjmax (above) removes that margin: CRIT at 95 would sit exactly at Tjmax with none left. CRIT is therefore adjusted down to 90 (5C below Tjmax); WARN 85 (10C below Tjmax, Wave B value retained) still clears the observed 64C-68C range that sat in permanent WARN under 60/70 |
| Integrated GPU, hwmon `amdgpu` chip or `edge` label | 60 / 70 | 85 / 90 | Same APU die class as the CPU package (Wave B), so the CPU pair applies; mapping is by chip name or the `edge` label, never by `hwmonN` number |
| NVMe, hwmon `nvme` chip (composite/sensors) | 60 / 70 | 60 / 70 | Wave B recommended 65 / 75, but the Samsung class exemplar above caps operation at 70C, so a 75C CRIT would sit above the operating maximum. Both values are adjusted down 5C; the pair is now an explicit NVMe class (independently tunable) even though its numbers match the old uniform pair. The host device's own threshold stays `NOT VERIFIED` (Wave B: `smartctl` reported none), so this remains a labelled generic class value |
| HDD, SMART attribute 194/190 | 60 / 70 | 45 / 55 | Wave B recommendation retained: the Seagate exemplar's 60C drive-reported maximum puts CRIT 55C five degrees below the limit and WARN 45C above the observed 30C-43C history, instead of the old CRIT 70C that sat above the usual operating maximum |
| Any other hwmon chip (unclassified) | 60 / 70 | 60 / 70 | Unchanged generic fallback: an unknown sensor keeps the previous conservative pair rather than inheriting a class it may not belong to |

Configuration shape: each class keeps env-overridable WARN/CRIT in
the script's existing naming style (`DISK_HEALTH_TEMP_CPU_WARN` /
`_CRIT`, `_NVME_`, `_HDD_`, `_GENERIC_`), with the defaults above;
blank/non-numeric values fall back to the class default and each
pair is clamped so CRIT is never below WARN. When the legacy
`DISK_HEALTH_TEMP_WARN` and/or `DISK_HEALTH_TEMP_CRIT` is set
non-empty, it still overrides the corresponding side for every
class, so existing operator/test overrides keep their meaning
(offline cases 21-22 rely on this and pass unchanged).

Test evidence (`tests/disk-health/run.sh`, before: 29 passed,
0 failed; after: 39 passed, 0 failed, under both `bash` and `sh`):
the 29 existing cases pass; case 23 (`hdd-temperature`, 45C) now
asserts `TEMP-WARN(threshold=45)` with a test comment recording
that 45C moved from below the old uniform WARN to exactly the new
HDD WARN boundary, its reading intent preserved. Ten boundary
cases were added with no legacy override set, so the per-class
defaults are exercised: CPU `k10temp` 84C ok / 85C WARN (exit 0) /
90C CRITICAL (exit 1); NVMe `nvme/Composite` 59C ok / 60C WARN /
70C CRITICAL; HDD SMART 44C (no temp note) / 45C TEMP-WARN /
55C TEMP-CRITICAL (exit 1); `amdgpu/edge` at 85C WARN proving the
GPU mapping to the CPU class. `shellcheck -S warning` on the
script: PASS.

Install remains GATED: this changes collector code only. Learning
the new thresholds on the host needs a separate approval (install
the reviewed script under the same gated pattern recorded above,
then observe the next scheduled run; the previously permanent CPU
WARN at 64C-68C should disappear and HDD WARN should appear only
at or above 45C). No host install, host run, live hwmon/SMART
re-read, or real alert delivery was performed here. Rollback:
restore the previous script version (or, without touching the
installed file, set legacy `DISK_HEALTH_TEMP_WARN=60` and
`DISK_HEALTH_TEMP_CRIT=70` in the cron environment to reproduce
the old uniform behaviour for every class); the `.crc` state
format is unchanged, so no baseline reset is needed either way.

NOT RUN in this ticket: host install or any host mutation, live
host temperature re-read, SMART self-test or write-mode SMART
command, real notification delivery, `git push`, merge, or tag.
The branch stays in `DEVELOPMENT` pending explicit merge
authorization.

### N3 pointer: B11 + exporter decision (2026-12-11, issue #31)

Read-only SSH observed at `2026-12-11 01:46+01:00` (host clock).
B11 verdict: **NOT YET DUE**. The log contains 0 lines dated
`2026-12-11` (present: `2026-12-10`, 18 lines, last block at 19:12
with CRC deltas all `+0`), and no CRON record for today up to the
observation time. The next expected scheduled run is
`2026-12-11 06:17`; the cron file still holds exactly 1 schedule
entry. The installed artifact remains the Gate A one (SHA-256 prefix
`f4b34983bd07`, mode `755`); the N1/N2/N3 code is not installed. The
full exporter-presence classes, the Option A decision with metric
mapping, footprint/security notes, and the gated install plan with
rollback are recorded in the standalone document
[exporter-decision.md](exporter-decision.md) (the N3 section exceeded
150 lines, so it lives there instead of being appended here). No
host install, daemon, or mutation was performed in N3.

### B11-fix note: cron PATH sbin blindness (2026-12-11, issues #31/#55 follow-up)

Offline code, test, and doc change only. No host install or host
change was made in this ticket.

Evidence timeline (host evidence collected by the master session):
the daily cron run fired at `2026-12-11 06:17:01` (cron file line
`17 6 * * * root /usr/local/bin/disk-health.sh`, with no `PATH` or
`MAILTO` set); in the same second the journal recorded
`UNKNOWN smartctl not found`; `/var/log/disk-health.log` stayed at
mtime `2026-12-10 19:12` with no new log lines, and the state-dir
CRC baselines were untouched since `2026-12-10 19:12` (the lock file
also dates from Dec 10). Manual login-shell runs on the same host
worked, so the collector was blind only under cron.

Root cause: the script resolved `smartctl` with
`command -v smartctl || fail "smartctl not found"` against the
inherited `PATH`. On Debian/PVE `smartctl` lives in `/usr/sbin`,
which a cron `PATH` (`/usr/bin:/bin` class) does not include, so the
run failed closed before device discovery and wrote no log lines.

Fix (`scripts/proxmox/disk-health.sh`, immediately after `set -u`,
before anything uses an external command):

```sh
PATH="${PATH:-/usr/local/bin:/usr/bin:/bin}:${DISK_HEALTH_SBIN_DIRS:-/usr/local/sbin:/usr/sbin:/sbin}"
export PATH
```

The sbin dirs are appended, never prepended, so an explicitly
configured `PATH` (including the test fake bin) still wins; no
dedup is attempted. An unset `PATH` falls back to a standard
default first, unbound-safe under `set -u`.

External-command coverage, verified against the script source:

- Rescued by the appended sbin dirs: `smartctl` (in `/usr/sbin` on
  Debian/PVE, the proven failure). `lvs`/`vgs` are sbin-class tools
  on Debian and gain the same coverage; the capacity reads stay
  best-effort, so absent LVM tools are still skipped silently.
- Already covered by a cron `PATH` in `/usr/bin`/`/bin`: `jq`,
  `flock`, `logger`, `awk`, `sed`, `date`, `cat`, `wc`, `mv`,
  `mktemp`, `rm`, `mkdir`, `tr`, `cut`.
- Shell builtins only: `printf`, `[`, `case`, `command`, redirection.
- Not used by the script (no invocation in source): `grep`, `stat`,
  `basename`.

Test design (`tests/disk-health/run.sh`, new case 55
`cron-path-sbin`): the test cannot write the real `/usr/sbin`, so
the appended list is the env-overridable `DISK_HEALTH_SBIN_DIRS`
with the standard list as its default (option a). This stays tiny
(one documented variable, defaulting to the standard dirs) and
keeps the cron case hermetic and actually exercised everywhere,
whereas skip-if-unwritable (option b) would leave the cron path
untested on most development hosts. Case 55 phase 1 runs with a
curated cron-class `PATH` (symlinks to the `/usr/bin`-class tools,
no fake bin, no sbin) and the fake `smartctl` only in a fake sbin
dir named by `DISK_HEALTH_SBIN_DIRS`, and asserts exit `0`, a log
line, and the CRC baseline written via that fake `smartctl`.
Phase 2 repeats with a working fake `smartctl` first on `PATH` and
a broken one in the appended sbin dir, proving append never
prepends. The existing direct-invocation cases (`no-smartctl`,
`no-jq`, capacity-missing) now point `DISK_HEALTH_SBIN_DIRS` at a
nonexistent dir so a real `/usr/sbin` tool cannot leak into a
curated restricted `PATH`.

Follow-up, noted not done here: set an explicit `PATH` in the
Ansible-managed cron file as defense in depth. Ansible was not
edited in this ticket; the script fix alone removes the blindness.

Install remains **GATED**: this fix is not installed on the host
and ships only bundled with the N1-N4 deploy pack approval.
Rollback after a future install is the previous script version
reinstalled to `/usr/local/bin/disk-health.sh`; the state/log
formats are unchanged, so baselines need no reset.

NOT RUN in this ticket: host install, any host run (cron or
manual), `git push`, merge, or tag.
