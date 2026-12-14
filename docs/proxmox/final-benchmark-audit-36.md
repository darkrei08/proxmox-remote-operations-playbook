# #36 Final benchmark and unresolved-findings audit (H16)

Status: **READ-ONLY SYNTHESIS, #36 still OPEN**. This report compares
existing dated evidence only. No new benchmark was run under agent load
and no quiet-host run was simulated: the quiet-host P0, profiles P1-P4,
every B arm, boot-time timing, and a fresh same-window before/after
re-run stay `NOT RUN` until the operator provides a quiet window
(operator gate). No host or guest was mutated to produce this file.

Sources: [optimization-benchmark.md](optimization-benchmark.md) (Ticket L
design + P0 busy-window 2026-12-11),
[optimization-reconciliation.md](optimization-reconciliation.md),
[host-optimization-audit.md](host-optimization-audit.md),
[thin-pool-reconciliation.md](thin-pool-reconciliation.md) (sample point 5,
2026-12-11 17:21 CET), [ssh-network-assessment.md](ssh-network-assessment.md)
(#34 live diagnostics), [ansible-automation.md](ansible-automation.md)
(#35 Ticket K re-verified section), [pbs-restore-drill.md](pbs-restore-drill.md),
[../../benchmarks/full-benchmark-evidence.md](../../benchmarks/full-benchmark-evidence.md)
(#95, 240-doc corpus), [../../benchmarks/isolation-live-evidence-93.md](../../benchmarks/isolation-live-evidence-93.md)
(#93), and live `gh issue view` reads on 2026-12-11.

## Before/after table (dated evidence, like-for-like only)

| Signal | Before | After / latest | Verdict |
|---|---|---|---|
| Disk-health collector | Not deployed (design) | Deployed + verified at runtime: checksum-verified install, daily 06:17 cron, manual cycle exit 1 on real CRC growth (+85), re-run exit 0 (+0), 4 disks, no `UNKNOWN` | **PASS-improved** (Waves A/B) |
| PBS verify job | Not configured | Exactly one `weekly-verify` (Sun 05:00, outdated-after 30, read 1 / verify 4); 0 snapshots verified by that job; first scheduled run 2026-12-13 05:00 | `CONFIGURED, NOT RUN` |
| Isolated restore drill | Not executed | Gate 2B PASS once: 13.71 s timed restore, disconnected boot, sentinel MATCH, cleanup verified (one-time approval, does not carry over) | **PASS (once)** |
| Thin pool (`data`) | 75.06% data, 2.66% metadata, VG free 8.00 GiB (2026-12-10 17:01 CET) | 75.91% data, 2.69% metadata, VG free 8.00 GiB unchanged (2026-12-11 17:21 CET, sample point 5); +0.85 pt over ~1 day is arithmetic, **NOT a projection** | **REGRESSED / unresolved**: VG free still 8.00 GiB, below the 24 GiB floor / 48 GiB target recorded in #25; days-to-full `NOT ESTIMABLE` |
| NFS / SATA transport (#34) | NFS options and SATA link `NOT VERIFIED` from offline docs | Live read-only: NFS vers=4.2 proto=tcp hard timeo=600 retrans=2 rsize=wsize=1048576 local_lock=none; SATA ata3 link 1.5 Gbps (boot 6.0 -> 3.0 -> 1.5), UDMA_CRC attr199 = 7570 on ata3 vs 0 peers, SMART overall PASSED all disks | **Measured, cause NOT VERIFIED** (cable vs backplane vs disk needs the gated physical bay-swap unit) |
| Ansible `pve-host-baseline` (#35) | Offline authoring only; real-host run `NOT RUN` (Ticket K) | First real-host `--check --diff` PASS: exit 0, recap ok=7 changed=1 failed=0; sole diff = cron `#Ansible: disk-health collector` header; host unchanged post-run (SHA read-back) | **PASS check-mode**; apply + idempotency `NOT VERIFIED` |
| Agent admission (Wave C) | Spec only | Implemented off-by-default in its owning repo; **not activated on this host**; decisions `NOT APPLICABLE` in every profile until a separate activation gate | `NOT ACTIVATED` |
| Paperless full corpus (#95) | 8-fixture baseline (#91) | 240-doc corpus, 8 classes x 30, manifest SHA-256 `9a2fd9ad...`, 456,241 fixture bytes, `--check` 0 mismatches; host class NOT Profile A (37 GiB herdr guest, not the 6 GB WSL2 cap) | Measured; Profile-A numbers `NOT RUN` (no 6 GB WSL2 env) |
| Paperless boot smoke (this session) | Config render only; stack never booted in this ruleset | `docker compose up -d` rc=0, db/broker healthy, login page HTTP 200 on loopback after forwarding `PAPERLESS_ALLOWED_HOSTS` (before the fix: HTTP 400 `DisallowedHost` on `127.0.0.1`); stack then stopped, volumes kept | **PASS with fix** (`fix/paperless-allowed-hosts` f8a50ba, 2 files +6, not yet pushed) |
| Paperless isolation (#93) | `all_nine_refused=false` expected unverified | test5 PASS-refused live; test6 importer FAIL-observed (inherited); test8 generic-profile FAIL-observed by design | **OPEN residual** |
| Quiet-host benchmark P0 / P1-P4 / B arms | Design only (Ticket L) | P0 **busy-window** executed 2026-12-11 10:00 CET (load 23.60/18.84/19.67, cpu idle 0-2%) — explicitly NOT a quiet-host baseline | Quiet-host P0, P1-P4, all B arms, boot time: **`NOT RUN`** |

## Unresolved findings (fog)

1. **#25 H05 thin/NVMe**: VG free stuck at 8.00 GiB; TRIM/right-sizing
   tranche not applied; days-to-full `NOT ESTIMABLE` from sub-day noise.
2. **#34 H14 SATA/NFS**: ata3 at 1.5 Gbps with CRC 7570; cause (cable /
   backplane / disk) `NOT VERIFIED`; needs physical bay-swap (~30-60 min).
3. **#93 V0-6 isolation**: test6 importer and test8 generic-profile stay
   FAIL-observed; `all_nine_refused=false`; map #63 stays open for it.
4. **#35 apply**: cron-header diff is expected first-apply drift; a real
   apply + second check-mode (`changed=0`) is still `NOT VERIFIED`.
5. **PBS read-back**: no `[pbs]` host in the operator inventory; play
   skipped in the #35 run; Gate 2A read-back against real PBS `NOT RUN`.
6. **APT downstream**: `darkrei08/apt-paperless-ngx` does not exist yet
   (by design, WF-01 separate repo, offline profile mandatory). No
   institutional deployment exists to benchmark.
7. **Wave D/E/F proposals**: ARC trial, rightsizing sets, bounded zswap
   all `WAITING APPROVAL` text-only; none measured after.

## Acceptance criteria (#36)

- [ ] Same commands, same conditions, before/after table — **partial**:
  table above is same-signal dated evidence; same-condition quiet-host
  re-run is still `NOT RUN` (operator gate).
- [x] Every claimed improvement has a measurement; every
  non-improvement is stated — collector, restore drill, #35 check-mode,
  #95 corpus, boot smoke are measured; thin regression, #34 cause, #93
  residuals, and PBS read-back are stated as non-improvements above.
- [x] Remaining fog items listed — section above.

## Recommendation

Keep #36 OPEN. Next step is not more agent-load sampling: it is one
operator quiet window for P0 (same commands as Ticket L section 5),
then the B arms one at a time. #25 and #34 must close (or be explicitly
waived by the operator) before #36 can close; #93 residuals belong to
the #63 lane and do not block the host-benchmark verdict, but they do
block any "Paperless productive for APT" claim.

## Verification (this document)

- `gh issue view` for #2-#8, #13-#15, #35, #36, #25, #34, #93: exit 0.
- Paperless smoke (this session, local Docker): `compose up -d` exit 0,
  health healthy, `GET /accounts/login/` HTTP 200 on `127.0.0.1:18000`
  after the `PAPERLESS_ALLOWED_HOSTS` fix; `compose down` exit 0,
  volumes `paperless_data/db-data/export/media` kept.
- `NOT RUN`: quiet-host P0, P1-P4, B arms, boot timing, Ansible apply,
  PBS read-back, container boot on the Proxmox host (smoke was local).
