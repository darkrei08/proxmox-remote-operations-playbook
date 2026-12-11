# Exporter decision: minimum telemetry for the host (issue #31, Ticket N3)

Status: **DESIGN + OFFLINE CODE** (2026-12-11). Decision A below was
implemented offline behind `DISK_HEALTH_METRICS_FILE`; nothing was
installed on the host and no daemon was added. The B11 scheduled-run
confirmation and the read-only exporter-presence classes are recorded
in [disk-health-deployment-evidence.md](disk-health-deployment-evidence.md)
(N3 pointer section) and summarized in the first two subsections here
so this document stands alone.

## N3 exporter decision + B11 confirmation (2026-12-11, issue #31)

DESIGN + OFFLINE CODE ONLY. Nothing was installed on the host, no
daemon was added, and no host state was mutated. Host contact was
read-only SSH only, observed at `2026-12-11 01:46+01:00` (host clock).
Aggregates, counts, and classes only; no address, hostname, serial,
or device-to-bay/guest mapping is recorded.

### B11 verdict: NOT YET DUE

| Check | Observation at 01:46+01:00 | Verdict |
|---|---|---|
| Log dated `2026-12-11` | 0 lines. Log dates present: `2026-12-08` (4 lines), `2026-12-10` (18 lines) | No scheduled block yet |
| Journal CRON for `disk-health` today | 0 records in today's window up to the observation time; the `06:17` window itself is still in the future | `NOT YET DUE` |
| Next expected scheduled run | `2026-12-11 06:17` (unchanged cron schedule) | Pending by the calendar |
| Cron schedule entries | Exactly 1 non-comment entry, `17 6 * * * root /usr/local/bin/disk-health.sh` (a second matching line in the file is the `#` comment header, not a schedule entry) | Single entry confirmed |
| Last recorded block (for class reference) | `2026-12-10 19:12` manual runs of the Gate A artifact: 5 hwmon lines (35C-65C), 4 disk lines (HDD 34C-37C), CRC deltas all `+0`, 0 `UNKNOWN` | Class reference only |
| Installed artifact today | SHA-256 prefix `f4b34983bd07`, mode `755`: still the Gate A artifact. The N1/N2 code and this N3 code are **not** installed | Installed != repository |

Precise B11 state: the first scheduled run of the deployed artifact
has **not** happened at observation time. It is due `2026-12-11
06:17`. The expected block, when it lands, is 5 hwmon lines plus 4
disk lines with CRC deltas against the `2026-12-10` baselines; that
confirmation remains a future read-only check, not a result claimed
here.

### Exporter presence classes (read-only, 2026-12-11 01:46+01:00)

| Surface | Class observed | Verdict |
|---|---|---|
| `node_exporter` binary / exact process / unit | 0 / 0 / absent (inactive) | Absent |
| Prometheus server binary / exact process / unit | 0 / 0 / absent | Absent |
| `prometheus-pve-exporter` package / unit / exact process | 0 / absent / 0 | Absent |
| TCP listeners `:9100` / `:9090` / `:9273` (pve-exporter class) | 0 / 0 / 0 | No exporter listener |
| TCP listener `:8006` | 1 | This is the PVE API HTTPS listener class, not an exporter |
| `rrdcached` unit / Debian package / exact process | present / 1 / 1, `active/running` | Running (existing coarse RRD path from the audit) |
| PSI files `/proc/pressure/{memory,io,cpu}` | all readable | Present, read by samplers today |
| Memory class at observation | `MemAvailable` about 5.3 GiB of 62 GiB, swap free about 2 MiB | Memory-tight host (see decision) |

### Decision: Option A (collector-emitted metrics file, no new daemon)

Primary decision: **A**. The collector optionally emits a Prometheus
text exposition file behind `DISK_HEALTH_METRICS_FILE`; nothing new
listens on the host. Reasons, tied to the evidence:

- **#36 fit.** The benchmark profiles (P0-P4 in
  [optimization-benchmark.md](optimization-benchmark.md)) sample PSI,
  swap rates, `MemAvailable`, thin usage, and guest aggregates at 60 s
  intervals through the read-only sampler. A daily collector file
  cannot replace that sampler, and the metrics the collector already
  observes (temperatures, CRC, realloc, pending) are exactly the ones
  a textfile can carry without new collection cost. ARC and NFS
  latency live inside the NAS guest / on clients, where neither a host
  nor a guest `node_exporter` on the hypervisor sees them directly.
- **Footprint.** A adds zero always-on process, port, or package. The
  file is overwritten once per daily run (size class below 2 KiB). B
  would add an always-on daemon on a host measured at about 5.3 GiB
  `MemAvailable` with swap essentially full at observation time, and
  evenings are already the tight class recorded in the benchmark
  baseline. A future Prometheus server, if ever approved, belongs in
  a guest, not on this hypervisor.
- **Security.** A opens no socket and adds no credential. The file is
  created by `mktemp` (mode `0600`) in its target directory and
  renamed into place, and its labels carry only the device basename
  and the sanitized hwmon sensor/class tokens: no serial label, so no
  serial leaks into a scrapeable artifact and label cardinality stays
  at one series per device/sensor per run. `node_exporter` has no
  native authentication; exposing it would need a bind/ACL decision
  (localhost-only would make it unscrapeable from a guest; LAN bind
  would expose unauthenticated metrics). That trade is not paid now.
- **Rollback.** A rolls back by unsetting one environment variable
  (and deleting one file): no package removal, no unit, no port, no
  state-format change. This mirrors the N1 notify hook's rollback.
- **Honest transport gap.** A textfile on the host is not remotely
  scrapeable by itself. How a future guest-side Prometheus would read
  it (copy mechanism, permissions, key) is a separate gated decision
  and is **NOT DONE** here; no Prometheus exists on this host today
  (presence table above). Until then the file is a local, machine-
  readable mirror of the log block, consumable by a future local
  reader. Re-opening B for transport is a new decision, not implied.

Rejected: **B** (host `node_exporter`) duplicates the collector for
SMART, adds an unauthenticated listening service and its scrape load
to a memory-tight host, and still does not supply ARC/NFS/guest
metrics. **C** (guest-side scraping only) cannot see host ATA SMART:
a passthrough guest sees SMART as unavailable (script header), so the
CRC/temp signal that matters most would be lost, while host PSI/thin
would still need a host-side source.

### Metric mapping (#36 needs -> source today -> chosen path)

| #36-needed metric | Source today | Path under decision A |
|---|---|---|
| Disk + hwmon temperatures | Collector log (hwmon + SMART 194/190) | **A emits** `disk_health_disk_temperature_celsius`, `disk_health_hwmon_temperature_celsius{sensor,class}` |
| CRC absolute + per-run delta, realloc, pending | Collector log + `.crc` state | **A emits** `disk_health_crc_errors_total`, `disk_health_crc_errors_delta`, `disk_health_reallocated_sectors_total`, `disk_health_pending_sectors_total` |
| Collector outcome (devices/alert/unknown, run time) | Exit code + log lines | **A emits** `disk_health_devices_total`, `disk_health_alert`, `disk_health_unknown`, `disk_health_run_timestamp_seconds` |
| PSI memory/io/cpu (avg + total deltas) | `/proc/pressure/*` readable; #36 sampler at 60 s | Not emitted by A. Benchmark source stays the sampler; a long-term TSDB series for host PSI remains an open, separate decision |
| Swap rates (`pswpin`/`pswpout`, `si`/`so`), `MemAvailable`, `pgmajfault` | `/proc/meminfo`, `/proc/vmstat`, `vmstat` sampler | Not emitted by A; sampler only |
| Load average, CPU util/frequency class | `/proc/loadavg`, cpufreq sampler reads | Not emitted by A; sampler only |
| Thin-pool data%/metadata%, VG free | `lvs`/`vgs` sampler (Wave I daily collector reads are a separate, unimplemented proposal) | Not emitted by A; sampler only |
| ARC size/hit ratios, L2ARC returns | NAS-guest `arcstats` only (Wave D trial gate) | Guest-side only; host collector cannot see it. Unchanged by A |
| NFS latency, storage `await` | P4 client-side timing; `iostat` presence `NOT VERIFIED` in #36 | `NOT AVAILABLE` as a continuous metric today; no path in A (honest gap) |
| Guest aggregates, admission decisions | Leaf cgroup sampler; admission `NOT APPLICABLE` until activated | Not emitted by A; unchanged |

### Footprint, security, retention (for A)

- File size class: 20 HELP/TYPE lines plus about 29 samples (4 disks x
  5 series at most, 5 hwmon series, 4 run gauges) for the current
  device/sensor counts: below 2 KiB, overwritten in place each run.
- Write path: `mktemp` a hidden temp file in the **same directory** as
  the target (mode `0600` from `mktemp`), then rename over the target.
  The rename is atomic on the same filesystem; a reader never sees a
  half-written file, and a failed write leaves the previous file (and
  its stale run timestamp) in place for the next reader to notice.
- Failure semantics (same precedent as the N1 notify hook): a failed
  metrics write is logged via `logger` as `UNKNOWN` but never changes
  the exit-code contract and never aborts the disk checks. Runs that
  fail before the write (`fail()` paths) do not touch the file at all.
- Labels: device basename and sanitized sensor/class tokens only. No
  serial, device path, address, or guest identifier. Caveat, stated
  openly: a device basename can change across reboots, so per-device
  series identity across reboots is not stable; adding a serial label
  to fix that was rejected (leak + cardinality).
- Retention: the file itself keeps no history (overwrite). History
  would exist only if a future TSDB scrapes it and keeps its own
  bounded retention, decided at that future gate. The collector log's
  existing single-generation rotation is unchanged.

### Gated install plan for A (text only; NOT DONE in this ticket)

1. Separate operator approval for installing this script version.
2. Back up the installed script and `/etc/cron.d/disk-health` to a
   dated directory under `/root` on the host, mode `700` (Gate A
   pattern recorded above).
3. Install the reviewed script as `/usr/local/bin/disk-health.sh`,
   mode `0755`, via a temporary file moved into place; verify the
   host SHA-256 equals the repository artifact.
4. Add `DISK_HEALTH_METRICS_FILE=/var/log/disk-health.prom` to the
   cron environment in `/etc/cron.d/disk-health`, keeping exactly the
   one existing `17 6 * * *` schedule line.
5. Verify at the next scheduled run: the file exists, its
   `disk_health_run_timestamp_seconds` is that run's time, sample
   classes match the log block (temps, CRC delta classes), no temp
   file is left behind, and no new listener appeared (`:9100`/`:9090`
   listener counts still 0, no new unit).
6. Rollback: remove the `DISK_HEALTH_METRICS_FILE` line from the cron
   environment and delete `/var/log/disk-health.prom` (behavior
   returns to exactly the pre-A collector), or restore the step-2
   script/cron backup and SHA-verify. `.crc` state format is
   unchanged either way; no baseline reset is needed.

### Option A code as implemented (offline only)

`scripts/proxmox/disk-health.sh`: when `DISK_HEALTH_METRICS_FILE` is
set, per-run series are accumulated only from readings the run
already made (no extra `smartctl` call, no new host file read) and
written by `write_metrics()` at the end of the run, before the
exit-code decision. Unset/empty writes no file and touches no new
path. `tests/disk-health/run.sh` gained cases 40-42: `metrics-unset`
(no `.prom` file anywhere), `metrics-enabled` (exact sample lines for
CRC total/delta, realloc, pending, disk/hwmon temps, run gauges;
TYPE counter header; numeric timestamp; every non-comment line
matches the sample grammar; no serial anywhere in the file; no
leftover temp file), and `metrics-write-failure` (unwritable target:
exit contract unchanged, disk log line still written, no partial
file). All 39 pre-existing cases run with the variable unset and pass
unchanged, which is the byte-identical-behavior evidence for unset.

### Acceptance criteria (#31, verbatim) - status

- [x] Metric list mapped to each ticket's acceptance criteria.
  Evidence: the mapping table above covers every #36 profile metric;
  gaps (`NOT AVAILABLE` NFS/`await`, host PSI as TSDB series) are
  stated as gaps, not filled by assertion.
- [x] Footprint estimate and security notes.
  Evidence: footprint/retention paragraphs above, grounded in the
  01:46 presence/memory classes and the no-socket design.
- [x] Install plan with rollback.
  Evidence: the gated plan above. The plan is complete; executing it
  (host install) is `NOT DONE` and remains a separate approval -
  the #31 body itself gates host installation separately.

| Command | Result |
|---|---|
| `bash tests/disk-health/run.sh` | `PASS` (42 passed, 0 failed) |
| `sh tests/disk-health/run.sh` | `PASS` (42 passed, 0 failed) |
| `shellcheck -S warning scripts/proxmox/disk-health.sh` | `PASS` (exit 0) |
| `bash -n` / `sh -n` on script and tests | `PASS` |
| Host read-only SSH (B11 log-date counts, cron schedule count, exporter presence classes, PSI readability, memory class) | Collected as aggregates above; no host write |

NOT RUN in this ticket: the `2026-12-11 06:17` scheduled-run
confirmation itself (not yet due at observation; next expected time
recorded above), any host install of the N1/N2/N3 code, any exporter
or Prometheus install, any remote scrape transport, any SMART
self-test or write-mode SMART command, `git push`, merge, or tag.
The branch stays in `DEVELOPMENT` pending explicit merge
authorization.
