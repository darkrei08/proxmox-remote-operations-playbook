# Paperless-ngx capability baseline

**Status:** Researched (WF-02, issue #65). **Evidence:** `PASS` for version and for static
documentation/source at the pinned tag. `NOT RUN`: no Paperless instance was installed,
consumed into, or exercised; every row below is upstream documentation or source at that tag,
not a runtime observation.

## Pinned baseline

Verified 2026-12-10 against `gh api repos/paperless-ngx/paperless-ngx/releases`:

| Check | Result |
|---|---|
| Latest stable release (`prerelease=false, draft=false`) | **v3.5.1, 2026-11-18** |
| Next below | v3.5.0 (2026-11-17), v3.4.2 (2026-11-03) |
| Any newer release or tag | None |
| Decision | **PIN v3.5.1** (tag object `e52d70fb61ec`). It is current, not assumed. |

All paths below are in `paperless-ngx/paperless-ngx@v3.5.1`.

## Capability table

Class: `native` / `native-with-config` / `plugin-only` / `absent`.

| Capability | Class | Evidence at v3.5.1 |
|---|---|---|
| Document types, nested tags, correspondents, storage paths | native | `docs/usage.md` Terms; matching models `src/documents/models.py:200ff`; auto-matching and ML suggestions `advanced_usage.md#automatic-matching`, `usage.md#Document-Suggestions` |
| Custom fields (Text, Boolean, Date, URL, Integer, Number, Monetary, DocumentLink, Select; source also `longtext`) | native-with-config | `usage.md#custom-fields`; `models.py:1318-1345`. One value per field per document; type immutable after creation |
| Templates | absent as an entity; native-with-config for filenames | Consumption Templates became Workflows in v2.3 (`usage.md#Workflows`). Jinja filename/storage-path templates remain (`advanced_usage.md#filename-templates`) |
| Workflow triggers | native | Five types: Consumption Started, Document Added, Document Updated, Scheduled, Manual (`usage.md#workflow-trigger-types`) |
| Workflow filters | native | Source, filename/path wildcards, mail rule, content matching; any/all/no tags, type, correspondent, storage path, custom-field query (`#workflow-trigger-filters`) |
| Workflow actions | native | Assignment, Removal, Email, Webhook, Move to Trash, Password Removal, Remote OCR, Apply AI Suggestions (`#workflow-action-types`) |
| Consumption pipeline | native | Consumption directory, Web UI upload, REST POST, mail (`usage.md` Adding documents). Original stored unmodified; consumed files removed from the consumption directory |
| Exact duplicate detection | native-with-config | Since v3 duplicates are **not** rejected by default: warning logged, Duplicates tab, `has_duplicates=true`. `PAPERLESS_CONSUMER_DELETE_DUPLICATES=true` restores reject behaviour. Matched on original/archive checksum (`usage.md#Duplicate-documents`, `models.py:277-292`) |
| Fuzzy duplicate detection | native-with-config (manual CLI) | `document_fuzzy_match`, default ratio 85.0, optional `--delete`; content only, ignores metadata (`administration.md#hub_fuzzy_duplicate`) |
| Mail rules | native-with-config | IMAP accounts and rules (folder, max age, sender/subject/body/attachment filters; delete/mark-read/flag/move/add-tag). Processed-mail UID tracking prevents reprocessing (`usage.md#incoming-mail`) |
| Mail OAuth2 | native-with-config | Gmail/Outlook OAuth2 with automatic token refresh (`usage.md#OAuth-Email-Setup`, `configuration.md#email_oauth`) |
| Mail GPG decryption | native-with-config | Host `gpg-agent` socket plus pubring mounts; `PAPERLESS_ENABLE_GPG_DECRYPTOR` (`advanced_usage.md#gpg-decryptor`) |
| Mail scheduling | native-with-config | `PAPERLESS_EMAIL_TASK_CRON`, default every 10 minutes with install offset; `"disable"` stops fetching (`configuration.md:1262`) |
| REST API and versioning | native | Basic, session, Token (`POST /api/token/`), Remote-User, headless OIDC (`docs/api.md#Authorization`). OpenAPI at `/api/schema/view/`. Version via `Accept: application/json; version=N`; supported **9 and 10**, default 10; invalid version returns 406; `X-Api-Version` response header; old versions supported at least one year (`#API-Versioning`) |
| Webhooks | native-with-config | Workflow Webhook action: POST URL, body text or key-value, JSON/form encoding, headers, placeholders; port/local-URL restrictions configurable (`usage.md#workflow-action-webhook`) |
| Barcode/QR splitting | native-with-config | PDF (TIFF opt-in); QR, DataMatrix, Aztec, PDF417, EAN/UPC, Code128/93/39, Codabar, I2of5. Separator-page splitting, ASN assignment, tag-barcode assignment/splitting. Stored barcode values (opt-in) are kept per page/type/content, searchable, exposed at `/api/documents/{id}/metadata/` (`advanced_usage.md#barcodes`) |
| Text extraction chain | native | Built-in parser registry: Text, Rasterised/Tesseract, Mail, Tika, Remote (`src/paperless/parsers/registry.py:200-210`). The rasterised parser wraps **OCRmyPDF**, which drives Tesseract. OCR modes `auto` (default, embedded-text detection, `--skip-text`), `redo`, `force`, `off`; `PAPERLESS_OCR_LANGUAGE` default `eng`, clean/unpaper, deskew, rotate, DPI, page cap (`configuration.md#ocr`, `parsers/tesseract.py:264-396`) |
| Tika/Gotenberg (Office, .eml) | native-with-config | Off by default; external Tika and Gotenberg endpoints required (`configuration.md#tika`, `PAPERLESS_TIKA_ENABLED=false`) |
| Remote OCR | native-with-config | **Azure Document Intelligence only**, opt-in; score 20 beats local Tesseract; global or `workflow_only` via the Remote OCR workflow action, reprocessing included (`usage.md#Remote-OCR`, `parsers/remote.py`) |
| Archive PDF/A | native-with-config | `PAPERLESS_ARCHIVE_FILE_GENERATION=auto\|always\|never` (default `auto`: scanned/image-based yes, born-digital no); the original is never overwritten. The Tika parser always produces a *display rendition*, but `can_produce_archive` is `False` for it, so a Tika rendition is **not** an archive PDF/A (`configuration.md:959ff`, `administration.md#archiver`) |
| Page thumbnails | native | One thumbnail per document (webp), generated at consumption; `document_thumbnails` regenerates (`administration.md#thumbnails`, `parsers/tesseract.py:165-170`) |
| Permissions and object-level access | native | Global per-area CRUD/view permissions (including Workflows, Mail, ShareLink, SystemMonitoring) plus per-object owner and view/edit grants for users/groups on documents, tags, types. An ownerless object is visible to any authorised user. A tag permission does **not** cascade to its documents (`usage.md#Permissions`, `models.py` ModelWithOwner) |
| Exporter / importer | native (CLI) | `document_exporter`: `manifest.json` plus originals/archives/thumbnails, `--data-only`, `--passphrase`, `-c` and other flags, zip codecs including zstd (needs Python 3.14 on both sides). `document_importer`: empty instance required, version match recommended (`administration.md#exporter/#importer`) |
| Extension points without a fork | native / plugin-only | Workflows, webhooks, pre/post-consume scripts with `DOCUMENT_*` environment variables (`advanced_usage.md#consume-hooks`), the REST API, third-party parser plugins via the `paperless_ngx.parsers` entry point (score above 10 overrides built-ins; **not officially supported**), date-parser plugins (`development.md#Making-custom-parsers`, `advanced_usage.md#parser-plugins`) |
| AI features (suggestions, LLM index RAG, chat) | native-with-config | Optional and off by default for the LLM index; sends content to the configured provider, with an upstream privacy warning (`usage.md#AI-Features`, `advanced_usage.md#ai-features`) |

## Genuinely absent

| Item | Verdict | Evidence |
|---|---|---|
| Per-page structured text | **absent** | `Document.content` is a single whole-document `TextField`, documented as raw text-only and primarily for searching (`models.py:250-258`). Only an integer `page_count` exists per document (`models.py:295`). OCRmyPDF sidecar text exists transiently in the parser (`tesseract.py:251,323`) but is flattened into `content`; there is no per-page text in the model or the API. Exception: barcode values are stored per page |
| Layout-aware extraction (bounding boxes, reading order, tables, key-value, forms) | **absent** | The parser contract is plain text, thumbnail, optional date, optional PDF/A (`development.md:395ff`). No coordinates or blocks in the stored model |
| Signature awareness | **absent** | No detection or validation. Only a warning that rotation/page deletion invalidates a digital signature, plus the PDF password-removal workflow (`usage.md#PDF-Actions`, `#workflow-action-password-removal`) |
| Cross-document correlation | **limited** | Only symmetric DocumentLink custom fields. No entity extraction or linking, no dossier graph; matching and suggestions are per-document |
| Citation-grade segment provenance | **absent** | No segment IDs, offsets or page mapping for text. The LLM index and chat are not a citation substrate |
| Stamp/seal detection, handwriting beyond the OCR text layer | **absent** | Not in the parser contract or the docs at this tag |

The absent list is the whole design space for adapters. Anything not on it must be proven
absent again before a downstream project builds it, because Paperless already has two
precedents for looking missing when it is not: IMAP ingestion and OCR.

## Duplication analysis against `pi-second-brain-backend`

The backend already implements the pipeline listed in the first column. Verdicts are about
overlap, not about which side is right; WF-03, WF-04 and WF-09 decide the seams.

| Backend capability | Paperless overlap | Verdict |
|---|---|---|
| SHA-256 source/document/segment identity (`src/ingest-directory.js`, `src/citation-resolver.js`) | Paperless stores `checksum` and `archive_checksum` per document/version, but no segment identity | **Complement.** Paperless files stay the source objects; the backend remains the identity authority for source, document and segment. Duplicate only if both mint competing document IDs |
| Deterministic segmentation, 1200-char default (`src/segment-document.js`) | None: Paperless keeps whole-document text | **Complement.** Backend segmentation is still required and runs over Paperless `content` or the stored original |
| Parser normalisation to page+bbox blocks for docling/mineru/paddleocr JSON (`src/parser-adapter.js`) | Conflicts if Paperless OCR is the sole capture: bounding boxes, layout and reading order are discarded at ingestion | **Complement only if the backend re-parses the stored original; conflict if it consumes only flattened text.** Licence caveat: MinerU is benchmark-only under the licence register (commercial thresholds, attribution), so a MinerU re-parse path cannot be assumed available for production use. Decide per document class in WF-05 |
| OpenAI-compatible embeddings (`src/embedding-client.js`) | The Paperless LLM index duplicates an embedding/index layer internally | **Partial duplicate.** Do not adopt the Paperless LLM index as Second Brain retrieval; backend embeddings stay authoritative. Paperless AI chat is a separate consumer surface |
| Hybrid pgvector+FTS retrieval (`src/postgres-store.js`) | Paperless has its own Tantivy full-text search plus fuzzy search | **Complement with drift risk.** Paperless search serves the DMS UI; pgvector+FTS serves RAG and citations. The two indexes can disagree, so Paperless search is non-authoritative for answers |
| Ingestion (directory/API watch) | Paperless consumption directory, UI, API, mail, webhooks and post-consume scripts | **Duplicate path if both watch folders; complement if Paperless is the entry point** and the backend ingests via API, webhook or hook (WF-09). Keep exactly one watcher per source |

## NOT RUN / NOT VERIFIED

- **NOT RUN:** any Paperless-ngx install, document consumption, OCR quality measurement,
  barcode scan, mail fetch (IMAP/OAuth2/GPG), Tika/Gotenberg or Azure remote OCR,
  exporter/importer round-trip, or API behaviour against a live v3.5.1 server.
- **NOT VERIFIED:** runtime defaults beyond the docs (exact cron offsets, thumbnail page
  selection), v3.5.1 changelog deltas against v3.5.0, upstream issues or backports after
  2026-11-18.
- Backend file-level claims are taken from the Phase 1 audit of `pi-second-brain-backend`
  `main`; they were not re-verified in this worktree.
