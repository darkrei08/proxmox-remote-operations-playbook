# Extraction routing: from raw bytes to text, each stage at most once

**Status:** Design proposal (WF-05, issue #68). **Evidence:** `SRC` = read at a pinned tag on
2026-12-10; `PUBLISHED` = vendor/project figure; `ESTIMATE`/`PROPOSED` = derived or designed
here. **NOT RUN:** no parser, OCR engine, container or Paperless instance was executed.
Licence verdicts are carried from the [licence register](licence-register.md) unchanged;
Paperless facts from the [capability baseline](paperless-capability-baseline.md) at v3.5.1;
the single-writer partition from the [plugin adoption matrix](plugin-adoption-matrix.md),
which this document does not re-open.

## Governing constraints (carried, not re-decided)

- Paperless `content` is whole-document text only; per-page text, bounding boxes, reading
  order and tables are absent at v3.5.1 (`src/documents/models.py:250-258,295`). Anything
  coordinate-bearing lives only in the backend page+bbox store.
- flobernd/paperless-paddleocr owns Paperless-side OCR text for scans (parser score
  15) **subject to the WF-16 supersession**: WF-16 makes native Tesseract/OCRmyPDF the
  reproducible V0 baseline/fallback and flobernd a benchmark-gated candidate (see the
  supersession note in the plugin adoption matrix). Until its gates pass, "flobernd" in
  these routes reads as "the Paperless-side OCR writer selected under the WF-16 gates";
  the single-writer partition itself is unchanged; toweosp (BENCHMARK) owns mail MIME only (score 30); the built-in Tesseract rasterised
  parser is the fallback for types flobernd does not claim. Backend re-parse is therefore
  only for classes that need layout, never the default path.
- MinerU and Chandra weights are benchmark-only by licence. All VLM OCR needs a GPU
  (Profile C) or is off: vLLM is unusable on Profiles A/B.
- Profile A runs a one-heavy-worker schedule under a 6 GB WSL2 cap, with the OCR worker peak
  unbudgeted and NOT VERIFIED. Every route below must be queueable, single-instance, and
  unloadable around other heavy jobs.
- Ingestion contract v1 states are `pending, accepted, quarantined, rejected` with a mandatory
  `reason_code` outside `pending`/`accepted`.

## Decision ladder (first decisive rung wins)

| # | Rung / signal | How measured | Threshold | Class |
|---|---|---|---|---|
| L0 | Integrity gate | Magic/MIME sniff against the declared `source.mime_type`; PDF encryption dictionary present; `size_bytes` recorded before hashing | Encrypted goes to Route F. Oversize per the L5 cap goes to chunk/quarantine. Mismatch quarantines as `mime_mismatch` | SRC (contract); cap PROPOSED |
| L1 | Embedded text layer per page | Extract the text layer page by page; compute chars/page and the share of pages with text. This is exactly OCRmyPDF `auto` mode (`--skip-text`) behaviour in Paperless (`parsers/tesseract.py:264-396` @v3.5.1) | PROPOSED accept-as-born-digital: median >= 100 chars/page **and** >= 90% of pages >= 20 chars. Below that goes to L2 per page (mixed documents split by page, Route E) | Behaviour SRC; tuple PROPOSED |
| L2 | OCR quality signal, only where OCR actually ran | Three signals with different availability (verified box below) | PROPOSED: sample-page (first + middle) Tesseract TSV mean word confidence >= 70 accept; 50-69 gets one fallback-engine attempt with a *different* engine than the one already used for that type; < 50 quarantines as `ocr_low_confidence`. Zero chars on a non-blank page is `zero_text_result`. Under 20 chars on a visually dense page is suspect and escalates once | Thresholds PROPOSED |
| L3 | Language / script | Unicode block census over the L1/sample text; script other than Latin, or the installed Tesseract language missing (`PAPERLESS_OCR_LANGUAGE`, default `eng`, `configuration.md` @v3.5.1) | Latin IT/EN goes to the classic engines. Non-Latin or complex script goes to the L4 layout route; a VLM only on a Profile C GPU | PROPOSED heuristic |
| L4 | Layout complexity | PROPOSED proxies available without a layout engine: bounding-box x-cluster count from any probe parse, table ruling-line density, document class (L6). No layout metric exists Paperless-side (absent, baseline) | Form/invoice/table-heavy/multi-column goes to backend layout re-parse (Route B/C). Plain prose needs no re-parse: Paperless text suffices | PROPOSED |
| L5 | Page count / size bounds | Page count (PDF `/Count`); Paperless `PAPERLESS_OCR_PAGES` caps the pages sent to OCR (`configuration.md` @v3.5.1) | PROPOSED: <= 100 pages is a single job; > 100 pages is processed in sequential chunks of <= 20 pages (Route C defines where chunking happens). Per-chunk timeout budget is `120 s x pages_in_chunk`, PROPOSED, to be tuned in the benchmark. `PAPERLESS_OCR_PAGES` must not be used to silently truncate a bundle | Bounds PROPOSED |
| L6 | Document class | `source_kind` plus Paperless type/tags/workflow filter (contract and baseline) | Class selects Routes A-F. A class needing citations or layout (forms, invoices, tables) forces the L4 re-parse regardless of an L2 pass | PROPOSED mapping |

**Verified signal availability (what the engines actually emit):**

- Tesseract TSV output has the header `level page_num block_num par_num line_num word_num
  left top width height conf text` (`tesseract-ocr/tesseract@5.5.5`,
  `src/api/renderer.cpp:170-171`, SRC), and `tessdata/configs/tsv` sets
  `tessedit_create_tsv 1` (SRC). Per-word confidence and bounding boxes are therefore
  obtainable, but only if the pipeline requests TSV. The Paperless/flobernd path does not
  persist it. PROPOSED: a backend probe on sample pages only, never a second full OCR.
- The OCRmyPDF sidecar is plain OCR **text only, with no confidence**
  (`ocrmypdf/OCRmyPDF@v17.15.1`, `docs/cookbook.md`, SRC). Pages skipped via
  `--pages`/`--skip-big`/`--tesseract-timeout` are absent from the sidecar, so absence is
  ambiguous (blank, skipped, or timed out) and must never alone prove "no text".
- Character yield per page is derivable from the sidecar or text layer in any pipeline. It is
  the only quality signal available on the default Paperless path today; L2 confidence probing
  is a backend-side addition.

## Candidate classification

Role key: **default / fallback / benchmark / reject**. Benchmark means inside the WF-16
evaluation only, never a production route until a gate passes. Figures are PUBLISHED vendor
numbers unless marked ESTIMATE/NOT VERIFIED; none was measured here.

| Candidate (pin) | Role | Licence (WF-14 register) | GPU/cloud | Resource figure (class) |
|---|---|---|---|---|
| Tesseract 5.5.5 | Fallback: Paperless built-in where flobernd does not claim; backend TSV probe (L2) | Apache-2.0 at the repo (SRC; no register row yet - follow-up) | CPU only | NOT VERIFIED here; a vendor comparison table puts Tesseract 5 at 2.9 pg/s (PUBLISHED, Marker README) |
| OCRmyPDF v17.15.1 | **Default orchestrator** Paperless-side; wraps whichever OCR plugin; `--skip-text/redo/force` | MPL-2.0, weak/file-level copyleft, ADOPTABLE (register). Obligations: modified MPL files carry source and licence. (An earlier draft of this document mislabelled it "strong-file copyleft"; the register wording governs) | CPU; delegates to the engine | No engine RSS of its own; sidecar is text only (SRC above) |
| PaddleOCR v3.8.0, classic PP-OCRv5/v6 recipes only | **Default engine** inside Paperless via flobernd (classic-cpu); backend layout re-parse via PP-StructureV3 JSON (already in `parser-adapter.js`) | Apache-2.0 code PERM; weights/deps NOT VERIFIED | Classic: CPU ok. VL/vLLM modes: GPU, Profile C only | flobernd peak NOT VERIFIED; the only published PaddleOCR peak in evidence is lucaperl's about 4.3 GiB/page on a different stack (WF-03). VL path NOT VERIFIED on A/B |
| RapidOCR v3.10.1 | Fallback/benchmark: backend CPU ONNX OCR for L2-escalation pages | Apache-2.0 code PERM; weights NOT VERIFIED | CPU default; optional GPU/TensorRT engines | Throughput/RSS NOT VERIFIED (no figure in the README @v3.10.1) |
| OpenVINO 2026.5.1 | **Reject as a ladder engine** (it is a runtime, not OCR); benchmark-only as a RapidOCR/encoder backend on a Profile C Intel target (WF-06 verdict) | Apache-2.0 PERM | Intel iGPU target only | NOT VERIFIED per platform (WF-06) |
| Docling v2.157.0 (library) | **Default backend layout re-parse** for L4 classes (page+bbox, tables, reading order), with its internal OCR **disabled** when the input already carries a text layer (see Route B) | MIT code PERM; downloaded weights NOT VERIFIED | CPU possible; GPU optional | NOT VERIFIED here; a vendor table scores Docling 67.5 at 11-17x slower than a CPU fast mode (PUBLISHED, Marker README) |
| Docling Serve v1.41.0 | Benchmark: serving wrapper only, same engine as Docling; adopt only if queueing is needed | MIT (repo SRC @v1.41.0; no register row) | CPU image exists | CPU image 4.4 GB (PUBLISHED, README) - image size, not RSS; RSS NOT VERIFIED |
| LiteParse node-v2.23.3 | Benchmark/fallback for born-digital plus tiling backend parse | Apache-2.0 PERM | CPU/ONNX, no GPU (README) | OCRia-nano models 60-75 MB download; 4.78 pg/s on 2 vCPU/4 GiB and 16.95 pg/s on 8 vCPU (PUBLISHED vendor, README) |
| Xberg v1.5.5 (ex-Kreuzberg) | Benchmark: multi-format (including Office/.eml) alternative extraction with a content-hash cache | MIT code PERM; deps NOT VERIFIED | CPU by default, no GPU required (README) | RSS/throughput NOT VERIFIED |
| MinerU mineru-4.4.3-released | **Benchmark-only** by licence; never a production route | NOASSERTION, Apache-2.0 plus terms; commercial licence above 100M MAU or USD 20M revenue | CPU basic tier exists; full tier GPU/vLLM | Basic tier: about 0.8 GB model download, 8 GB minimum RAM (PUBLISHED, README tier table) |
| Marker v2.2.1 (`datalab-to/marker`) | Benchmark: the CPU `fast` mode is the only A/B-plausible mode; `balanced`/`vllm` GPU modes are Profile C | Apache-2.0 code PERM; weights separate, NOT VERIFIED | fast: CPU/MPS; balanced/vllm: GPU | fast about 29 MB Indra ONNX, 23.6 pg/s vendor; vllm 4.5 pg/s vendor (PUBLISHED, README); vendor hardware NOT VERIFIED here |
| Surya v0.24.1 | Benchmark only as a Marker VLM backend; no standalone A/B route | Apache-2.0 code; weights NOT VERIFIED | vLLM GPU, or llama.cpp CPU (throughput NOT VERIFIED) | 4.5 pg/s on one H100 at 192 DPI (PUBLISHED, README) |
| GLM-OCR (`zai-org/GLM-OCR`, 0.9B) | Benchmark, Profile C GPU self-host only; the cloud API path is rejected (egress plus the no-purchase policy) | Apache-2.0 repo (SRC; no register row) | vLLM/SGLang/Ollama GPU, or cloud API (rejected here) | RSS/VRAM NOT VERIFIED |
| LightOnOCR | Benchmark GPU only; the register's named-id BLOCKED verdict stands, so only the successor `LightOnOCR-2-1B-ocr-soup` (apache-2.0) is benchmarkable until the artifact identity is re-confirmed | Code Apache-2.0 (repo SRC); weights: successor PASS, named id NOT VERIFIED (401) | vLLM GPU (README serve flags) | NOT VERIFIED |
| Granite Docling 258M (Hugging Face) | Benchmark: CPU-plausible Docling-format alternative; its card tags `en` only, so the L3 language gate must pass first | apache-2.0 card tag; weights-versus-code scope NOT VERIFIED | transformers image-to-text; CPU possible | 258M params implies about 0.5 GB FP16 weights (ESTIMATE); RSS NOT VERIFIED |
| Chandra OCR (weights `datalab-to/chandra-ocr-2`, code `datalab-to/chandra` v0.3.0) | **Benchmark-only**; the licence dominates the code licence; never production | Weights OpenRAIL-M modified, BENCHMARK-ONLY; README: commercial self-hosting requires a licence (PUBLISHED) | vLLM GPU recommended (README) | NOT VERIFIED |
| olmOCR v0.4.27 (7B VLM) | Benchmark GPU only; **reject on A/B** | Apache-2.0 code (repo SRC); weights licence NOT in the register, NOT VERIFIED | GPU required, at least 12 GB VRAM (PUBLISHED, README) | At least 12 GB VRAM (README) - exceeds every A/B budget |
| MarkItDown v0.1.10 | Fallback: backend-only Office/text/HTML-to-Markdown re-parse when layout is needed; never writes Paperless | MIT PERM | CPU | NOT VERIFIED |

## Routes

**Route B's second-OCR rule (binding).** A backend layout re-parse never re-OCRs. Its input is
the **archive PDF/A produced by flobernd, which already carries the OCR text layer**, and OCR
inside the re-parse engine is **disabled by configuration** (for Docling: its OCR stage off;
the text layer is used as-is). The only exception is a page that has no text layer in the
archive at all, which is a Route E page-scoped OCR by flobernd, not a re-parse. This is what
keeps "each stage at most once" true: Paperless OCRs once, the backend only structures text
that already exists. WF-09's connector contract encodes the same rule.

| Route | Trigger (ladder) | Component runs (once) | Output lands | Single-writer rule |
|---|---|---|---|---|
| A. Born-digital PDF | L1 pass | Paperless native parser (text layer extracted); no OCR anywhere | Paperless `content` (whole-document text); backend segments from that text (1200-char default) | The Paperless parser writes `content`; the backend writes only segments and embeddings. No re-parse unless L4/L6 forces it |
| B. Scanned PDF (<= 100 pp) | L1 fail pages; L2/L3/L4 evaluated | Paperless: flobernd PaddleOCR classic via OCRmyPDF (default). Tesseract built-in only where flobernd does not claim the type. Backend layout re-parse **iff** the L4/L6 class needs it: Docling (default) over the **archive PDF/A with its text layer**, OCR disabled, to page+bbox JSON via the existing `parser-adapter.js` | (i) Paperless `content` plus archive PDF/A from flobernd; (ii) layout blocks only in the backend store | flobernd is the sole Paperless OCR writer (WF-03); backend layout output is never written back to Paperless. paperless-ai `OCR_WRITE_BACK` off, paperless-gpt OCR off (WF-03) |
| C. Scanned bundle > 100 pages | L5 | As B, with chunking defined below | As B, per chunk; the document is accepted only when every chunk has landed | As B; a partial bundle is never half-accepted (see failures) |
| D. Office / .eml / .msg | MIME at L0 | Paperless Tika parser (native-with-config, off by default @v3.5.1) for Office; Gotenberg only for rendition; mail MIME via toweosp if its benchmark passes, else the native mail parser. Backend MarkItDown/Xberg only for an L4 layout re-parse | Paperless `content` (plus a display rendition, explicitly **not** an archive PDF/A for Tika per the baseline); backend blocks only on re-parse | Exactly one Paperless parser claims the MIME type (score partition, WF-03); a backend re-parse never overwrites `content` |
| E. Image-only pages inside a mixed PDF | L1 per-page split | Born-digital pages: text layer. Image pages only: flobernd/OCRmyPDF restricted to those pages (sidecar `--pages` semantics, SRC) | Paperless `content` assembled once by the Paperless parser; backend page+bbox only if L4 fires, page-scoped to the image pages where possible | One Paperless write; OCR runs on the subset of pages and never re-OCRs digital pages |
| F. Encrypted / password PDF | L0 | No OCR or parser attempt. If a password is supplied through the Paperless Password Removal workflow action (native @v3.5.1, baseline), Paperless decrypts and the document re-enters the ladder at L1 as a new attempt; otherwise it quarantines | The original is preserved untouched; decrypted bytes are a processing intermediate and the original remains the identity (`basis=original_file`) | The Password Removal workflow is the only decrypt writer |

**Route C chunking point (binding).** Chunking happens **inside the backend, never before
consumption**. Splitting a bundle into separate Paperless documents before consumption would
create fragment roots with fragment natural keys, and WF-09's one-row-per-root connector would
then fragment the bundle irrecoverably. Instead:

- The bundle is consumed **once** as one Paperless root document under one natural key from
  the ingestion contract. flobernd/OCRmyPDF owns the whole-document `content` write, exactly
  as in Route B; `PAPERLESS_OCR_PAGES` is left unset so no page is silently dropped.
- Chunking (page-range units of <= 20 pages, PROPOSED) exists only in the backend layout
  re-parse and segmentation stages, checkpointed per WF-07. Chunk outputs are backend-store
  artifacts keyed by (natural key, document version, page range); they are never Paperless
  documents and never mint natural keys.
- The natural key is the bundle's. Every chunk carries it plus its page range in provenance,
  so reassembly is a query, not a reconstruction.
- Acceptance: the manifest state stays `pending` beside Paperless until all chunks land, then
  becomes `accepted`. A bundle whose Paperless `content` exists but whose chunks are
  incomplete is **not** half-accepted: retrieval sees either the previous accepted version or
  nothing (WF-09's fencing rule).

## Failure behaviour (contract states)

PROPOSED mapping. `state` and `reason_code` are written beside Paperless (the contract says
Paperless cannot store quarantine authoritatively) and mirrored as the tag
`state:quarantined` for visibility (WF-04 mapping).

| Failure | Detection | End state | Reason code | Retry |
|---|---|---|---|---|
| Parser unavailable (Tika/engine down, plugin import failure) | Pre-flight health check, or a parser exception before any page is processed | `quarantined` | `parser_unavailable` | Automatic retry with backoff once the dependency returns. Never fall through to a second engine silently: a fallback engine is a new, logged attempt, and it must be a different engine from the one already used for that type |
| Timeout (per-chunk budget from L5: `120 s x pages_in_chunk`) | OCRmyPDF `--tesseract-timeout`-class signal, or a worker watchdog. Sidecar page absence alone is NOT proof (SRC) | `quarantined` at chunk level | `parser_timeout` | Retry the chunk once at a higher budget or with the fallback engine (the L2 50-69 band). A second failure stays quarantined for a human |
| Page cap exceeded | The L5 chunker refuses an oversize single job | `pending` (chunked) if chunkable; `quarantined` if a single page/image exceeds the size cap | `page_cap_exceeded` / `oversize_single_page` | Chunking is the normal path (Route C), not an error state; quarantine only when chunking is impossible |
| Zero-text result | L1/L2: 0 chars on a non-blank page after OCR, or confidence < 50 after one fallback | `quarantined` | `zero_text_result` / `ocr_low_confidence` | One fallback-engine attempt (a different engine, logged); then human review. A blank-page bundle may be reclassified `rejected` by an operator |
| Encrypted, no password | L0 encryption dictionary (Route F) | `quarantined` | `encrypted_no_password` | Only via the Password Removal workflow with a supplied password |
| MIME mismatch / corrupt bytes | L0 sniff against the declared type | `rejected` if the bytes are unparseable after one parser attempt; `quarantined` if mismatched but parseable | `mime_mismatch` / `corrupt_source` | No automatic engine cycling |

Invariants: a document is `accepted` only when its routed stage(s) completed exactly once
and, per its class, Paperless `content` or backend blocks exist. Retries never change the
hash basis: a retry keeps `basis=original_file`, and new OCR output is a new
`normalised_text` hash beside Paperless (contract). The same natural key plus the same hash
is always a no-op.

## NOT VERIFIED / NOT RUN

- **NOT RUN:** any engine, parser, Paperless instance, benchmark, model download, or
  container. Every throughput, RSS and VRAM figure above is PUBLISHED vendor data or
  ESTIMATE, none measured on Profiles A/B/C.
- **NOT VERIFIED:** flobernd PaddleOCR peak RSS on Profile A (the whole-stack fit remains
  unproven per WF-06); RapidOCR/Docling/Xberg/MarkItDown throughput on A/B; Granite-Docling
  Italian quality (its card tags `en`); the cost of the backend-side Tesseract TSV probe;
  any Docling Serve queueing benefit; GLM-OCR/LightOnOCR weight licences at pinned
  checkpoints (register follow-up); the olmOCR weights licence; a Tesseract register row.
- The L1-L6 thresholds (chars/page, confidence bands, the 100-page route split, 20-page
  chunks, the `120 s x pages` timeout budget) are PROPOSED starting values for the WF-16
  benchmark gate, not measurements. They must be ratified or replaced with measured values
  before any route leaves BENCHMARK status.
