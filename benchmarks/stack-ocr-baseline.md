# #91 native Tesseract baseline inside the Paperless stack

Date: 2026-12-10 (Europe/Rome). Run window: boot start 20:53:34+01:00,
ingestion start 20:55:03+01:00, all-content 20:56:34+01:00 (UTC recorded
by the orchestration script: 19:53:34Z / 19:55:03Z / 19:56:34Z).

Figure class: **stack-measured** (this run). This is the Paperless-stack
OCR path (Paperless consumer -> OCRmyPDF/Tesseract), not the direct
tesseract CLI figures of #88 (`measured-direct-cli`). The two classes are
labelled separately below and must not be conflated.

## Stack and method

- Disposable stack in `/tmp/paperless-smoke`, Compose project
  `paperless-smoke`, from `stacks/paperless/compose.yaml` +
  `compose.profile-a.yaml`, loopback port 18081 (`PAPERLESS_URL=
  http://localhost:18081`), generated secrets (never printed), synthetic
  fixtures only.
- Image digests (short): webserver
  `ghcr.io/paperless-ngx/paperless-ngx:3.5.1@sha256:8508853b...306b9`;
  db `postgres:16-alpine@sha256:a0aa83bb...6ffbf`; broker
  `redis:7-alpine@sha256:7f7d30b7...87fbe` (all cached on this host,
  RepoDigests matched the pins).
- Rendered config confirmed before boot: `PAPERLESS_OCR_LANGUAGE:
  ita+eng`, `PAPERLESS_OCR_MODE: auto` (the `.env.example` defaults).
- Boot to all-three-healthy: 71.8 s. Login page HTTP 200 via
  `localhost`; `createsuperuser` exit 0; token API HTTP 200.
- Idle `docker stats` (3 samples) recorded before ingestion.
- All 8 scanned fixtures from `benchmarks/corpus/scanned.manifest.json`
  copied into `consume/` at once (file names identify variant/lang).
- API polled every ~15 s (bounded 12 min; finished in 7 polls) counting
  documents with non-empty `content`; first-content times below are
  poll-resolution (~15 s) approximations, not per-file consumer timings.
- `docker stats --no-stream` sampled in a background loop every ~30 s
  during ingestion (snapshots at 32.1 s and 64.2 s, plus a final
  snapshot at 90.9 s; n=3 snapshots). Peak figures are the peak across
  those samples, not a continuous cgroup peak.
- Afterwards each document was fetched via the API and matched to its
  fixture by `original_file_name`. CER/WER were computed by importing
  `cer`/`wer` from `benchmarks/run_benchmark.py` (identical whitespace
  normalization to the #88 harness).
- Sample sizes: 8 fixtures total - 6 image-only PDFs
  (clean/rotated180/low_contrast x it/en, n=1 per cell) + 2 clean PNGs
  (it/en, n=1 per cell). Every aggregate below is therefore n=1 except
  the combined clean rows (PDF+PNG, n=2).

## Per-fixture results (stack-measured)

`content_len` is the raw API `content` length; `expected_len` is the
whitespace-normalized `expected_text` length from the manifest.

| Fixture | Variant | Lang | Format | CER | WER | content_len | expected_len |
|---|---|---|---|---|---|---|---|
| scan-it-clean-1 | clean | it | pdf | 0.029586 | 0.160000 | 343 | 338 |
| scan-it-rotated180-2 | rotated180 | it | pdf | 0.936170 | 1.100000 | 338 | 329 |
| scan-it-low_contrast-3 | low_contrast | it | pdf | 0.033898 | 0.220000 | 356 | 354 |
| scan-en-clean-1 | clean | en | pdf | 0.019553 | 0.148936 | 363 | 358 |
| scan-en-rotated180-2 | rotated180 | en | pdf | 0.927928 | 1.085106 | 341 | 333 |
| scan-en-low_contrast-3 | low_contrast | en | pdf | 0.021798 | 0.148936 | 371 | 367 |
| scan-it-clean-4 | clean | it | png | 0.024024 | 0.160000 | 337 | 333 |
| scan-en-clean-4 | clean | en | png | 0.017804 | 0.127660 | 340 | 337 |

Rotated180 outcome, stated plainly: **auto-rotate did not rescue the
rotated fixtures.** Both produced non-empty content, but CER is ~0.93
(it 0.936170, en 0.927928; WER > 1). The webserver log tail shows the
OCRmyPDF class `page is facing down/up, confidence ... - confidence too
low to rotate` / `no change` for the affected tasks: OCRmyPDF declined
to rotate, so the text was OCRed upside-down.

## Aggregates per variant/language (stack-measured)

Combined variant x language (clean = PDF + PNG):

| Variant | Lang | n | mean CER | mean WER |
|---|---|---|---|---|
| clean | it | 2 | 0.026805 | 0.160000 |
| rotated180 | it | 1 | 0.936170 | 1.100000 |
| low_contrast | it | 1 | 0.033898 | 0.220000 |
| clean | en | 2 | 0.018679 | 0.138298 |
| rotated180 | en | 1 | 0.927928 | 1.085106 |
| low_contrast | en | 1 | 0.021798 | 0.148936 |

Clean split by format (PNG rows kept separate):

| Variant | Lang | Format | n | mean CER | mean WER |
|---|---|---|---|---|---|
| clean | it | pdf | 1 | 0.029586 | 0.160000 |
| clean | it | png | 1 | 0.024024 | 0.160000 |
| clean | en | pdf | 1 | 0.019553 | 0.148936 |
| clean | en | png | 1 | 0.017804 | 0.127660 |
| rotated180 | it | pdf | 1 | 0.936170 | 1.100000 |
| rotated180 | en | pdf | 1 | 0.927928 | 1.085106 |
| low_contrast | it | pdf | 1 | 0.033898 | 0.220000 |
| low_contrast | en | pdf | 1 | 0.021798 | 0.148936 |

## Resources (stack-measured, sampled)

Idle = before ingestion (3 samples, values identical across samples
except broker CPU/mem jitter). Peak = max across the 3 ingestion
snapshots (32.1 s, 64.2 s, 90.9 s after copy).

| Container | Idle mem | Idle CPU | Peak mem (sampled) | Peak CPU (sampled) |
|---|---|---|---|---|
| paperless-webserver | 574.3 MiB / 3 GiB | 0.09-0.21% | 609.7 MiB / 3 GiB (at 64.2 s) | 95.76% (at 64.2 s) |
| paperless-db | 31.54 MiB / 1 GiB | 0.02% | 36.72 MiB / 1 GiB | 8.38% |
| paperless-broker | 3.8-4.0 MiB / 256 MiB | 0.39-0.47% | 4.621 MiB / 256 MiB | 1.20% |

The webserver peak is dominated by its idle Django footprint
(574.3 MiB idle vs 609.7 MiB sampled peak); with ~30 s sampling on a
90.9 s ingestion this is a sampled bound, not a true instantaneous peak
of the OCR worker subprocess.

## Wall times and throughput

- Ingestion start (all 8 fixtures copied) to 8/8 documents with
  non-empty content: **90.8 s** (poll times: 0 docs at 0.0 s, 1 at
  15.1 s, 3 at 30.2 s, 4 at 45.3 s, 5 at 60.4 s, 7 at 75.5 s, 8 at
  90.8 s).
- First-content order (poll snapshots): scan-it-low_contrast-3.pdf
  (15.1 s); scan-it-clean-1.pdf and scan-it-rotated180-2.pdf (30.2 s);
  scan-en-clean-1.pdf (45.3 s); scan-en-rotated180-2.pdf (60.4 s);
  scan-en-low_contrast-3.pdf and scan-en-clean-4.png (75.5 s);
  scan-it-clean-4.png (90.8 s).
- Derived throughput: 8 docs / 90.8 s = **317.2 documents/hour**
  (derived from the wall time above, n=8 single-page synthetic
  fixtures; not a sustained-rate measurement).
- Volume sizes after ingestion (`du -sb` inside the webserver):
  `media` 284,667 bytes; `data` 217,591 bytes. (Host mountpoints:
  media 284,667 B, data 217,591 B, db-data 54,558,429 B, export 0 B.)

## Originals, archive PDF/A, confidence samples

- Originals preserved / archive PDF/A produced: **NOT VERIFIED in this
  run**. The stack volumes were destroyed at cleanup; only aggregate
  volume sizes were recorded (`du` above). No `media/documents/archive/`
  listing or archive-hash evidence was captured, so the #91 acceptance
  wording on originals/archive is recorded as NOT RUN here (the
  byte-identical-original property itself was verified for other paths
  in `benchmarks/ingestion-evidence.md`, #89).
- Per-page confidence samples: **not recorded** in this run. The only
  confidence evidence is the OCRmyPDF rotation log line quoted under
  Failures. CER/WER + content length are the recorded quality
  equivalents; no Tesseract confidence figures are claimed.

## Failures

- Documents with empty content: **0 of 8**. Missing documents: 0.
  `consume/` was empty at the end (all consumed).
- Accuracy failures: both rotated180 PDFs (CER ~0.93, see above) -
  content present but unusable; auto-rotate did not succeed.
- Webserver log tail (last 500 lines, grep for error/warning/OCR
  classes): no ERROR-level lines, no traceback/ConsumerError classes.
  Warning classes observed: `ocrmypdf.builtin_plugins.ghostscript`
  ToUnicode/Ghostscript-version WARNING (repeated per document), and
  `paperless.parsing.tesseract` WARNING `Error while getting DPI from
  image ... 'dpi'` for the two PNGs (OCR still produced content).
  Rotation classes quoted above (`confidence too low to rotate`).

## Comparison vs direct-CLI figures (#88)

Same fixture family/files, different OCR path - keep the figure classes
separate:

| Path | Fixture | CER it | CER en | Figure class |
|---|---|---|---|---|
| Direct tesseract CLI (#88) | clean PNGs | 0.03003 | 0.02077 | measured-direct-cli |
| Paperless stack OCRmyPDF (this run, #91) | clean PNGs | 0.024024 | 0.017804 | stack-measured |

On this n=1-per-language sample the stack path's clean-PNG CER is
slightly lower than the direct-CLI figure; with one fixture per cell no
superiority claim is made. The stack additionally covers the PDF
variants (clean PDF CER it 0.029586 / en 0.019553; low_contrast it
0.033898 / en 0.021798), which the #88 direct run recorded as NOT RUN
(no `pdftoppm` on that host).

## NOT RUN

- flobernd/paperless-paddleocr comparison: NOT RUN (separate gated
  candidate, WF-16 gates not attempted here).
- Full 48-document smoke corpus: NOT RUN (issue #95).
- Accuracy on real scans: NOT RUN (synthetic generated fixtures only).
- Sustained throughput / multi-worker concurrency: NOT RUN (single
  sequential consumer batch of 8 one-page fixtures).

## Cleanup

Verified after the run: `docker compose down -v` for project
`paperless-smoke` (no containers, volumes, or networks remain for the
project; no `paperless-*` named containers), `/tmp/paperless-smoke`
removed, port 18081 free. No repository file other than this document
was touched; nothing was committed.
