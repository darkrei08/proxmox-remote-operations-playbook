# Benchmark plan

How to prove that a host change on `pve.example` actually helped, without risking the
guests. Every optimization ticket on the map is judged against this plan.

## Rules

1. **One change at a time.** A bundle of changes cannot be attributed.
2. **Baseline first, twice.** Two baseline runs are required before the first change,
   so run-to-run noise is known before any improvement is claimed.
3. **Same scenario, same load.** The scenario script and the guest state are recorded
   with each run.
4. **Rollback value recorded before the run**, in the ticket.
5. **No result, no change.** A change that is neutral or worse is reverted, not kept
   because it is a best practice.
6. **Quiet host for I/O numbers.** No agent burst, no backup, no `apt` during the run;
   the host load is recorded with the result.

## Scenarios

| Id | Scenario | Load | Duration |
|---|---|---|---|
| S1 | Idle | 12 guests running, no agent, no backup | 10 min |
| S2 | NAS read | sequential 4 KiB and 1 MiB reads from the NFS export | 5 min each |
| S3 | NAS write | sequential 4 KiB and 1 MiB writes | 5 min each |
| S4 | Random small I/O | 4 KiB random read/write on the NVMe-backed guest disk | 5 min |
| S5 | Agent burst | 8 concurrent Pi agents doing a fixed repository task | 15 min |
| S6 | Container burst | `apt upgrade` inside the busiest container | 10 min |
| S7 | Windows VM interactive | boot plus a fixed application launch | 10 min |
| S8 | Backup window | one vzdump of a container, then of the NAS VM | as scheduled |

## Metrics per run

| Metric | Source |
|---|---|
| Available memory, swap used | `/proc/meminfo`, `vmstat` |
| PSI memory/IO/CPU `some`, `full` (avg10, total delta) | `/proc/pressure/*` |
| Swap in/out bytes | `/proc/vmstat` delta |
| Guest NFS latency p50/p95/p99 | `fio` on the NFS mount |
| NVMe latency p95/p99, queue depth | `fio --lat_percentiles=1` |
| Thin-pool data/metadata percent | `lvs` |
| CPU per-process, load | `pidstat`, `/proc/loadavg` |
| KSM pages shared and CPU | `/sys/kernel/mm/ksm/*` |
| Agent wall-clock per fixed task | Pi/Herdr log |
| Errors in `dmesg` / journal | `journalctl -p err` |

Wall clock for S5 is the user-facing number: the same task set must take less time, or
the same time with fewer stalls, after the change.

## Procedure per ticket

1. Record baseline: S1 + the scenarios the ticket touches, twice.
2. Apply the change in one approved unit.
3. Re-run the same scenarios, twice.
4. Compare medians; report p50 and p95, not single runs.
5. Keep the change only if it improves the target metric without regressing another by
   more than the noise band measured in step 1.
6. Otherwise roll back with the recorded value and close the ticket with the evidence.

## Evidence format

A markdown table per run in the ticket, plus the raw `fio`/`pidstat` output attached as
a file. `NOT RUN` when a scenario could not be executed safely, with the reason. A
green unit test is not a benchmark result.

## Hazards

- S8 (backup) writes to the same single NVMe: run it in the scheduled window, not
  during S2/S3.
- S5 must be killed cleanly if the admission policy enters Stop.
- The degraded HDD passed to TrueNAS can abort long runs: record the failure, do not
  hide it.
