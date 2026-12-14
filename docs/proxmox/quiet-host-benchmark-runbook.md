# Quiet-host benchmark runbook (#36 H16, STAB-09 #211)

Status: **RUNBOOK ONLY — no run executed by this document**. The
quiet-host P0, profiles P1-P4 and every B arm stay `NOT RUN` until the
operator opens an approved quiet window. Source protocol:
[optimization-benchmark.md](optimization-benchmark.md) sections 1, 4, 5
(governs caps, repetitions and verdicts). This runbook only makes that
protocol copy-pasteable; where they differ, the benchmark design wins.

Hard prohibitions (unchanged from #36): no guest shutdown/start, no
reboot, no configuration change, no `fio` write hammering outside an
explicitly approved P2/P4 arm, no benchmark while agents or backups are
active unless the profile explicitly allows observation.

## 0. Window approval (operator-owned, recorded before any command)

1. Operator declares the quiet window: date, start/end (CET), and the
   profiles allowed inside it. No window = no run.
2. Record in the run header: operator name/handle, window bounds,
   host load class at declaration, and this runbook's commit id.
3. Abort authority: the operator (or anyone observing a stop condition
   in section 4) stops the run immediately; aborted runs are recorded
   as aborted, never averaged (benchmark-plan rule).

## 1. Pre-flight (every run, recorded in the run header)

All commands below are read-only (`ssh -i ~/.ssh/herdr-home -o
BatchMode=yes -o IdentitiesOnly=yes root@<pve-host> '<cmd>'` from the
trusted workstation; substitute the operator inventory host, never a
tracked placeholder).

- [ ] No active backup/GC/prune/verify: `pvesh get /cluster/tasks
  --typefilter backup` and the PBS task list show no heavy task
  (P3 observation may overlap the 02:00 chain; it observes only).
- [ ] Thin pool fresh read: `lvs -o lv_name,data_percent,metadata_percent`
  — data < 85%, metadata < 60%, else abort before sampling.
- [ ] `MemAvailable` sampled immediately before launch (`free -m` /
  `/proc/meminfo`): at or above the 6 GiB cap; a stale pass is no pass.
- [ ] CRC delta noted from the last disk-health log block
  (`tail -n 50 /var/log/disk-health.log`); any new jump aborts
  storage-touching profiles P3/P4.
- [ ] Memory PSI: `cat /proc/pressure/memory` — `full` avg300 <= 5%;
  `journalctl -b -k --grep=oom` (or current-boot equivalent) empty.
- [ ] State read-backs recorded: CPU governor/EPP, ARC param/`c`/`c_max`,
  zswap state, guest running count (`qm list` / `pct list` counts only).
- [ ] Tool presence recorded, never installed mid-run: `command -v fio
  iostat vmstat` — absent tool means that metric is `NOT AVAILABLE`.
- [ ] Covariates recorded: Sunday scrub (Sun 00:00), PBS verify job
  (Sun 05:00), any snapshot/backup scheduled inside the window.

Header template (fill per run, one block per profile/arm):

```text
run_id: <yyyymmdd>-<profile>-<arm>-<n>
window: <start CET> .. <end CET>   operator: <handle>   runbook: <commit>
preflight: thin=<data%>/<meta%> memavail=<MiB> psi_full_avg300=<v> crc=<class>
tools: fio=<present|absent> iostat=<present|absent> vmstat=<present|absent>
covariates: <scrub/verify/backup overlaps or none>
```

## 2. Profiles and exact commands (read-only samplers)

P0 — Idle observation (10 min + 2 min unrecorded settle, min 2 runs):
no induced load. Sampler every 10 s, three rounds minimum:

```bash
cat /proc/loadavg /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io
free -m; grep -E 'MemAvailable|Swap' /proc/meminfo
vmstat 1 5
lvs -o lv_name,data_percent,metadata_percent,vg_free
cat /sys/kernel/zswap/enabled 2>/dev/null || echo NOT_AVAILABLE
```

P1 — Normal activity (30 min): same sampler every 30 s; record load
class so quiet and busy P1 are never compared as equal.

P3 — Storage observation (observe-only): `iostat -xz 5` if present
(else `NOT AVAILABLE`), NFS mount read-back
(`findmnt -t nfs,nfs4 -o TARGET,SOURCE,OPTIONS`), disk-health tail.
P3 never launches load; it may overlap the 02:00 chain by observing.

P2/P4 (agent burst / synthetic load): **only** under a separately
approved arm definition in optimization-benchmark.md section 4, with
the fixed concurrency and hard duration caps stated there. This
runbook does not authorize them.

Boot time: `NOT RUN` unless the operator separately approves a reboot
window; never induced by a benchmark run. Restore drill: reference the
already-executed Gate 2B evidence in
[pbs-restore-drill.md](pbs-restore-drill.md); do not re-run under this
runbook without its own approval.

## 3. Repetition, variance, verdicts

- Minimum 2 measured runs per profile per arm (1 discarded warm-up for
  P2/P4 only). Report median **and** range for every metric.
- If arm-A and arm-B ranges overlap on the target metric, verdict is
  `NO CLAIM (within noise)`; keep the recorded numbers, claim nothing.
- Every claimed improvement needs a measurement; every
  non-improvement is stated (same rule as #36 acceptance).
- Never average across unlike windows (busy vs quiet, different
  covariate sets). Busy-window P0 (2026-12-11) is labelled busy and
  never compared as idle.

## 4. Stop conditions (abort immediately, record as aborted)

- `MemAvailable` sample at/below the 4 GiB line with the Wave F
  benchmark line applied per optimization-benchmark.md section 4.
- Thin data >= 85% or metadata >= 60% on any fresh read.
- Memory PSI `full` avg300 > 5% sustained over two sampler rounds.
- Any temperature class above 85 C (CPU package class).
- Any OOM kill, guest stall report, NFS client timeout, or journal
  I/O error during the window.

## 5. Expected evidence (what "done" looks like)

Per profile/arm: the filled run header, raw sampler outputs with
timestamps and exit codes, median+range per metric, covariate list,
verdict per metric (`PASS`/`NO CLAIM`/`NOT AVAILABLE`), and an explicit
`NOT RUN` list for anything skipped. That package is what closes the
quiet-host item on #36; until it exists, quiet-host P0 stays `NOT RUN`.

## Verification (this document)

- Markdown link check + privacy scan on this file: see PR #211 body.
- `NOT RUN`: execution of any profile in this runbook.
