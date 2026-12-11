# Media Distillation integration specification

**Status:** Specification (WF-10, issue #73). The implementation stays in
`media-distillation-toolkit`; this document is the contract it publishes against (WF-01).
**Evidence:** toolkit audit is static reading of the clone at `7d62ee3` (tests counted, **NOT
RUN** in this pass); candidate licences/releases verified via `gh api` and Hugging Face cards
on 2026-12-10; all throughput/RSS figures are PUBLISHED or ESTIMATE. This document corrects
the Phase 1 audit: the toolkit now also contains `subtitles.py`, `reconcile.py` and
`ytptube.py` with 30 test methods, not only `validate_manifest` and `render_transcript`.

## 1. The contract is WF-04, unchanged

**Media uses the WF-04 ingestion contract exactly as-is. There is no second media contract.**
The valid example in `schemas/examples/valid-video-source.json` is normative for shape:
`source_kind: "video"`, `content_hash.basis: "original_file"` over the exact media bytes,
`storage_roles` as roles (never paths), `idempotency.natural_key` by the WF-07 `|`-joined
rule, `provenance_ref` pointing at a WF-07 record, `failure_state` from WF-04's enum.

The toolkit's playlist manifest (`media_distill/manifest.py`) is **internal queue state, not
a contract artifact**. At ingest, the toolkit emits **one WF-04 manifest per video**, linked
by `provenance_ref` to the queue record, and the queue manifest itself is hashed as a
transform input so its state stays auditable. Mapping:

| Toolkit queue field (as implemented) | WF-04 manifest destination |
|---|---|
| `source_url`, `videos[].url` | Evidence for `source.external_id` derivation; the canonical video id (platform id where the queue knows it, else the canonical URL) becomes `source.external_id`, `source.system` is the acquisition lane (e.g. `media-drop`, `ytptube-queue`), `source.original_filename` is the downloaded file name assigned at acquisition |
| `videos[].id` | Queue-local key only (unique per playlist, `manifest.py:63-69`). Never the natural key |
| `videos[].title` | Provenance metadata; never identity |
| `origin` (`declared`/`adopted`, `manifest.py:18,27-28`) | `acquisition.method` vocabulary in the provenance record (WF-07), not a manifest field |
| `videos[].artifact_path`, `artifact_bytes`, `artifact_completed_at` | Beside-contract queue state. `artifact_path` is a host path and therefore **must not** enter a WF-04 manifest; storage is expressed only as `storage_roles.*`. `artifact_bytes` is a size hint, never a digest |
| `queue_status`, `queue_attempts`, `queue_error`, `stale`, `unverified` | Toolkit queue vocabulary. Mapped to WF-04 `failure_state` only at ingest boundaries via WF-07 section 2.1's mapping; never copied verbatim (e.g. toolkit `unverified` means "absent from YTPTube", which is **not** WF-04 anything) |
| (absent) `content_hash`, `contract_version`, `tenant_boundary_class`, `source_kind`, `provenance_ref`, `failure_state` | Absent today (gap table, section 6); ingest must add them. The toolkit manifest as-is **fails WF-04 outright**, and a WF-04 manifest fails the toolkit validator (no `source_url`/`videos`) |

## 2. Manifest and transcript as implemented today

Audit of `/root/git/personale/media-distillation-toolkit` @ `7d62ee3`, static reading.

**Manifest (`media_distill/manifest.py`).** Root must be a Mapping (`:44-45`); `source_url`
required (string, no whitespace, scheme http/https, non-empty netloc, `:7-11,47-49`);
`videos` required non-empty array (`:51-54`). Per video: `id` (non-empty after strip, unique
by exact string match, `:63-69`), `title` (non-empty after strip, `:71-72`), `url` (same URL
rule, `:73-74`). Optional **per-video** fields (`:17-37`): `origin` (string; only
`declared`/`adopted` when a string), `queue_item_id`, `queue_status`, `queue_error`,
`artifact_path`, `artifact_completed_at` (strings when present, empty allowed),
`queue_attempts`, `artifact_bytes` (non-negative int, bool rejected), `stale`, `unverified`
(bool). Unknown fields at every level are **accepted** - there is no closed-schema check, and
`reconcile.py` preserves foreign fields such as `transcript_path`/`retention`. That openness
conflicts with WF-04's `additionalProperties: false` and is a gap, not a feature to keep.

**Transcript (`media_distill/transcript.py`).** Input is a bare segment array or an object
with a `segments` array (`:6-11`); other root keys are ignored. Per segment, only `text`
(required string, empty allowed, `:18-22`) is type-checked. The timestamp is `timestamp` if
present else `start`, interpolated **verbatim** (`:24-28`): any type, unit or precision passes,
examples use strings like `"00:00:03"`, and there is no `end`, duration, confidence or word
timing in the render path. A missing/`null` speaker is omitted; a non-string non-null speaker
raises; otherwise it renders as `**speaker:** `, and an empty speaker string renders a bare
`**:** ` (`:29-33`). Output is `# Transcript` plus one `- [label] **speaker:** text` line per
segment, LF-joined with a single trailing LF (`:16,34-36`); nothing is merged, wrapped,
renumbered or dropped.

**Subtitle producer (`media_distill/subtitles.py`).** Emits only
`{"start": "HH:MM:SS", "text": ...}` (`:96,102`). It captures only the start group of
`HH:MM:SS.mmm`, discarding end time and milliseconds, so precision is whole seconds
(`:6-8,63-66`); `MM:SS.mmm` without hours is rejected (`:9-10`). All markup tags are stripped,
including `<v Speaker>` voice tags, so speaker labels are lost, not extracted (`:80`); whitespace
is collapsed (`:78-82`); a space-only line does not end a cue but a truly empty line does
(`:70-76`); empty payloads are skipped (`:84-85`); rolling auto-caption repetition is
deduplicated **at parse time** (`:87-94`); no cues at all raises `ValueError` (`:99-100`).

**CLI (`media_distill/cli.py`, `pyproject.toml:15-16`).** `validate MANIFEST` prints
`valid:`/`invalid:` per error (`:86-93`); `render TRANSCRIPT --output PATH` (`:95-97`);
`subtitles INPUT --output PATH` reads UTF-8-SIG and writes sorted-key JSON (`:55-60`);
`enqueue URL...` POSTs to YTPTube (`:62-64`); `reconcile MANIFEST [--output]` validates first
then writes back in place by default (`:66-83`). Exit codes: 0 success, 1 on validation
failure and on caught `OSError`/`ValueError`/`YTPTubeError` (`:75,91,98-100`), 2 for argparse
usage errors. No `--version`, no dry-run, no stdin.

**Tests (30 methods, counted, NOT RUN in this pass).** `test_toolkit.py` (4): valid manifest,
duplicate id + bad URLs, render preserves timestamp/speaker/missing timestamp without inventing
one, module CLI validate+render. `test_subtitles.py` (8): WebVTT/SRT shapes, tag stripping,
rolling dedup, round trip, error cues, placeholder continuation. `test_ytptube.py` (18): fake
loopback HTTP server covering submit shape, history/pagination, queue actions, malformed
responses, API-key non-leakage, reconcile adopt/update/fail/absent/idempotence, CLI end-to-end.
Not covered: any WF-04/WF-07 behaviour, render edge cases (non-string timestamp, empty
speaker), several CLI failure exit codes, unknown-field acceptance, `MM:SS` rejection, and any
real YTPTube/ASR integration.

## 3. ASR: provisional default, fallback, and the adoption gate

Nothing here is measured; figures are PUBLISHED/ESTIMATE/NOT VERIFIED. Profiles are from
[hardware profiles](hardware-profiles.md): A = 6 GB WSL2 cap, single-channel 25.6 GB/s;
B = contended host, no guest GPU, batch/off-peak only.

| Candidate (latest, gh-verified 2026-12-10) | Code licence | Weights licence (separate) | Diarization / alignment | Italian | Fit |
|---|---|---|---|---|---|
| ggml-org/whisper.cpp v1.9.6 (2026-11-23) | MIT (PASS) | Per checkpoint on the HF card: large-v3 `apache-2.0`, large-v3-turbo `mit`, ungated. The register row stays NOT VERIFIED until one checkpoint and its file SHA are pinned | tinydiarize experimental speaker segmentation; DTW word timestamps built-in; no pyannote | Yes (multilingual, `it` tags PASS) | Small/base quantized: ESTIMATE viable on A as the one heavy worker in serialized 60 s windows. Large-v3-class loads: NOT VERIFIED within A's 6 GB |
| SYSTRAN/faster-whisper v1.2.1 | MIT (PASS) | CTranslate2 conversions of the same Whisper checkpoints | No diarization (external pyannote needed); word timestamps; built-in Silero VAD filter | Yes (Whisper checkpoints) | **Verified stale: latest release 2025-10-31, no release since.** Vendor README figures mix hardware (int8 batch-8 GPU about 4500 MB; fp32 CPU about 4230 MB), which weakens both as Profile A evidence. Maintenance risk is the deciding factor |
| m-bain/whisperX v3.8.6 (2026-05-25) | BSD-2-Clause (PASS) | Weights/alignment models NOT VERIFIED (register). Diarization uses gated pyannote weights: BENCHMARK-ONLY (register) | Phoneme forced alignment + word timestamps; diarization via pyannote | Transcription yes; per-language alignment coverage NOT VERIFIED | ESTIMATE worst fit for A (PyTorch stack + alignment + diarization against 6 GB single-channel). Its diarization path cannot enter production while the gated-weights verdict stands |
| Parakeet TDT 0.6B v3 via mudler/parakeet.cpp v0.6.1 (2026-10-07) | MIT (runner, PASS); alternative achetronic/parakeet Apache-2.0 ONNX runner, verified | `nvidia/parakeet-tdt-0.6b-v3`: **CC-BY-4.0, ungated** (HF card PASS; `it` among 25 language tags, PUBLISHED). Non-OSI, so register stance (b) makes it BENCHMARK-ONLY until a clause review. Bundle/derivative component licences NOT VERIFIED | Runner ships VAD + diarization (bundle components; pin each file's licence + SHA); TDT segment timestamps; word-level alignment NOT VERIFIED | Yes (v3 multilingual card) | ESTIMATE best fit by size: 0.6B params is about 0.4 GB Q4 / 0.7 GB Q8 *weights* - but weights are not RSS, and peak RSS is NOT VERIFIED. CPU-first ggml fits the one-worker envelope on paper only |

**Provisional default (PROPOSED, to be confirmed or replaced by the gate below):**
whisper.cpp with a pinned large-v3-turbo checkpoint (card licence `mit`, file SHA pinned per
WF-06 rules), quantized, CPU, serialized in fixed 60 s windows (section 4), as the single heavy
worker. Rationale: MIT code, per-checkpoint weights licence on the card, no gated dependency,
word timestamps built in, and maintenance is current (release 2026-11-23). **Fallback:** if the
gate fails on RSS or Italian quality, fall to a smaller pinned Whisper checkpoint on the same
runner; Parakeet enters only after its CC-BY-4.0 clause review and per-file pins, benchmarked
against the same gate. faster-whisper is not a fallback while its release train is stopped
(2025-10-31), and WhisperX diarization stays out of production until the pyannote gated-weights
row is resolved.

**Adoption gate (PROPOSED thresholds, measured in WF-16 on synthetic Italian speech, never real
recordings):** Italian WER <= 0.15 on the synthetic set; peak RSS <= 2.0 GB inside Profile A's
serialized one-worker envelope (measured, not inferred from parameter count); real-time factor
recorded as a baseline on the first run (no honest threshold exists before measurement); word
timestamps present for >= 99% of words; schema-valid CJ-1 output (section 5) for 100% of
windows. A candidate failing any threshold is BENCHMARK-ONLY until it passes.

**Captions precedence (PROPOSED), with rationale:** authored / platform-human same-language
captions first, then local ASR, then platform-auto, then translated/forced-narrative (never a
wording source). Local ASR ranks above platform-auto because platform-auto captions are
typically rolling, unpunctuated and speaker-less (the toolkit's own parser has to deduplicate
their repetition), while a local ASR run is reproducible from a pinned checkpoint. Divergence
check for that branch: where both local ASR and platform-auto exist, compare them on a sample
window (first window plus one mid-file window) by normalised text similarity; if they diverge
beyond a PROPOSED threshold, quarantine for human review (`captions_diverge`) instead of
picking silently. Sources are never merged per segment into one digest; a source switch is a
new processing version (WF-07 section 3). Every transcript record carries `captions_origin` in
provenance: `authored, platform_human, platform_auto, asr, forced_narrative, translated`.

## 4. Windows: fixed boundaries, VAD is a sub-cut inside them

WF-07 fixes ASR checkpoint windows at a PROPOSED default of 60 s with the overlap inside the
config fingerprint. That is normative here, and it resolves an apparent contradiction with
using VAD to "cut windows at silence":

- **Window boundaries are fixed arithmetic**: `[0,60s), [60s,120s), …` from media start,
  independent of content. `expected_units = ceil(duration / window_ms)` therefore never
  depends on VAD, and resume/checkpoint arithmetic stays identical to WF-07.
- **VAD is a deterministic sub-cut *inside* each fixed window.** Within a window, Silero VAD
  (MIT code; weights NOT VERIFIED per the register) marks speech/non-speech subranges. Those
  subranges decide only spend: non-speech subranges skip ASR/OCR work inside that window, and
  are recorded in the transform output. They never move a window boundary, never create a unit,
  and never change `expected_units`.
- All VAD parameters (threshold, min-speech, padding) live in the stage `config_fingerprint`
  (WF-07 CJ-1), so a VAD change is a processing-version change, not a silent behaviour change.
- One VAD per path: whisper.cpp's built-in VAD and a Silero pass are not both run on the same
  audio. The chosen one is named in the config.

Frame extraction follows WF-07 units rather than ASR windows: PySceneDetect (BSD-3-Clause,
v0.7.4) marks shot boundaries; FFmpeg (no register row - licence/build flags NOT VERIFIED,
follow-up) extracts frames deterministically at shot boundaries plus a low fps floor. Frame
bytes are hashed as provenance-local `media_derivative` (WF-07 section 1) with PTS recorded.
Dedup policy (PROPOSED, all parameters in the config fingerprint): keep a frame iff shot-change
score > threshold **and** perceptual-hash distance from the last kept frame > T **and** at
least 2 s since the last kept frame **and** under 10 kept frames/minute. If a kept frame's OCR
NT-1 text hash equals the previous kept frame's, drop the text block but keep the frame
reference in provenance. `unit_kind: frame` (WF-07 today allows `page|window`) requires an
explicit WF-07 amendment, recorded here as an open follow-up rather than assumed.

OCR over slides/frames reuses WF-05 exactly once per kept frame: RapidOCR ONNX (WF-05
fallback/benchmark; Apache-2.0 code, weights NOT VERIFIED) or PaddleOCR classic, with a
Tesseract TSV probe for confidence per WF-05 L2 (PROPOSED). Output lands as provenance-local
blocks `{frame_hash, t_ms, bbox, text, confidence}` beside Paperless - never as Paperless
`content`, and never a second Paperless OCR writer (the Paperless-side writer selected under
the WF-16 gates - Tesseract baseline until flobernd's gates pass, per the plugin matrix
supersession note - remains the only one, WF-03/WF-05).

## 5. Captions to CJ-1, and timestamp citations

Target (WF-07 section 1.2): `transcript_timed` is LF-joined CJ-1 records with exactly
`{start_ms, end_ms, speaker, text}`, integer milliseconds, NT-1 text, floats forbidden.
Today's parser cannot produce that (`subtitles.py` emits whole-second `start` strings, drops
`end` and milliseconds, destroys `<v Speaker>` labels, and mutates text by deduplicating
rolling captions at parse time). Converter requirements (PROPOSED unless they restate CJ-1):

- Preserve millisecond precision: parse `HH:MM:SS.mmm` and `MM:SS.mmm`, and ASS centiseconds
  (x10, exact), into integer `start_ms`/`end_ms`. Never float seconds. Keep gaps and overlaps
  as-is; out-of-order cues quarantine.
- Preserve cue `end` (currently dropped); CJ-1 requires it.
- Speaker: WebVTT `<v Name>` becomes `speaker` with the tag removed from text only. SRT has no
  speaker markup, so `speaker: null` - a `NAME:` prefix heuristic is rejected because it
  invents data. ASS override tags are styling, not speakers.
- Styling loss is intentional for the digest: `<b>/<i>/<c.class>`, ASS override tags, positions
  and colours are stripped from `text`, while the raw caption file is hashed as a transform
  input so the loss is auditable. Cue settings, identifiers and `Language` go to transform
  metadata, not into CJ-1.
- Rolling-caption deduplication is a **semantic transform stage**, not parsing: it runs only as
  a named stage inside the config fingerprint, with raw cues retained. Silent parse-time
  mutation breaks reproducibility of `transcript_text` (WF-07 wording hash).
- `render_transcript` must consume `start_ms`/`end_ms`; today it accepts opaque
  `timestamp`/`start` strings verbatim (`transcript.py:25-28`), which cannot feed a citation.

**Timestamp citation.** Identity and location stay separate, as in WF-07 for documents: for
media, the *locator* is a time range, but segment *identity* is a digest, never the times
themselves. Definitions (PROPOSED, extending WF-07's grammar rather than contradicting it):

- `transcript_timed_hash` is the **framed** digest `transcript_timed:v1` of WF-07 section 1.2
  (labelled framing over the LF-joined CJ-1 records), stored as 64 lowercase hex.
- `segment_id` for a media segment is `SHA256("segment_media:v1" || 0x00 ||
  transcript_timed_hash_raw(32 bytes) || 0x00 || start_ms_decimal || 0x00 || end_ms_decimal ||
  0x00 || nt1_segment_bytes)`, following WF-07's segment grammar with the two decimal offsets
  replaced by integer milliseconds. Times alone are not identity: the same times over
  different words are a different segment.
- `cross_window` is a derived boolean, present in every citation:
  `end_ms > (window_index + 1) * window_ms`. A segment crossing a fixed 60 s boundary keeps
  its own times and is flagged, never split at the boundary.
- `window_index = floor(start_ms / window_ms)`; `window_ms` comes from the processing
  fingerprint's config (PROPOSED default 60000).

Citation record (keys sorted, per CJ-1):

```json
{
  "cross_window": false,
  "end_ms": 1235800,
  "kind": "transcript",
  "natural_key": "personal|media-drop|clip-0001",
  "processing_fingerprint": "<64 hex>",
  "segment_id": "<64 hex segment_media:v1 digest>",
  "start_ms": 1234500,
  "transcript_timed_hash": "<64 hex transcript_timed:v1 digest>",
  "window_index": 20
}
```

Human form (synthetic): `media:<external_id>@00:20:34.500-00:20:35.800`. If `external_id`
contains `@` or `:`, it is percent-encoded in the human form so the locator stays unambiguous.
Resolution: processing fingerprint -> timed-transcript version -> segment by `segment_id` ->
seek offset `start_ms`. Frame citations reuse the shape with `kind: "frame"` plus `t_ms` and
the frame hash. Citations are never edited in place across processing versions (WF-07
section 4.3).

## 6. Authorized acquisition gate (no download without it)

Today there is no gate: `validate_manifest` checks only URL shape (`manifest.py:47-49,73-74`)
plus an optional `origin: declared|adopted` (`:27-28`), and `YTPTubeClient.submit` posts URLs
with no rights check (`ytptube.py:105`). yt-dlp is Unlicense (register PASS) - that licences
the *tool*, never the *content*, and nothing here proposes circumventing paywalls, logins or
DRM.

PROPOSED hard rule: **no enqueue or download unless a complete gate record exists beside the
manifest and validates before `submit`:**

| Field | Rule |
|---|---|
| `source_url` | Canonical URL being acquired |
| `rights_basis` | Enum, required: `own_or_controlled`, `uploader_written_consent`, `creative_commons`, `public_domain`. Absent or any other value means deny |
| `rights_evidence_ref` | Opaque pointer to the evidence; no personal data inline |
| `platform_terms_status` | Enum, required: `compatible`, `incompatible`, `unknown`. `incompatible` means deny. `unknown` means deny **unless** `rights_basis` is `own_or_controlled` and the source is the operator's own channel - recorded as an explicit exception, never a default |
| `consent_recorded_at` | RFC 3339 timestamp of the gate decision |
| `actor_role` | Role or tool only, never a personal identifier (WF-07 `acquisition`) |
| `intended_use` | Enum: `private`, `internal`, `publication` |
| `licence_id` | Required when `rights_basis` is `creative_commons` |
| `expires_at` | Nullable RFC 3339. **Expired means deny**: on or after `expires_at` the gate is invalid, acquisition quarantines as `rights_expired`, and re-acquisition requires a fresh human gate decision. There is no grace period and no silent renewal |

"A public URL" is not a rights basis. Uploader consent does not cure platform terms that
prohibit downloading, which is why `platform_terms_status` is a separate required field rather
than prose. The toolkit stores and validates the gate record (manifest-side) and copies it
into the provenance `acquisition` transform (WF-07); it never infers permission.

## 7. Gap table: toolkit today versus WF-04/WF-07

| Requirement | Status | Evidence |
|---|---|---|
| `contract_version`, `tenant_boundary_class`, `source_kind` | absent | No such fields checked in `manifest.py` |
| `source.*` (system/external_id/original_filename/mime_type/size_bytes) | absent | Closest analogues are URLs (`manifest.py:47-49,73-74`), which are evidence, not WF-04 source fields |
| `content_hash` SHA-256 with basis | absent, conflicting analogue | The only hash in the package is a SHA-1 truncated to 16 hex for adopted-record ids (`reconcile.py:49`) - not a content hash, and SHA-1 is not the WF-04 algorithm |
| `storage_roles.*` | absent, conflicting | `artifact_path` stores a filesystem path (`manifest.py:22`) |
| `idempotency.*` (natural key, duplicate policy, version_kind, supersedes) | absent | Uniqueness is per-playlist `videos[].id` only (`manifest.py:63-69`); `stale`/`unverified` are YTPTube freshness flags, not lineage |
| `provenance_ref`, `failure_state` | absent | `queue_status`/`queue_error` are a different vocabulary (`manifest.py:17-37`) |
| `received_at` | absent | `artifact_completed_at` is an unvalidated string (`manifest.py:23`) |
| Closed schema | conflicting | Unknown keys accepted at every level (`manifest.py:41-77`) |
| NT-1 canonical text | absent | Subtitle handling (`subtitles.py:78-82`) is whitespace/tag stripping only: no NFC/Unicode-16 pin, no control/Zs rules |
| CJ-1 timed transcript digest | absent, conflicting inputs | Whole-second strings, `end` dropped (`subtitles.py:63-66`); ASR float seconds pass through the renderer verbatim (`transcript.py:25-28`) |
| Provenance record, fingerprints | absent | No provenance structure anywhere in `media_distill/` |
| Checkpoints, cache, resume | absent | No window/unit/resume code anywhere in the package |
| ASR, frame extraction, OCR | absent (documented recipes only) | `docs/asr-backends.md` and `docs/quickstart-asr.md` describe external tools; `pyproject.toml` declares `dependencies = []` |

Docs-versus-code, plainly: the README's eight-stage "intended staged pipeline" has code behind
only its edges - manual manifest validation, subtitle conversion, rendering, and the
YTPTube queue lane. Official-metadata fetch, caption preference logic, ffmpeg+Whisper,
provider adapters, hash provenance, content-hash caching, checkpoints and human-verification
marking are not implemented (`unverified` in code means "absent from YTPTube", a different
meaning). The README's own summary is accurate about this; the `pyproject.toml` description
"provenance-first" currently has no provenance code behind it.

## NOT VERIFIED / NOT RUN

- **NOT RUN:** the 30 tests, any CLI command, YTPTube, ASR, OCR, frame extraction, or download.
  All audit claims are static reading; all performance figures are PUBLISHED or ESTIMATE.
- **NOT VERIFIED:** Italian WER for every candidate; whisper.cpp and Parakeet peak RSS on
  Profile A (parameter counts are not RSS); Parakeet bundle-component and Phonon licences;
  WhisperX Italian alignment coverage; pyannote gated terms; the FFmpeg licence row; RapidOCR/
  PaddleOCR weights for frame OCR; Silero VAD weights licence; every PROPOSED threshold (60 s
  windows, dedup parameters, captions-divergence, gate WER/RSS limits) until the WF-16
  benchmark measures it. `deploy/`, `odd/`, `data/`, `agents/gga-pi/` and
  `docs/ytptube-fetch-lane.md` in the toolkit clone were listed but not read in this pass.
- Open follow-ups recorded here, not decided: the WF-07 `unit_kind: frame` amendment; an
  FFmpeg register row; per-checkpoint pins (licence + file SHA) for the provisional-default
  Whisper checkpoint and for any Parakeet component.

## 8. WF-10 adoption gate evidence (#102, 2026-12-11)

Implemented in `darkrei08/media-distillation-toolkit` PR #13 (commit `f542378`, on `dev`
after merge): WF-04 manifest emission/validation, fail-closed rights gate, CJ-1 timed
transcript ingestion, timestamp citations, crash-safe checkpoints/resume, and
provenance-local frame-OCR blocks. Toolkit-side gate record:
`docs/asr-gate-evidence.md` in that repository.

Measured evidence (synthetic fixtures only, stdlib only):

- `python3 -m unittest discover tests` -> `Ran 50 tests ... OK`, including contract
  conformance for citations resolving to media segments, frame-OCR blocks staying
  provenance-local, and checkpoint/resume equality on interrupted runs.
- GGA pre-commit review on the implementation commit: **PASSED**.

Gate decision: the WF-10 adoption gate evidence is recorded; the ASR default remains
**PROVISIONAL and is not promoted**. Promotion still requires the RSS/WER measurement
in section 7 (`NOT VERIFIED` items above stay open). No production state was touched;
rollback is reverting toolkit PR #13.
