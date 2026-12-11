# Document Intelligence capability register (V0 stabilization, Phase 1)

Status: **EVIDENCE REGISTER, not a release claim**. Each row states the
strongest evidence class actually observed on 2026-12-11 via `gh` reads
and in-tree files. `CLOSED` tickets are not production-ready by
definition; residuals become follow-up tickets (Phase 9), never silently
upgraded. Map: #63. Sources per row are the closing comment / merged PR
named in the row.

Classes: `Implemented` (code merged) · `Unit-tested` · `Integration-tested`
(disposable real services) · `Runtime verified` (live stack exercised) ·
`Production verified` (none today — no persistent deployment exists) ·
`Prototype only` · `Residual risk` · `NOT RUN` · `NOT VERIFIED` ·
`BLOCKED`.

## Register

| Area | Ticket | State | Strongest evidence | Residual / NOT RUN |
|---|---|---|---|---|
| Backup/restore + guarded restore (#92) | #92 CLOSED | Implemented, Unit-tested, Integration-tested | A->B and B-set->C 3/3 checksum MATCH; manifest re-export 226/226 content-equal; restore guard on dev via PR #165, exits 5/6 unit-proven, 60/60 unittest | volume-tar/pg_dump restore `NOT RUN`; guard is documented-path-only (shell bypass possible by operator decision); #93 test6 native-importer mutation is the STAB-04 residual |
| Restricted-egress offline profile (#92 AC2) | #92 CLOSED | Runtime verified (disposable) | Offline `internal: true`, egress curl exit 6; browser UI via headless Chromium (PR #177): /dashboard loaded, 28 requests, zero external in 15 s settle | Published host port does not materialise on Compose 2.26 with `internal: true` (access via `docker exec`); dedicated usable-offline design/test = STAB-05 |
| Isolation negative tests (#93) | #93 **OPEN** | Integration-tested (disposable two-deployment) | PR #189 (merge `1f21b6d`): test5 PASS-refused live (cross-key 401, cross-owner 0 rows); test6 guard-path PASS-refused; test8 offline PASS-refused; 7 unit + 12/12 live + 7/7 residual + 89 discover PASS at merge time | test6 native importer FAIL-observed (inherited); test8 generic-profile FAIL-observed **by design** (egress 200); `all_nine_refused=false`; live embedder is hashing (non-neural, quality `NOT VERIFIED`). STAB-04/STAB-05/STAB-06 |
| Tier T Second Brain connector (#94) | #94 CLOSED | Implemented, Unit-tested, Integration-tested | Backend PR #1/#3/#4 MERGED: Tier T sync per WF-09, reconcile scheduler lifecycle, opt-in Postgres connector store (9/9 unit + 1/1 disposable PG16 integration; default Map unchanged); live `archive_checksum` DB=file=connector tuple on disposable Paperless v3.5.1 | API v10 does not expose `archive_checksum` (tuple stays null via API); PG store needs caller `flush()` before shutdown; no disposable Paperless->SecondBrain vertical E2E (Phase 3) |
| Mail actions + IMAP rule (#89) | #89 CLOSED (on dev) | Integration-tested (disposable GreenMail) | 30/30 synthetic `.eml` consumed, originals byte-identical; mail-rule mark-read only, server retained same UID byte-identical, no duplicate on re-trigger (`benchmarks/mail-rule-imap-evidence.md`) | Real `.eml` variety, live providers, destructive actions `NOT RUN` |
| Full 240-doc benchmark (#95) | #95 CLOSED (amended AC) | Runtime measured (16-core/37 GiB host under Compose limits) | 240/240 docs, manifest SHA-256 `9a2fd9ad...`, 0 mismatches, peak sampled 1.39 GiB; operator decision (b) accepts this as amended Profile A criterion | Physical 6 GB WSL2/ThinkCentre measurement `NOT RUN`; whole-stack confidence via sidecar `NOT RUN` (API does not expose it); WF-06 literal F1/NER strata remain smoke-corpus-only (48 docs) |
| Paperless boot smoke (this stabilization) | PR #198 | Runtime verified (local disposable, then stopped) | `compose up -d` rc=0; login HTTP 200 on loopback after forwarding `PAPERLESS_ALLOWED_HOSTS` (before: HTTP 400 `DisallowedHost` on `127.0.0.1`); `compose down` rc=0, volumes kept | No superuser/token/ingestion E2E = STAB-03; hardcoded `container_name` blocks multi-instance = STAB-02; no Host-header regression test = STAB-01 |
| paperless-esig assessment (#96) | #96 CLOSED | Prototype only, Unit-tested | PR #146: verdict adapter 20/20 tests on synthetic fixtures, 7 WF-08 outcomes; security review APPROVE (advisory-only) | B1 signingTime backdating limit carried to #97/#98; no production enforcement |
| EU DSS service (#97) | #97 CLOSED | Prototype only (service definition), Unit-tested | PR #147: separate optional DSS service, config-pinned anchors retired; synthetic invalid/expired/check-unavailable/unsigned measured | Demonstrated valid+revoked fixtures, egress block, timeouts, digest-pinned bases `NOT DONE` before production wiring |
| P7M/CAdES preservation (#98) | #98 CLOSED | Prototype only (beside-Paperless), Unit-tested | PR #148: originals byte-preserved (hash+mtime), 34 tests green | Paperless ingest-path wiring `NOT RUN`; WF-07 adapted fields declared; multi-signer/PAdES `NOT RUN` |
| Recursive MIME (#99) | #99 CLOSED | Prototype only (generic layer), Unit-tested | PR #149: depth/size/part limits, reviewer-found bypass fixed, 12 tests OK | Whole-input RAM bounds disk/record not memory (documented); Paperless wiring `NOT RUN` |
| daticert downstream parser (#100) | #100 CLOSED | Prototype only (downstream), Unit-tested | PR #151: synthetic receipts, Message-ID correlation, XXE-hardened incl UTF-16/32, 18 tests green | Real gestore variants/XSD `NOT VERIFIED`; S/MIME receipt signature `NOT RUN`; production home = future apt repo |
| APT specification (#101) | #101 CLOSED | Specification + synthetic fixtures | PR #150: spec + 6-fixture corpus, manifest verified, 5 tests | No institutional repo/data until ownership authorised — `BLOCKED` by design (WF-01) |
| Media Distillation WF-10 (#102) | #102 CLOSED | Implemented (toolkit), Unit-tested (50 tests) | Toolkit PR #13 MERGED (`f542378`): WF-04 manifest, fail-closed rights gate, CJ-1 timed transcripts/citations, crash-safe checkpoints, frame-OCR provenance; playbook PR #157 merged | ASR promotion `NOT RUN` (needs RSS/WER measurement, Phase 5); citations proven on synthetic fixtures only |
| Workspace entitlement (#103) | #103 CLOSED | Decision recorded | PR #156: Workspace Gemini != Google Cloud entitlement; Document AI needs separate Cloud billing | Operator's actual edition/entitlements `NOT VERIFIED` |
| Second Brain stack/shell | repos exist | Implemented (per their own main) | Backend PRs #1-#4 MERGED; stack PRs #28-#34 CLOSED (not merged state read as production); shell: no PRs listed | Vertical Paperless->retrieval->citation E2E `NOT RUN` (Phase 3); production verification: none |
| Infrastructure (#25/#34/#36) | #25/#34/#36 **OPEN** | Measured, unresolved | Thin 75.06%->75.91%, VG free stuck 8.00 GiB; SATA ata3 1.5 Gbps CRC 7570 cause `NOT VERIFIED`; quiet-host P0 `NOT RUN` | See `docs/proxmox/final-benchmark-audit-36.md` (PR #199); no storage/network mutation proposed here |

Production verified: **nothing**. No persistent Paperless, OCR, embedder
or ASR service is deployed on the Proxmox host or anywhere else; every
runtime row above is a disposable/local run that was torn down.

## Cross-repository frontier (2026-12-11, `gh` reads)

| Repository | Default branch | Last push | Note |
|---|---|---|---|
| darkrei08/proxmox-remote-operations-playbook | dev (integration) | 2026-12-11 | This repo; PR #198/#199 merged to dev |
| darkrei08/pi-second-brain-backend | main | 2026-12-11 | Connector PRs #1-#4 merged |
| darkrei08/pi-second-brain-stack | main | 2026-12-10 | PRs #28-#34 closed via gateway/storage work |
| darkrei08/pi-second-brain-shell | main | 2026-12-11 | No PRs listed; UI layer only |
| darkrei08/media-distillation-toolkit | main | 2026-12-11 | PR #13 merged (WF-10 contract) |
| darkrei08/pi-model-fit | main | 2026-12-11 | Model/alias inventory tooling |
| darkrei08/pi-data-search | main | 2026-12-11 | Research stack (disposable containers running locally) |
| darkrei08/github-starred-portfolio | main | 2026-12-11 | Starred inventory source of truth for reuse |

Contract drift across these repos is **NOT VERIFIED** as a system: no
compatibility manifest exists yet (WF-15 application = Phase 4).

## Verification (this document)

- `gh issue view` #63, #92-#103: states above, exit 0.
- `gh pr list` per repo above: exit 0.
- `NOT RUN`: any re-execution of the disposable stacks cited; this
  register reuses merged evidence and says so per row.
