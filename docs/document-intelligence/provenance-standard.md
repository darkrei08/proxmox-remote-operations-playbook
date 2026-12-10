# Hash, provenance, version, checkpoint and cache standard

**Status:** Design proposal (WF-07, issue #70). **Evidence:** read-only against the WF-04
contract and schema, the WF-01/02/03/06/12/14 documents in this directory, and the backend
capabilities audited in WF-02 (`src/ingest-directory.js`, `src/segment-document.js`,
`src/citation-resolver.js`, `src/parser-adapter.js` on `pi-second-brain-backend` `main`).
**NOT RUN:** no implementation exists; every hash and id below is synthetic. The byte-exact
grammar in section 1.2 is the part of this document that two independent implementers must be
able to reproduce bit-for-bit.

## 1. Hash definitions

Algorithm is SHA-256, lowercase hex, per the WF-04 schema (`content_hash.algorithm: sha256`,
closed in v1). Pure byte hashes (no framing) are used where Paperless compatibility matters;
every other digest uses the framing grammar in section 1.2 so types cannot collide. Every
hash is stored with its basis/kind; values of different bases are never compared (WF-04 rule).

| Name | Bytes hashed | Basis/kind | Notes |
|---|---|---|---|
| Source identity | Exact received file bytes, before any transform | `original_file` | Primary byte identity (WF-04). Equals the Paperless `checksum` only if the consumed bytes are the original (baseline `models.py:277-292`; mapping in the ingestion contract) |
| Archived rendition | Exact bytes of the produced PDF/A file | `archived_pdfa` | Equals `archive_checksum` under the same condition. Paperless-native text is whole-document only; there is no per-page text (baseline, `models.py:250-258`) |
| Document text | Canonicalised whole-document text (NT-1, section 1.1), reading order | `normalised_text` | Beside Paperless only; Paperless has no such field (WF-04 mapping) |
| Segment | Framed digest per section 1.2 over the document-text hash, codepoint offsets and the canonicalised segment slice | provenance-local `segment_text` | Pins the existing backend SHA-256 segment identity (`segment-document.js`, 1200-char default per the baseline) to portable inputs. Page/bbox locators are versioned metadata, not part of identity, so a layout re-parse with identical text keeps segment ids; the citation resolver resolves locators per processing version |
| Media file | Exact received audio/video/image bytes | `original_file` (with WF-04 `source_kind`) | The same contract as documents (WF-04 video example) |
| Media derivatives | Exact extracted-audio / frame bytes | provenance-local `media_derivative` | Not a WF-04 `content_hash` basis in v1; lives only in provenance transforms |
| Transcript | (a) canonical word text only; (b) timed records under CJ-1 (section 1.2), LF-joined, UTF-8 | `transcript_text` / `transcript_timed` | Two hashes: wording identity versus timing identity. An ASR re-run with the same words but new timings changes only (b) |

Document identity (PROPOSED) is `natural_key + document_version_seq` (section 3), not a hash.
Source identity is the `original_file` hash. Content identity is the `normalised_text` hash.

### 1.1 Canonical text spec NT-1

Input is a sequence of Unicode scalar values in reading order (parser blocks joined: blocks
within a page by `\n\n`, pages by `\n\n\f\n\n`).

1. Drop one leading U+FEFF if present.
2. Unicode NFC normalisation, **normative version Unicode 16.0**. An implementation using a
   different Unicode version must record its version in the processing fingerprint (section
   3) rather than silently producing a different digest; it does not claim NT-1 conformance.
3. Map CRLF and CR to LF; map U+00A0 and all Zs to U+0020; map tab to space.
4. Delete C0 controls **except LF (U+000A) and FF (U+000C)**, and delete U+007F.
   U+000C is exempt deliberately: it is the page separator in the join above, and deleting it
   would erase page boundaries from the digest, collapsing documents that differ only in
   pagination.
5. Per line: collapse runs of space to one space; trim leading/trailing spaces.
6. Collapse 3+ consecutive LF to exactly 2 LF; strip leading/trailing LF and spaces at the
   boundaries. (The page separator `\n\n\f\n\n` therefore survives step 6 intact.)
7. Encode UTF-8, no BOM. Digest = SHA-256 of those bytes.

NT-1 is idempotent by construction: segment text is a slice of already-NT-1 document text,
and segment boundaries are trimmed to NT-1 output (PROPOSED), so re-applying NT-1 to a
segment is a no-op. Invalid UTF-8 from a parser is quarantine, never lossy replacement
(WF-04 `failure_state`, reason-coded). The rescan rule is WF-04's and is unchanged: different
bytes always yield a different `original_file` hash; same natural key plus same hash is a
no-op invariant; same key plus a different hash requires `version_kind`
(`revision`/`rescan`) and `supersedes_content_hash`, else quarantine. Classification is a
producer assertion (human, barcode or operator evidence), never auto-derived from
normalised-text similarity, because an OCR-normalised match cannot distinguish
same-paper-different-scan from changed-paper.

### 1.2 Byte-exact framing grammar (normative for this proposal)

Two implementers following this section must produce identical digests. Anything not pinned
here is a defect in this document, not implementer latitude.

- **Hash encoding:** every digest value is stored and compared as 64 lowercase hex characters
  of the raw SHA-256. Where a hex value is an *input* to another digest, the **32 raw bytes**
  decoded from hex are used, never the hex text, except where a rule below says otherwise.
- **CJ-1 (canonical JSON), used for `config_fingerprint`, cache keys and timed transcripts:**
  UTF-8 with no BOM; no insignificant whitespace; object keys sorted by Unicode codepoint;
  separators are `,` and `:`; strings are NFC-normalised then JSON-escaped with
  `ensure_ascii=false` semantics (non-ASCII emitted as raw UTF-8, only `"`, `\` and controls
  U+0000-U+001F escaped, using `\n`, `\r`, `\t` short forms where applicable); integers are
  decimal, no leading zeros, no `+`; **floats are forbidden** - a value that would be a float
  must be represented by the producer as an integer (milliseconds, micro-units) or as a string,
  and a conforming implementation rejects a float in CJ-1 input; booleans and null are the
  literals `true`, `false`, `null`; arrays preserve order.
- **Framed digest:** `SHA256( label || 0x00 || payload )`, label in ASCII.
- **Segment digest** (`segment:v1`): payload =
  `document_text_hash_raw(32) || 0x00 || start_offset || 0x00 || end_offset || 0x00 || segment_bytes`,
  where offsets are **Unicode codepoint offsets** into the NT-1 document text (start inclusive,
  end exclusive), encoded as decimal ASCII with no leading zeros (`0` for zero), and
  `segment_bytes` is the NT-1 UTF-8 encoding of the slice `text[start:end]`.
- **Timed transcript digest** (`transcript_timed:v1`): one CJ-1 object per record with exactly
  the keys `start_ms`, `end_ms`, `speaker`, `text`; `start_ms`/`end_ms` are integers; `speaker`
  is a string or `null`; `text` is NT-1-canonicalised per record. Records are joined by a
  single LF (`0x0A`), no trailing LF. Digest = framed digest over that byte string.
  The word-only digest (`transcript_text`, unframed) is SHA-256 over the NT-1 canonicalisation
  of the records' `text` values joined by `\n\n`.
- **Config fingerprint** (`config:v1`): framed digest over the CJ-1 encoding of the stage
  configuration object. The object must contain the NT-1 Unicode version and every parameter
  that can change output; omitting a behaviour-changing parameter is a producer defect.
- **Cache key** (`cache:v1`): framed digest over the CJ-1 encoding of
  `{stage, input_value_hex, input_basis, tool_name, tool_version, model_file_sha256_or_null,
  config_fingerprint, contract_major}`. Note this one uses the hex *text* of the input hash
  inside CJ-1 (CJ-1 is a text encoding throughout); the raw-bytes rule applies only inside
  binary framing payloads such as the segment digest. The key formula deliberately contains no
  boundary/deployment component: cache isolation is enforced by physically separate stores
  per deployment (WF-13), never by the key. A content-hash hit in another deployment's store
  is a defect to alert on, not a reuse opportunity.

## 2. Provenance record

WF-04 stays unchanged: `provenance_ref` in the manifest is an opaque pointer (1-2048 chars) and
resolves to this record, e.g. `urn:provenance:example-0001` (synthetic, from the WF-04
examples). One derivation rule is fixed here for all of map #63, superseding the `/`-joined
examples in earlier drafts:

> `natural_key = tenant_boundary_class || "|" || source.system || "|" || source.external_id`,
> with no component allowed to contain `|`. A component containing `|` is a producer defect
> and the manifest quarantines (`natural_key_delimiter`). The schema does not pattern-enforce
> this; producers and validators enforce it (WF-15).

| Field | Content |
|---|---|
| `provenance_id`, `contract_version`, `tenant_boundary_class` | Pointer target id; copied from the manifest verbatim, never redefined |
| `natural_key`, `document_version_seq`, `version_kind`, `supersedes_content_hash` | WF-04 names and semantics; lineage (section 3). `supersedes_content_hash` is `null` only for `initial` |
| `source.system`, `source.external_id`, `source.original_filename`, `source.mime_type`, `source.size_bytes`, `source_kind` | Mirrored from the manifest (evidence, not a path) |
| `hashes[]` `{algorithm, value, basis}` | All section 1 hashes for this version; `basis` reuses the WF-04 enum plus the provenance-local kinds |
| `acquisition` `{method, actor_role, received_at}` | `method` enum PROPOSED: `scanner_drop, mail_fetch, ui_upload, api_post, media_drop, manual`; the actor is a role or tool, never a personal identifier; RFC 3339 UTC |
| `transforms[]` (ordered) `{step_id, tool{name,version}, model{id,revision,file_sha256} or null, config_fingerprint, config{summary}, inputs[{kind,hash}], outputs[{kind,hash}], started_at, finished_at, processing_status}` | One entry per stage (parse, OCR, ASR, segment, embed, metadata). The model pin is checkpoint revision plus weight-file SHA-256 (WF-06: a llama.cpp GGUF is pinned by file SHA); `null` for non-model tools. `processing_status` uses the processing vocabulary of section 2.1, **not** WF-04 states |
| `parents[]` | Hashes this version derives from: the prior `original_file` hash (revision/rescan), plus each transform input hash |
| `failure_state` | The WF-04 manifest state only: `pending, accepted, quarantined, rejected`, with `reason_code` when required. Processing progress never writes into this field except through the mapping in section 2.1 |

```json
{
  "provenance_id": "urn:provenance:example-0001",
  "contract_version": "1.0.0",
  "natural_key": "personal|scanner-drop|bundle-0001",
  "document_version_seq": 1, "version_kind": "initial", "supersedes_content_hash": null,
  "source": {"system": "scanner-drop", "external_id": "bundle-0001",
             "original_filename": "scan-bundle.pdf", "mime_type": "application/pdf", "size_bytes": 1048576},
  "hashes": [
    {"algorithm": "sha256", "value": "aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000", "basis": "original_file"},
    {"algorithm": "sha256", "value": "bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000", "basis": "archived_pdfa"},
    {"algorithm": "sha256", "value": "cccc0000cccc0000cccc0000cccc0000cccc0000cccc0000cccc0000cccc0000", "basis": "normalised_text"}],
  "acquisition": {"method": "scanner_drop", "actor_role": "scanner-drop", "received_at": "2026-12-10T09:00:00Z"},
  "transforms": [
    {"step_id": "parse-ocr", "tool": {"name": "paperless-paddleocr", "version": "0.2.0"},
     "model": null, "config_fingerprint": "dddd0000dddd0000dddd0000dddd0000dddd0000dddd0000dddd0000dddd0000",
     "config": {"ocr_language": "ita+eng", "dpi": 300},
     "inputs": [{"kind": "original_file", "hash": "aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000aaaa0000"}],
     "outputs": [{"kind": "archived_pdfa", "hash": "bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000bbbb0000"},
                 {"kind": "normalised_text", "hash": "cccc0000cccc0000cccc0000cccc0000cccc0000cccc0000cccc0000cccc0000"}],
     "started_at": "2026-12-10T09:01:00Z", "finished_at": "2026-12-10T09:20:00Z", "processing_status": "complete"}],
  "parents": []
}
```

Tool and model names above are the adopted/benchmarked set from WF-03
(`flobernd/paperless-paddleocr` 0.2.0, ADOPT parser-scoped; native OCRmyPDF+Tesseract at
baseline v3.5.1); versions are illustrative pins, not a new adoption decision.

### 2.1 Processing status is not manifest state

Two vocabularies, mapped in exactly one place:

| `processing_status` (transforms, checkpoints) | WF-04 `failure_state` written beside Paperless |
|---|---|
| `running` | `pending` |
| `partial` (resumable, checkpoint valid) | `pending` |
| `partial` (not resumable, cause recorded) | `quarantined` with the stage's `reason_code` |
| `complete` | `accepted` (only when every routed stage is complete; WF-05 Route C rule) |
| `failed` | `quarantined` with a mandatory `reason_code` |

`processing_status` values (`running, partial, complete, failed`) never appear in a WF-04
manifest, and WF-04 values never appear in a transform record. The earlier draft of this
document used running/complete/failed as a "mirror" of WF-04 states; that conflation is
wrong because WF-04 has no running or complete state, and it is corrected here.

## 3. Version model: three independent axes

| Axis | Meaning | Changes when |
|---|---|---|
| Document version | `document_version_seq` per natural key, plus `version_kind`/`supersedes_content_hash` (WF-04) | New bytes accepted as a revision or rescan |
| Processing version | `processing_fingerprint` = framed digest (`processing:v1`) over the CJ-1 encoding of the ordered transform list `{tool, version, model file_sha256, config_fingerprint}` | Any tool, model or config change; re-segmentation, re-embedding, re-OCR |
| Contract version | WF-04 `contract_version` (major.minor.patch rules in the ingestion contract) | Schema/manifest semantics evolve |

Independent-change examples: (a) the same paper re-scanned at higher DPI: document version +1
(`rescan`), processing unchanged, contract unchanged, new `original_file`, possibly new
`normalised_text`. (b) Tesseract replaced by PaddleOCR on the same bytes: document version
unchanged, processing fingerprint changes, new `normalised_text` and segments; old segments
remain citable under the old processing version. (c) Contract 1.0.0 to 1.1.0 adds an optional
field: neither other axis changes; old manifests stay valid in-major (WF-04). (d) An embedder
switch (WF-06 fallback) changes the processing fingerprint only, but forces a full re-index
because the vector spaces are incompatible (WF-06 states this as a fact of the selection).

## 4. Checkpoint and cache

### 4.1 Checkpoint record

`{checkpoint_id, natural_key, document_version_seq, input_hash{value,basis},
processing_fingerprint, stage, unit_kind (page|window), completed[{unit_index, output_hash}],
expected_units, processing_status (running|partial|complete|failed), updated_at,
worker_profile, errors[]}`. Written atomically (temp file + rename) after each unit's output
artifact is committed and hashed; `checkpoint_id` is the cache key of the run (section 4.2). A
run is a sequence of independent units over one input hash and one processing fingerprint.
`processing_status` here is the section 2.1 vocabulary; the manifest state follows from it by
that mapping and is never stored in the checkpoint.

Resume semantics:

- 300-page bundle: unit = page. After each page, commit page text/blocks plus hash and append
  to the checkpoint. Resume skips units whose stored output hash matches the checkpoint and
  redoes the missing/mismatched tail only. The parser page count (baseline `models.py:295`)
  cross-checks `expected_units`.
- 2-hour video: unit = fixed ASR window (PROPOSED default 60 s; the overlap is configuration
  and therefore inside the config fingerprint, so window boundaries are reproducible). Resume
  skips verified windows; assembly orders by window start; a short final window is flagged,
  not silently dropped.
- Profile A one-heavy-worker schedule (WF-06): checkpoints must survive a worker unload or
  kill between phases; resume is queued, never concurrent with a second heavy worker.

Partial-run detection on resume: `processing_status != complete`; gaps in `completed` unit
indexes; output hash not equal to the checkpoint hash; `expected_units` not equal to the
parser page count or computed window count; stale `updated_at` with `processing_status =
running` (crashed worker). Any mismatch on a completed unit invalidates that unit and all
later units of that stage (PROPOSED); earlier verified units are kept.

### 4.2 Cache key

`cache_key` per section 1.2 (`cache:v1` over CJ-1). Identical key means a reusable artifact;
any input, tool, model or config change is a miss by construction. Page/window units key
per-unit output (input = page-image or window hash), enabling rescan reuse of unchanged pages.

### 4.3 Invalidation matrix (stage-scoped)

R = recompute, K = keep, C = recompute only the stage(s) that consumed the change. The
tool/model/config rows are **stage-scoped**, which the bare `C` cells can obscure: an embedder
model change recomputes embeddings only; an OCR tool change recomputes normalised text onward
within its own pipeline. Columns: normalised text (NT), segments+locators, embeddings,
metadata fields, transcript, archive PDF/A, citations.

| Change | NT | Segments | Embeddings | Metadata | Transcript | Archive | Citations |
|---|---|---|---|---|---|---|---|
| Input bytes change | R | R | R | R | R (media) | R | R (new document version) |
| Tool version change | C | C | C | C | C | C | C |
| Model change | C | C | C | C | C | C | C |
| Config change | C | C | C | C | C | C | C |
| Contract major change | R | R | R | R | R | R | R (re-resolve) |
| Contract minor/patch | K | K | K | K | K | K | K |

Citations are never edited in place: they resolve `(segment_id, processing_fingerprint)`; a
recompute mints a new processing version and old citations stay resolvable (PROPOSED).
Contract minor adds optional fields only (WF-04), so nothing recomputes; a major changes
semantics (WF-04) and invalidates everything downstream by rule.

Retention (PROPOSED): checkpoint blobs (partial outputs) are deleted once the run completes
and the downstream commit is verified; the checkpoint summary (hashes, counts, fingerprint)
is retained inside the provenance record permanently. Incomplete checkpoints are retained
30 days, then deletable only if no accepted manifest references them. Completed cache
artifacts follow corpus retention; checkpoints themselves are never archival evidence.

## 5. Worked examples (synthetic)

| Case | Hash/lineage outcome |
|---|---|
| Emailed PDF (born-digital) | `original_file` = received bytes (equals the Paperless `checksum` if consumed unmodified). `archived_pdfa`: none, never fabricated - Paperless `auto` mode produces no archive for born-digital documents (baseline, `configuration.md:959ff`). NT-1 text from the embedded text. Transport changes that alter bytes are a new `original_file` hash, classified per WF-04 |
| Scanned bundle (300 pp) | `original_file` (bundle bytes) differs from `archived_pdfa` (flobernd/OCRmyPDF output, WF-03 adopted parser) differs from `normalised_text`. Per-page units checkpointed; segments carry page+bbox locators from backend parser normalisation (`parser-adapter.js`), while Paperless stores only whole-document `content` |
| Video with ASR (2 h) | `original_file` = media bytes (`source_kind: video`, WF-04 example reused). Extracted audio is a provenance-local derivative hash. `transcript_text` by wording, `transcript_timed` by timing (CJ-1, section 1.2); segments keyed by time range. Re-running ASR with the same model/config and windows hits the cache per window; a model change is a new processing version and the timed hash changes even if the words are identical |
| Re-issued document (revision) | Same natural key, new `original_file`, `version_kind: revision`, `supersedes_content_hash` = prior hash, `document_version_seq` +1, `parents` point to the prior version. The prior version is retained and marked superseded; citations to it keep resolving under its processing version |
| Re-scan of the same paper (rescan) | Same natural key, different bytes (scanner settings) gives a new `original_file` with `version_kind: rescan` and `supersedes_content_hash` set. The NT-1 hash may coincidentally match if the OCR output is identical after canonicalisation; that does not merge versions - byte lineage stays distinct and the current pointer moves only after validation (PROPOSED). Without `version_kind`: quarantine (WF-04) |

## NOT VERIFIED / NOT RUN

**NOT RUN:** any implementation, any comparison against the existing backend framing
(`ingest-directory.js` exact byte framing was not re-read in this worktree; baseline claims
come from the WF-02 audit), Paperless consumption, OCR/ASR execution, cache behaviour.
**NOT VERIFIED:** that current backend segment ids equal the PROPOSED `segment:v1` framing -
if they differ, adoption is a processing-version change under section 3 requiring a migration
note, not a document-version change. MinerU/Chandra remain benchmark-only (licence register)
and vLLM unusable on Profiles A/B (WF-06); nothing here assumes them in production paths.
The NT-1 Unicode 16.0 pin is PROPOSED text; conformance of any implementation is NOT RUN.
