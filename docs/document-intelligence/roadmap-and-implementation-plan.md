# Roadmap and implementation plan: smallest viable V0, then validated increments

**Status:** Decided (WF-16, issue #79, operator decision 2026-12-10). **Evidence:** this
roadmap consolidates WF-01 to WF-15 as recorded in this directory; it is a plan, not a
completion claim. **NOT RUN:** no benchmark has been executed and no stack has been booted.
Implementation tickets #87-#103 were created in GitHub on 2026-12-10 and are tracked on map
#63; the V0-1 scaffold code (`stacks/paperless/`) and the benchmark foundation
(`benchmarks/`) landed with them, unbooted and unmeasured.

Tracker refresh against `origin/dev` at `c340ef3` (map realignment, #63): #89, #92, #94,
#95 and #96-#103 are all **CLOSED** (verified via `gh`); #93 (V0-6 isolation) stays **OPEN**
with live embedder evidence on `dev` via PR #189 merge `1f21b6d`
(`benchmarks/isolation-live-evidence-93.md`: test5 PASS-refused live; test6 importer
FAIL-observed inherited from PR #127; test8 generic-profile FAIL-observed by design;
`all_nine_refused=false`). The map stays OPEN because #93 remains open for the operator-scoped
residuals. The historical sentences above stand as the creation record; the closed set is the
current frontier.

Tracker refresh against `origin/dev` at `afacbd1` (2026-12-12, #63): STAB-01 to
STAB-04 (#201-#204) CLOSED; STAB-07 to STAB-12 (#209-#214) CLOSED with disposable/
static evidence (PRs #217-#221 plus media-distillation-toolkit PR #14). STAB-05
(#205) and STAB-06 (#206/#93) stay OPEN on gated residuals only: host firewall for
webserver egress (PR #222 evidence) and independent security review (PR #223
verdict table, `all_nine_refused=false`). The map stays OPEN for those residuals.

## Principle

Build the smallest resumable, measurable Paperless reference stack first; validate each
extension against a gate before adopting it. Do not introduce a new service unless it solves
a demonstrated requirement. The 6 GB WSL2 allocation on Profile A is a constraint to verify
by measurement, **not** a guarantee that every V0 component fits simultaneously: if the
budget fails, reduce concurrency, process sequentially, or defer the heavier component -
never silently raise the hardware requirement.

## V0 - Document Intelligence Foundation (implement)

| # | Component | Specification it implements | Acceptance sketch |
|---|---|---|---|
| V0-1 | Version-pinned Paperless-ngx **v3.5.1** deployment (PostgreSQL + supported broker, Docker Compose scaffold, hardware-aware profiles) | WF-02 baseline (verified latest stable 2026-12-10); WF-12 profiles. Entry gate: the completed compatibility/security assessment for the pinned version the operator's WF-16 decision requires | Compose up offline; pinned digests; health checks pass |
| V0-2 | Native ingestion: consumption, email processing, workflows, metadata; original preservation; read-only source handling | WF-02 capability table | Synthetic documents consumed via directory, UI/API and mail rule; originals byte-identical after consumption |
| V0-3 | WF-04 manifests + WF-07 hashes/provenance/idempotency at ingest | Ingestion contract v1 + schema; provenance standard (NT-1, CJ-1, framing) | Duplicate ingest is a proven no-op; revision vs rescan lineage recorded; invalid manifests quarantine with reason codes |
| V0-4 | Native Tesseract/OCRmyPDF as the reproducible OCR baseline and fallback | WF-05 L1/L2 | Baseline corpus OCR'd; per-page char-yield and sample confidence recorded |
| V0-5 | Backup and restore verification (Paperless data + database); restricted-egress profile (WF-11 offline invariant) | WF-11, WF-13 | Restore into a clean deployment reproduces documents, hashes and manifests; full pipeline runs with egress disabled |
| V0-6 | Isolation per WF-13 generic shape: independent deployment, own DB/Redis/storage/cache namespace/secrets; negative tests with synthetic fixtures | Isolation architecture | Cross-boundary retrieval/cache/API tests fail closed |
| V0-7 | **Tier T Second Brain connector** (implementation in `pi-second-brain-backend`; deployment/architecture docs here) | WF-09: webhook hints + reconciliation, reuse of extracted text, stable ids + provenance, deletion propagation, permission-revocation and stale-citation fencing, retry/recovery, explicit collection authorisation | WF-09 section 6 test list passes, including restore and mass-loss guard |
| V0-8 | Benchmark harness: 240-document synthetic corpus (WF-06 design, stratified per section Benchmarks) with a smoke subset; Profile A whole-stack resource measurement | WF-06 eval design; WF-12 budgets | Full corpus runs; accuracy/RAM/CPU/throughput/latency/failure report published with figure classes |

Paperless remains the canonical document-management system; Second Brain remains the canonical
knowledge-retrieval platform. The connector must not duplicate the Second Brain backend, and
no application-level multi-tenancy is built (WF-13).

### OCR strategy in V0 (explicitly not pre-selected)

Native Tesseract/OCRmyPDF is the reproducible baseline and permanent fallback. flobernd/
paperless-paddleocr is the leading alternative **candidate**, gated on: verified compatibility
with pinned v3.5.1, Italian accuracy on the corpus, CPU-only execution, measured peak memory,
latency/throughput, original preservation, failure recovery, and licence/security review. No
engine is permanently selected before those results exist. RapidOCR, OpenVINO, Docling and
LiteParse are benchmarked only where the corpus shows a demonstrated limitation (WF-05
routes), never deployed simultaneously "just in case".

### AI metadata in V0 (evaluate, do not depend)

paperless-ai is **not** a mandatory V0 dependency (its upstream round-trip CI against latest
Paperless was red at audit time, WF-03). Evaluate it against native Paperless classification,
Paperless Local AI, local lightweight classifiers, small quantized Qwen models, and
GLiNER/LangExtract where appropriate (WF-06). Promote **one** authoritative metadata writer
only after compatibility, accuracy, security and resource tests pass; the WF-03 single-writer
table governs. No uncontrolled AI-generated administrative decisions: suggestions stay
suggestions until a human-verification rule says otherwise.

## Specify, benchmark or prototype - without production adoption in V0

- PaddleOCR (flobernd classic recipes), RapidOCR, OpenVINO (Profile C Intel path only, WF-06
  verdict), Docling, LiteParse: WF-05 routes, benchmark-gated per document class.
- llama.cpp/Ollama serving shape, small quantized Qwen pins, GLiNER, LangExtract-style grounded
  extraction: WF-06 pins and gate. Unsloth fine-tuning only on demonstrated, systematic failure
  (WF-06); Strata excluded (desktop app).
- Google OCR provider interfaces: WF-11 keeps interfaces stable and adapters unimplemented.
- Electronic-signature **extension points** are documented in V0 (verdict custom field,
  quarantine states, WF-08 verdict model) even though the validators are P1 below.

## Contracts only in V0 (defined, not built)

Second Brain Tier P (layout re-parse classes beyond Tier T), the Media Distillation
publication contract's implementation (WF-10: transcript ingestion, timestamp citations,
frames/slide OCR, hashes/checkpoints - and the shared-local-inference arrangement inside the
personal boundary), the canonical content/provenance schema beyond V0-3's ingest slice,
optional cloud providers (WF-11), and downstream APT requirements (WF-01 split; APT work
starts from synthetic fixtures once contracts are stable and does not wait for personal
features).

## Deferred beyond V0

Full RAG implementation beyond the existing backend's retrieval, knowledge-graph
infrastructure, GPU orchestration, model fine-tuning, advanced multi-tenancy (rejected for
V0 by WF-13), custom frontend, Kubernetes, additional shared-core repositories (WF-01's
two-integration rule still applies), and any APT-specific administrative implementation
inside this repository.

## Benchmarks and evaluation gates

The 240-document synthetic corpus (WF-06: 8 types x 30, Italian/English, 180 dev + 60
held-out, SHA-256-frozen manifest) must additionally stratify: native digital PDFs, scanned
PDFs, multilingual documents (Italian first), structured forms, tables and complex layouts,
EML with nested attachments, XML documents, rotated and low-quality scans, duplicates,
updated and deleted documents, and adversarial/malformed inputs. A smaller smoke subset gates
development iterations; the full corpus gates releases. Measured and reported per run:
accuracy, field-extraction quality, peak RAM (whole stack, not per worker), CPU utilisation,
throughput, latency, failures and recovery behaviour - every figure labelled measured,
published or estimate. Profile A must stay operational inside its current 6 GB WSL2
allocation; the OCR worker's peak (unbudgeted in WF-06) is a V0-8 measurement, and exceeding
the envelope triggers concurrency reduction, sequential processing, or deferral - in that
order - not a hardware upgrade by default.

## Roadmap phases

| Phase | Content | Entry gate |
|---|---|---|
| **V0 - Foundation** | Working pinned Paperless, OCR baseline, manifests/provenance/idempotency, backup/restore verification, WF-11/WF-13 enforcement, Tier T connector, benchmark harness | This decision; V0-1..V0-8 acceptance above |
| **V0.1 - Optimisation** | Validated OCR alternative adopted per WF-05 class routing; lightweight AI metadata (one writer, gated); electronic-signature integration (P1 tickets below); improved extraction where the corpus proves a limit | V0 benchmark report; per-component gates in WF-03/WF-06 |
| **V0.2 - Personal ecosystem interoperability** | Media Distillation integration on the WF-10 contract (provisional whisper.cpp default behind its gate), shared local inference services inside the personal boundary (WF-13), extended Second Brain capabilities | V0.1 gates; WF-10 adoption gate |
| **APT downstream release** (independent) | `apt-paperless-ngx` consumes validated, versioned capabilities; implements PEC (recursive MIME, `daticert.xml`, receipt correlation), SUAP/MDA XML, SCIA classification, SIST/CIN/CIR matching, administrative dossier reconstruction - in its own repository, on authorised institutional infrastructure (WF-01/WF-13) | Institutional ownership/authorisation (separate decision, WF-01); stable contracts. May start on synthetic fixtures in parallel with V0.1/V0.2 |

## P1 follow-up tickets (created by the implementation step, listed here so they cannot vanish)

| ID | Scope | Depends on |
|---|---|---|
| P1-SIG-01 | Validate `paperless-esig` compatibility **without adopting unlicensed code**: clean-room verdict adapter over pyHanko (MIT) / DSS (LGPL) per WF-14 stance (c) and WF-08's verdict model | V0-3, V0-4 |
| P1-SIG-02 | European Commission DSS integration as a separate JVM service: CAdES/PAdES validation, trust-anchor pinning | P1-SIG-01 |
| P1-SIG-03 | P7M/CAdES preservation: detached/enveloped handling, digest verification, signed-document provenance (WF-07 transforms) | V0-3 |
| P1-PEC-01 | Recursive MIME processing beyond Paperless native (nested `message/rfc822` as linked sources, WF-08 pipeline) | V0-2 |
| P1-PEC-02 | `daticert.xml` extraction **in the downstream APT project** (WF-08 split: the generic stack transports it opaquely; field semantics and receipt correlation are APT's) | V0-3, APT authorisation |
| P1-PEC-03 | Signed-document provenance end to end: verdict (seven-outcome model) -> quarantine mapping -> citation | P1-SIG-01..03 |

## Dependency map (decision phase, for the record)

WF-01 -> WF-09, WF-10, WF-15. WF-02 -> WF-03, WF-04. WF-04 -> WF-05, WF-07, WF-08, WF-09.
WF-12 -> WF-06. WF-07 -> WF-10. WF-03 -> WF-15. WF-14 -> WF-11, WF-13. WF-01/WF-02/WF-04/
WF-05/WF-06/WF-12/WF-15 -> WF-16 (this document). All sixteen decision tickets are resolved
and closed by the decisions recorded in this directory; what remains is implementation,
tracked by the V0/P1 items above - not by reopening architecture questions.

## Component compatibility summary (detail lives in the linked documents)

| Component | V0 status | Source |
|---|---|---|
| Paperless-ngx v3.5.1 | Implement, pinned | WF-02 baseline |
| Tesseract / OCRmyPDF | Baseline + fallback | WF-05 |
| flobernd PaddleOCR | Benchmark-gated candidate (supersedes WF-03's parser-scoped ADOPT as *permanent* selection; the adoption mechanics and single-writer rules stand) | WF-03, WF-05, gated here |
| RapidOCR / OpenVINO / Docling / LiteParse | Targeted benchmarks only | WF-05, WF-06 |
| paperless-ai / paperless-gpt / lucaperl / mail-parser | Benchmark / DocumentLink-only / defer / benchmark - none mandatory | WF-03 |
| llama.cpp, Qwen pins, GLiNER, LangExtract-pattern | Local inference candidates behind the WF-06 gate | WF-06 |
| paperless-esig / DSS / pyHanko | Specify extension points in V0; P1 tickets above | WF-08, WF-14 register |
| Second Brain connector (Tier T) | Implement in V0 (backend repo) | WF-09 |
| Media Distillation | Contracts in V0; implementation V0.2 | WF-10 |
| Google / Azure cloud OCR | Interfaces only, disabled; institutional denial | WF-11; entitlement evaluation deferred, non-assumption retained: [workspace-entitlement-evaluation.md](workspace-entitlement-evaluation.md) (#103) |

## Hardware budgets (detail in hardware profiles)

Profile A (APT workstation, 6 GB WSL2 cap): the binding constraint. V0-8 must publish the
whole-stack peak-RSS measurement; WF-06's one-heavy-worker schedule is the operating rule
until measurements replace it. Profile B (homelab host): batch/overflow only, no guest GPU,
configured RAM already overcommitted (WF-12) - V0 benchmarks may run there, production
promises may not. Profile C entries remain targets: nothing in V0 assumes a GPU, and vLLM
stays unavailable on A/B (WF-06).

## Cross-repository ownership (detail in WF-01)

This repository owns the generic stack, contracts, scaffold, benchmarks and these decisions.
`pi-second-brain-backend` owns the connector implementation; `media-distillation-toolkit`
owns media processing; `apt-paperless-ngx` (when authorised) owns every institutional rule.
No new shared-core repository until two concrete integrations justify extraction (WF-01).

## Execution rules for the implementation phase

- Work on `dev`-based branches/worktrees per this repository's branch model; never push to
  `main` directly, never deploy to production or modify live Proxmox infrastructure, never
  transfer institutional data, and never purchase resources without explicit authorisation.
- Each implementation ticket is executed through a delegated Pi workflow with a `pi-ext-roles`
  role, followed by independent review; the master coordinates and integrates, it does not
  silently implement everything itself.
- Proceed autonomously through unblocked, ordinary tickets. Escalate only material
  architectural, security, financial or deployment decisions - the class of WF-11/WF-13/WF-16.
- Creating the V0/P1 tickets above as GitHub issues with scope, dependencies and acceptance
  commands, then V0-1, was the first implementation step: done 2026-12-10 as issues #87-#103
  (see the backlog comment on map #63).
