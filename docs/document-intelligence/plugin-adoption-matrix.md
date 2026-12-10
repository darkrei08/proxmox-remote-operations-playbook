# Paperless plugin adoption matrix

**Status:** Researched (WF-03, issue #66). **Evidence:** `PASS` = static upstream
documentation, source or CI read at the pinned tag on 2026-12-10. **NOT RUN:** nothing was
installed, containerised or exercised against a Paperless server, so every verdict below is
evidence about the upstream artifact, not about behaviour here. Memory figures are
project-published, never measured. Baseline: Paperless-ngx **v3.5.1** (see the
[capability baseline](paperless-capability-baseline.md)); licences per the
[licence register](licence-register.md).

## Supersession note (WF-16, 2026-12-10)

The **ADOPT (parser-scoped)** verdict for flobernd below is superseded as a *permanent selection* by WF-16 (`roadmap-and-implementation-plan.md`): native Tesseract/OCRmyPDF is the V0 reproducible baseline and fallback, and flobernd becomes the primary alternative candidate gated on pinned-v3.5.1 compatibility, Italian accuracy, CPU-only execution, measured peak memory, latency/throughput, original preservation, failure recovery, and licence/security review. The adoption mechanics - parser entry point, score partition, single-writer table - stand unchanged; what changed is that no engine is permanently selected before the benchmark compares actual results. The same supersession applies to WF-05's "default engine" wording and to the WF-09/WF-10 pointers that name flobernd as the incumbent OCR writer: read "the Paperless-side OCR writer selected under the WF-16 gates (Tesseract baseline until then)".

## Matrix

| Candidate (latest release; open issues incl. PRs; contributors) | Mutates in Paperless | Integration point | Fully offline? | Runtime / documented memory | v3.5.1 compatibility evidence | Verdict |
|---|---|---|---|---|---|---|
| `clusterzx/paperless-ai` v4.9.3 (2026-12-06); 7 open; 24 contributors, 1 dominant (613 commits) | Title, tags, correspondent, type, date, custom fields; creates tags/correspondents/types by default (`SHARE_CREATED_OBJECTS`); optionally document **content** (`OCR_WRITE_BACK`, on by default) and a searchable-PDF **new version** (`OCR_SEARCHABLE_PDF`, off by default) | External service calling the REST API with a dedicated API-token user; triggered by a Document Added workflow webhook or by polling | Yes, if and only if a local Ollama/OpenAI-compatible endpoint plus local PaddleOCR are configured; cloud providers are optional | Node/Docker service plus an LLM provider; optional local embedding model `Xenova/multilingual-e5-small` (about 120 MB download, about 0.5 GB RAM while loaded, project-documented) | README claims support for Paperless-ngx "2.x and 3.x"; the release postdates v3.5.1. **Negative:** its nightly round-trip CI against `paperless-ngx:latest` failed 2026-12-05 to 2026-12-09 at the `document_importer` step (run 48336103152) | **BENCHMARK** - the primary metadata candidate, but upstream round-trip CI is red against latest. It must pass a local v3.5.1 round-trip before any adoption |
| `icereed/paperless-gpt` v0.31.0 (2026-10-14); 226 open; 50 contributors, effectively 1-2 humans plus Renovate | Title, tags, correspondent, type, created date, **custom fields including DocumentLink** (Append/Update/Replace modes); OCR text layer; searchable PDF uploaded as a new document or, on Paperless >= 3.0, as a **new version** (`PDF_UPLOAD_MODE=version`) | External service polling by `AUTO_TAG`/AI-workflow trigger tags; REST API | Yes if and only if Ollama plus a self-hosted Docling/LLM; the OpenAI/Azure/Google options break offline | Docker service plus an LLM/vision provider; project E2E notes put each stack at about 4 GB RAM (PUBLISHED) | Prerequisites still say "tested against the 2.20.x release series and the 3.0.0 beta"; the release predates v3.5.1 and no 3.5.x statement was found. Stable-API-only behaviour on 3.5.1 is NOT VERIFIED | **BENCHMARK** - benchmark only its DocumentLink step (see the ownership model below), with every other write step off until v3.5.1 is proven |
| `lucaperl/paperless-local-ai` v0.5.2 (2026-10-06); 12 open; 2 contributors, 1 human | Title (replaced), type, date, correspondent (**existing values only, never creates**), tags; OCR recognition text for the pages Paperless selects; no custom-field writes documented | External core service queued by a Document Added workflow; OCR through an **OCRmyPDF plugin** (`PAPERLESS_OCR_USER_ARGS` with `"plugins": ["/opt/paperless-local-ai/ocrmypdf_plai.py"]`); optional Django UI app via `PAPERLESS_APPS` | Yes by design (local Ollama plus PaddleOCR) | Rust core plus an OCR service (pinned `paddleocr==3.7.0`); Ollama; SQLite RAG cache. Project-PUBLISHED on an i3-8100 with 16 GB: OCR peak about 4.3 GiB/page, metadata about 4.2 GiB, cold idle core+OCR about 18.6 MiB | Explicitly **"Supports Paperless-ngx 3.1.0-3.3.0"** (`README.md@v0.5.2`); the declared range excludes 3.5.1 | **DEFER** - the best CPU discipline of the set, but declared support ends at 3.3.0. Revisit only when a 3.5.x range is declared |
| `flobernd/paperless-paddleocr` 0.2.0 (2026-11-12); 3 open; 1 contributor | Extracted text (`content`) and **archive PDF/A** only, via OCRmyPDF; honours all `PAPERLESS_OCR_*` settings | **Parser entry point** `paperless_ngx.parsers` (`pyproject.toml@0.2.0`), a subclass of the rasterised parser, score **15**, overriding built-ins | Yes for the `classic-cpu`/`classic-gpu` recipes (local paddlepaddle); `vl-remote` only with a local PaddleOCR-VL sidecar | Custom Paperless image; PaddlePaddle/PaddleOCR in a **Python 3.13 worker venv**, because Paperless >= 3.1 images run Python 3.14; `ocrmypdf>=17.4`; recipes x86_64-tested. No RAM figure documented | Stated "Tested with paperless-ngx 3.0 to 3.4". Indirect PASS: weekly smoke matrix `["3.0", "latest"]` succeeded 2026-12-07, when `latest` was v3.5.1 (no newer tag exists) | **ADOPT (parser-scoped)** - the cleanest OCR seam; the same-process plugin risk is accepted and reversible by removing the image layer. Note: its `vl-remote` mode needs a vLLM sidecar, which the hardware profiles show is unavailable on Profiles A and B, so only the classic recipes are usable there |
| `toweosp/paperlessngx-mail-parser` v3.5.0 (2026-11-27); 0 open; 1 contributor, 23 commits | Mail documents only: extracted text and archive rendition - header page, text-or-HTML body, attachments embedded where convertible, **signature attachments (`application/x-pkcs7-signature`) excluded**; PDF/A via Ghostscript | **Parser entry point** `paperless_ngx.parsers`, a subclass of Paperless' native mail parser, score **30** (a stronger disjointness claim than flobernd's 15) | Yes (local Ghostscript) | Piped into the Paperless environment (`pip install paperlessngx-mail-parser`, custom-init script); Python >= 3.12; `gs` on PATH. No RAM figure documented | Prerequisite stated only generically as "Paperless-ngx version 3"; versioned four days after upstream v3.5.0 and nine after v3.5.1. **No CI workflows in the repository** | **BENCHMARK** - downgraded from adopt on the evidence: no CI and no 3.5.x statement is a weaker base than lucaperl's declared range, which was DEFERred for the same reason. It is an **in-process GPL-3.0 plugin inside GPL Paperless**, not an independently deployed service, so distributing a Paperless image containing it carries the corresponding source obligation for the combined image |
| `Exerra/paperless-esig` (no release, no tags) | Would parse and verify signatures (repository description only) | Unreleased parser | n/a | n/a | `license: null`; licence endpoint 404 (WF-14) | **REJECT** - no licence means all rights reserved; write clean in-repo instead (licence register, stance c) |
| `L3tum/doc-worker` (tags 0.6.x, no GitHub release) | Function NOT VERIFIED beyond the repository description (none) | n/a | n/a | n/a | `license: null`; no release object | **REJECT** - no licence, no release; nothing may be copied |
| `mwckr/paperless-ai-classifier` (no release) | Would write tags/type/correspondent (repository description) | External FastAPI service (claimed) | Claimed local | n/a | `license: null`; licence endpoint 404 | **REJECT** - no licence; the function is covered by the benchmarked adoptable classifiers above |

## Ownership model (single writer per field)

Adoption is per-field, not per-product. The model chosen here, and the one the table below
encodes, is **co-running with a partitioned second engine**: `paperless-ai` is the single
metadata engine for title, tags, correspondent and type, and `paperless-gpt` runs only as a
DocumentLink writer with every other write step disabled. The alternative (running either
engine alone) was rejected because paperless-gpt's conservative exact-reference linking is the
only candidate capability for cross-document correlation, and excluding it would lose that
entirely; running both as full metadata engines is a collision and is forbidden.

| Paperless field | One writer | Must be read-only / disabled | Collision if ignored |
|---|---|---|---|
| Title | `paperless-ai` (if its benchmark passes; otherwise no title writer at all) | paperless-gpt's title step OFF; Paperless "Apply AI Suggestions" and assignment workflows must not set title; lucaperl not installed | Both engines replace the title unconditionally |
| Tags | `paperless-ai` | paperless-gpt's tags OFF; Paperless native auto-matching excluded for managed tags | Tag sets are replaced wholesale, not merged |
| Correspondent / type | `paperless-ai`, restricted to existing values (`RESTRICT_TO_EXISTING_*`) | paperless-gpt's correspondent/type OFF. lucaperl (deferred) is the only candidate that never creates correspondents | Both enabled, or either against Paperless native matching |
| Custom fields | Partitioned by field, declared in configuration: `paperless-ai` owns ordinary fields; paperless-gpt owns **DocumentLink fields only**, in Append mode | Each engine disabled per-field for the other's fields; paperless-gpt Replace mode forbidden | Both writing the same field, which loses data silently |
| Extracted text / OCR (`content`) | `flobernd/paperless-paddleocr` for rasterised/scan documents (parser score 15); `toweosp` for mail MIME types only (score 30) - partitioned by source type, disjoint by parser score | `paperless-ai` `OCR_WRITE_BACK=off`; paperless-gpt OCR steps OFF; lucaperl's OCRmyPDF plugin absent; the Paperless Remote OCR workflow action OFF | Both AI tools replace `content` post-hoc if their OCR write-back is left on. Built-in Tesseract remains the fallback for types flobernd does not claim |
| Archive file | `flobernd` (consumption-time PDF/A) for scans; `toweosp` (Ghostscript rendition) for mail | `paperless-ai` `OCR_SEARCHABLE_PDF=off`; paperless-gpt `PDF_UPLOAD_MODE` unset, version mode OFF | Either AI tool uploading a searchable PDF creates a competing version/archive writer |

Rule: enabling a second product means disabling its write steps outside its owned partition,
verified in configuration, not assumed. The partition must be stated in the deployment
config next to the plugin that owns each field.

Runtime seam, reconciled with WF-06: both metadata engines are configured against a local
LLM endpoint, and WF-06 selects llama.cpp rather than Ollama as the primary runtime. The
plugins speak OpenAI-compatible/Ollama-style HTTP, so pointing them at a llama.cpp server is
the intended wiring. **NOT RUN:** that wiring has not been exercised; it is an assumption to
prove in the benchmark, and it is also per-plugin (some engines hard-code provider SDKs).

## Remaining gaps after adoption

| Gap (from the baseline absent list) | Covered by adoption? | Thin adapter still needed |
|---|---|---|
| Per-page structured text | No - flobernd flattens its boxes to column-aware plain text; both parsers keep Paperless' whole-document `content` contract | Backend re-parse of the stored original (docling/PaddleOCR JSON to page+bbox blocks through the existing `parser-adapter.js`); Paperless stays text-only. Scope caveat from WF-06: on Profile A this is a *second* parse of the same originals over the same single memory bus, so re-parsing is justified only for document classes that need layout (WF-05 decides), never as the default path for every document |
| Layout/bbox, reading order, tables, forms | No - no adopted component persists coordinates in Paperless | The same re-parse adapter; layout output lives in the Second Brain store and is never written back |
| Signature awareness | No - toweosp merely excludes `.p7s` attachments, and Exerra is REJECTED for lack of a licence | A clean-room implementation from the WF-14 stance (c) over pyHanko (MIT) / DSS (LGPL): read the original, write only a verdict custom field |
| Cross-document correlation | Partial - paperless-gpt DocumentLink does conservative exact-reference linking (invoice to reminder to amendment) | A thin adapter for entity/dossier resolution in the backend segment store; gpt links are input evidence, not the graph authority |
| Citation-grade provenance | No - paperless-ai "Ask" cites documents, not segments or offsets; no adopted tool mints segment IDs | The existing backend SHA-256 identity, deterministic segmentation and citation resolver remain the provenance authority, fed by the WF-09 connector |
| Stamp/seal detection, handwriting beyond text | No structured detection; VLM OCR options (flobernd `vl-remote`, paperless-gpt LLM OCR) only improve raw text | Defer; revisit only if a benchmark proves a text-quality failure on a document class |

## NOT VERIFIED / NOT RUN

- **NOT RUN:** any install, container, consumption, OCR, mail fetch, API call against a live
  v3.5.1 server, model download, or benchmark. Every verdict rests on static tag evidence.
- **NOT VERIFIED:** paperless-gpt and mail-parser behaviour on v3.5.1 (no 3.5.x statement;
  the mail parser has no CI); the cause of paperless-ai's red round-trip CI (the failing
  `document_importer` step is visible in the run summary, the reason is not); any project's
  RAM or latency figures (project-published, not measured here); `L3tum/doc-worker`
  functionality; transitive and model-weight licences of the adoptable candidates (WF-14).
