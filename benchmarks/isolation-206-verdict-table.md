# #206 verdict reconciliation for #93 (STAB-06, 2026-12-12)

Reconciles #93 against PR #189 live evidence and the newer #205/#209
measurements. Per-test verdicts stay split generic vs institutional/
offline; `all_nine_refused=false` remains the honest aggregate.
Source of truth for tests 1-9: `benchmarks/isolation-live-evidence-93.md`
(nine-test table at its end) — this file only adds rows, never rewrites
those verdicts.

| # | Test | Generic/native | Offline/institutional | Basis (figure class) |
|---|---|---|---|---|
| 1 | Cross-boundary retrieval | PASS-refused | PASS-refused | inherited PR #127 |
| 2 | Unauthenticated / cross-deployment credentials | PASS-refused | PASS-refused | inherited PR #127 |
| 3 | Cache collision / dedup across boundary | PASS-refused | PASS-refused | inherited PR #127 |
| 4 | Queue/storage leakage | PASS-refused | PASS-refused | inherited PR #127 |
| 5 | Embedding retrieval cross-boundary | PASS-refused (native+connector; live embedder path measured in PR #189 addendum) | PASS-refused | measured PR #180/#189; neural quality NOT VERIFIED |
| 6 | Backup/restore into foreign deployment | FAIL-observed (native importer, inherited PR #127); PASS-refused on documented guard path | PASS-refused documented guard path | guard measured; importer inherited |
| 7 | Prompt/log leakage | PASS-refused | PASS-refused | inherited PR #127 |
| 8 | Unauthorised provider / egress | FAIL-observed (open by design) | PASS-refused on legacy offline (`internal: true`); usable-offline split profile: db/broker DNS_FAIL measured, webserver HTTPS 200 via frontend — FAIL-observed for the webserver process (PR #222, 2026-12-12) | measured PR #180/#189 + #205 run |
| 9 | (per #93 table) | per source table | per source table | inherited PR #127 |

New since PR #189 (this reconciliation):
- #209 vertical (PR #221/#5): live connector revoke/delete fencing on
  real PostgreSQL — retrieval empty after revoke, citation fenced,
  restart preserves fence. Supports test 1/5/8-adjacent claims only;
  it is not a nine-test rerun.
- #205 usable-offline (PR #222): test 8 gains a third row — the
  split-network profile protects db/broker but not the webserver/
  consumer process. Host firewall NOT RUN.

Independent security review: **NOT RUN**. This session's reviewer is
the same model that produced the evidence, so no independence claim
is made. #206 acceptance therefore stays unmet on that single item:
`all_nine_refused=true` must not be claimed until an independent
reviewer signs the table above and the test-8 webserver egress
residual is closed (host firewall authorized, or consumer split).

#93 stays OPEN. Nothing in this file upgrades an inherited verdict.
