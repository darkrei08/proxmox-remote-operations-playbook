# Document Intelligence V0 stabilization graph (map #63, Phase 9)

Status: **PLANNING + RELEASE GATES, no production claim**. Companion to
[capability-register.md](capability-register.md). Ticket closure is not
release acceptance; nothing here promotes to `main` or deploys.

## Dependency graph (P0 first)

```text
P0 publication/review (PRs #198/#199/#200/#207/#208 merged to dev)
  |
  +-- STAB-01 #201 ALLOWED_HOSTS regression          CLOSED (PR #207)
  +-- STAB-02 #202 multi-instance compose safety     CLOSED (PR #207)
  +-- STAB-03 #203 E2E smoke harness                 CLOSED (PR #208)
  +-- STAB-04 #204 guarded restore entry point       CLOSED (PR #208)
  +-- STAB-05 #205 usable offline profile            OPEN (design+disposable test; no live firewall)
  |     `-- STAB-06 #206 isolation frontier (#93)    OPEN (needs STAB-04+STAB-05 + independent security review)
  `-- Storage risk: #25 thin pool + #34 SATA         OPEN tracks (read-only; see final audit #36)

P1 (after P0):
  +-- STAB-07 #209 Second Brain vertical integration           CLOSED (PR #221)
  +-- STAB-08 #210 compatibility manifest + drift check (WF-15) CLOSED (PR #218)
  +-- STAB-09 #211 quiet-host benchmark runbook for #36         CLOSED (PR #217)
  +-- STAB-10 #212 APT workstation validation procedure         CLOSED (PR #219; execution separately authorized)
  +-- STAB-11 #213 APT downstream starter package               CLOSED (PR #220; synthetic only)
  +-- STAB-FU #233 consume isolation (per-deployment bind)     PASS disposable (this PR)
  `-- STAB-12 #214 Media ASR measured promotion gate            CLOSED (media-distillation-toolkit PR #14)

P2: optional OCR optimization, AI metadata engines, advanced local
inference — explicitly out of V0; no tickets created until P0/P1 evidence
justifies them.
```

Edges: STAB-06 depends on STAB-04 (restore safety, for #93 test6) and
STAB-05 (offline profile, for #93 test8). STAB-07 depends on the closed
#94 connector scope plus STAB-08 contracts for cross-repo claims.
STAB-11 depends on #101/#96-#100 prototypes only; it must not wait on
Media Distillation or personal RAG features.

## V0 release-candidate gates (all must be observed, none assumed)

| Gate | Evidence required | State today |
|---|---|---|
| Publication/review | PRs merged to `dev` with CI green; independent review recorded | PARTIAL: #198/#199/#200/#207/#208 merged; independent reviewer/GGA `NOT RUN` in this environment |
| Boot + ingestion regression | STAB-01 tests + STAB-03 E2E harness live PASS | PASS (local disposable, PR #207/#208) |
| Multi-instance safety | STAB-02 two-project proof | PASS (local disposable) |
| Restore safety | STAB-04 guarded entry + refusal tests; live round-trip (#92) | PASS on documented path; native importer residual recorded |
| Usable offline profile | STAB-05 disposable proof (local access + no processing egress) | **OPEN (#205)**: split-network profile merged (PR #216); db/broker egress refused live, webserver egress still observed (PR #222) — host firewall gate |
| Isolation #93 | STAB-06 per-test verdicts; `all_nine_refused=true` only if observed | **OPEN (#206/#93)**, currently `false` (verdict table PR #223); independent security review NOT RUN |
| Storage risk | #25/#34 read-only assessment current | OPEN tracks; thin VG free stuck at 8.00 GiB |
| Contract compatibility | STAB-08 manifest + drift check | PASS static (PR #218, #210 CLOSED); live drift re-check is per-release |
| Second Brain vertical | STAB-07 disposable E2E | PASS disposable (PR #221, #209 CLOSED) |
| Workstation/APT | STAB-10 procedure + separately authorized execution; STAB-11 starter | Procedure PASS (#212 CLOSED, PR #219); execution NOT RUN (separately authorized); starter PASS synthetic (#213 CLOSED, PR #220) |

A V0 release candidate may be **declared** only when every P0 gate row is
observed PASS or explicitly waived in writing by the operator. P1 rows
may remain open for a V0.1 candidate only if the waiver names them.

## Explicit non-goals / prohibitions carried forward

No promotion to `main`, no persistent production deployment, no live
firewall/storage changes, no guest shutdowns/reboots, no institutional
repository or data transfer, no cloud processing — none of these are
authorized by this graph. Quiet-host benchmarks and the APT workstation
run each need their own explicit window/authorization.

## Release acceptance commands (STAB-08, #210)

```bash
bash scripts/checks/check-compatibility-drift.sh   # WF-15 manifest vs compose pins
python3 -m unittest tests.paperless.test_allowed_hosts tests.paperless.test_guarded_restore tests.paperless.test_offline_usable
python3 benchmarks/e2e_smoke_check.py --dry-run   # full live E2E per #203 (disposable)
docker compose --env-file stacks/paperless/.env.example -f stacks/paperless/compose.yaml config -q
```

Manifest: [compatibility-manifest.json](compatibility-manifest.json).
Cross-repo revisions are recorded as observed `main` HEADs with dates;
anything not read is `NOT VERIFIED` in the manifest, never invented.

## Verification (this document)

- `gh issue view` #201-#214 states refreshed 2026-12-12: #201-#204 and
  #209-#214 CLOSED; #205/#206 OPEN. PR merges #207/#208/#216-#223 read
  back MERGED with CI `checks` SUCCESS.
- `NOT RUN`: independent security review (STAB-06), host firewall for
  STAB-05, APT workstation execution (STAB-10, separately authorized).
