# Memory/swap busy-window measurement evidence (issue #23, 2026-12-11)

Dated read-only evidence record for the trigger evaluation of the conditional zswap candidate. The governing policy, thresholds and rollback remain in [memory-and-swap-policy.md](memory-and-swap-policy.md) (section "Trigger metrics that would reopen the zswap candidate"); this file holds only the 2026-12-11 measurements and verdicts.

## Busy-window measurement addendum (issue #23, 2026-12-11)

Read-only measurement addendum. No kernel, sysctl, module, swap, or guest
change was made for this addendum. It evaluates the trigger table in the Wave F
section above ('Trigger metrics that would reopen the zswap candidate') against
master-collected host evidence from a busy window on 2026-12-11 (load about 20,
multiple agent sessions). No address, hostname, guest identifier, or serial
appears here. Wave F numbers above are not altered by this addendum.

Workload caveat, stated once and applied throughout: the 2026-12-11 window is a
busy multi-session window, whereas the Wave F comparison points (swap delta
0.66 pages/s, memory PSI `full` 0.00) were measured under the Wave F sample
conditions. The rates below are therefore not a like-for-like trend from Wave F;
they are a higher-load operating point evaluated against the same fixed
thresholds.

### Evidence

Sustained sampler (20 samples at 15 s intervals, 285 s span):

- `/proc/vmstat` `pswpin`+`pswpout` delta 16,874 pages = 59.21 pages/s average.
- `pgmajfault` delta 28,075 = 98.51/s average.
- `MemAvailable` min 4.31 GiB, max 5.88 GiB, first 5.82 GiB declining to last
  4.33 GiB; 0/20 samples below 4 GiB, 20/20 samples below 8 GiB.
- Memory PSI `full` avg300 range 0.03-0.07 across the sampler samples.

10-minute PSI series (10 samples at 60 s intervals): memory `some` avg300
0.13-0.24, memory `full` avg300 0.10-0.16; IO `some` avg300 about 0.44 at the
snapshot; CPU `some` avg300 about 17-24.

Snapshot at 10:00 CET: swap 16383/16383 MiB used (100%, free about 184 KiB),
`MemAvailable` 4570 MiB, `MemTotal` 63715 MiB, and `vmstat` `si`/`so` near zero
in 1 s samples at that instant (swap full, but little instantaneous traffic at
that moment).

### Trigger verdicts

| # | Trigger (threshold from the table above) | Verdict | Measured value |
|---|---|---|---|
| T1 | Memory PSI `full` avg300 at or above 1% sustained for 10 min, in at least two distinct windows | NOT FIRED | Max 0.16 in the 10-minute series (0.03-0.07 across the sustained sampler); no window reached 1%, and a second distinct busy window would still be needed for a T1-style claim |
| T2 | Swap rate (`pswpin`+`pswpout`) above 100 pages/s sustained over 5 min | NOT FIRED | 59.21 pages/s average over the 285 s sustained sampler. This is the closest trigger to firing; it still does not cross 100 pages/s |
| T3 | `pgmajfault` delta above 10/s sustained over 10 min with rising IO PSI `full` avg60 | NOT FIRED | Fault rate 98.51/s exceeds 10/s, but it was measured over 5 min only (not the required 10 min), and IO PSI `full` avg60 was about 0.00-0.05 and not rising. The conjunction fails |
| T4 | `MemAvailable` below 4 GiB for 5 min while memory PSI `full` avg300 is above 0 | NOT FIRED | Minimum 4.31 GiB; 0/20 samples below 4 GiB. The declining trend (first 5.82 GiB to last 4.33 GiB, with 20/20 samples below 8 GiB) is recorded as a watch item, not a firing |

### Conclusion

No trigger fired in this busy window. The zswap candidate stays on paper: the
status-quo disk swap plus Wave E right-sizing remains the recommendation, and no
compressed-swap trial is justified by this addendum. T2 is the closest trigger
(59.21 pages/s against a 100 pages/s threshold) and should be watched in future
busy windows. The preconditions from the trigger table are unchanged before any
trial: Wave E admission/right-sizing underway with the full disk swap draining
(not growing), a fresh backup check, and the 1 h baseline sampler. A second
distinct busy window is still needed before any T1-style claim can be made.
