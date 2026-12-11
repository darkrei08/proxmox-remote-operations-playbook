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

## Second busy-window measurement addendum (issue #23, 2026-12-11, later window)

Read-only measurement addendum for a second, distinct busy window later on
2026-12-11 (master-collected host sampler, host load about 20). No kernel,
sysctl, module, swap, or guest change was made for this addendum. No address,
hostname, guest identifier, or serial appears here. The window-1 numbers above
are not altered by this addendum.

Workload caveat, as for window 1: this is also a busy multi-session window,
whereas the Wave F comparison point (swap delta 0.66 pages/s) was measured
under the Wave F sample conditions. The rates below are therefore not a
like-for-like trend from Wave F; they are a higher-load operating point
evaluated against the same fixed thresholds.

### Evidence

Sustained sampler (20 samples at 15 s intervals, 285 s span):

- `/proc/vmstat` `pswpin`+`pswpout` delta 13,367 pages = 46.90 pages/s
  average (window 1 earlier the same day: 59.21 pages/s; Wave F baseline:
  0.66 pages/s, under different conditions).
- `pgmajfault` delta average 34.77/s (window 1: 98.51/s).
- `MemAvailable` first 6.89 GiB, min 5.92 GiB, max 7.07 GiB, last 6.63 GiB;
  0/20 samples below 4 GiB, 20/20 samples below 8 GiB (window 1: first
  5.82 GiB declining to last 4.33 GiB, min 4.31 GiB).
- Memory PSI `some` avg300 range 0.00-0.02; memory PSI `full` avg300 range
  0.00-0.01; memory PSI `full` avg60 max 0.07 (window 1: `full` avg300
  0.03-0.07 in its 5-minute series, 0.10-0.16 in the 10-minute series).
- IO PSI `full` not rising in either window.

### Trigger re-evaluation

| # | Trigger (threshold from the table above) | Verdict | Measured value |
|---|---|---|---|
| T1 | Memory PSI `full` avg300 at or above 1% sustained for 10 min, in at least two distinct windows | NOT FIRED | Not fired in either distinct window: window-1 max 0.16, window-2 `full` avg300 range 0.00-0.01 (max overall 0.16). Two distinct windows now exist, but neither reached 1% |
| T2 | Swap rate (`pswpin`+`pswpout`) above 100 pages/s sustained over 5 min | NOT FIRED | Window 1: 59.21 pages/s; window 2: 46.90 pages/s. Both are elevated versus the Wave F baseline of 0.66 pages/s, but the workload caveat applies: both are busy multi-session windows |
| T3 | `pgmajfault` delta above 10/s sustained over 10 min with rising IO PSI `full` avg60 | NOT FIRED | Fault rates exceed 10/s in both windows (window 1: 98.51/s; window 2: 34.77/s), but IO PSI `full` avg60 was near zero in both windows and not rising. The conjunction fails |
| T4 | `MemAvailable` below 4 GiB for 5 min while memory PSI `full` avg300 is above 0 | NOT FIRED | Minimum across both windows 4.31 GiB (window 1); window-2 minimum 5.92 GiB. 0/40 samples below 4 GiB; all 40 samples below 8 GiB, recorded as a watch item |

### Conclusion

No trigger fired in either distinct busy window. The conclusion is unchanged:
the zswap candidate stays on paper, and the status-quo disk swap plus Wave E
right-sizing remains the recommendation. The remaining open item for #23 was
not measurement: it was the rollback path (bootloader persistence). That item
is resolved 2026-12-11 by read-only host probes and is recorded here:
bootloader persistence is VERIFIED as classic GRUB - `/boot/grub/grub.cfg`
exists, `/etc/default/grub` carries
`GRUB_CMDLINE_LINUX_DEFAULT="quiet amd_iommu=on iommu=pt"` and
`GRUB_CMDLINE_LINUX=""` with no `zswap.*` parameters today, the running cmdline
matches that default, and regeneration is `update-grub` into
`/boot/grub/grub.cfg`. `proxmox-boot-tool status` errors because
`/etc/kernel/proxmox-boot-uuids` does not exist, so the proxmox-boot-tool
ESP/UKI path is not in use on this host. Both enabling (add the `zswap.*`
parameters to `GRUB_CMDLINE_LINUX_DEFAULT`, `update-grub`, reboot window) and
rollback (remove the parameters, `update-grub`, reboot) therefore have an
exact, reboot-bound path. Runtime toggling via sysfs remains NOT VERIFIED on
the current kernel and is not relied on. No kernel parameter was changed by
this probe, and the trigger verdicts above are unchanged.
