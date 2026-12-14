# #95 full 240-document corpus + Paperless-stack baseline measurement

Date: 2026-12-10. Figure class: **stack-measured** (this run). Prior
figures: `benchmarks/stack-ocr-baseline.md` (#91, 8 scanned fixtures).

## Corpus design and frozen manifest

- Generator: `benchmarks/generate_full_corpus.py` (stdlib only, seed
  20261210; reuses word lists from `generate_corpus.py` and the
  raster/PDF/PNG machinery of `generate_scanned.py`). Determinism test:
  `tests/benchmarks/test_full_corpus.py` (4 tests, OK).
- 240 documents, 8 classes x 30: `born_digital_pdf`, `scanned_pdf`,
  `scanned_png`, `text_txt`, `form_txt`, `table_txt`, `email_eml`,
  `multilingual_txt`. Fixtures under `benchmarks/corpus/full/`
  (gitignored via `benchmarks/.gitignore`, like smoke/scanned);
  manifest `benchmarks/corpus/full.manifest.json`,
  SHA-256 `9a2fd9ada5551489097370b079bdef1b0a3dab32f2e631da7f86314bfdbd988c`,
  240 documents, 456,241 fixture bytes total. `--check` report:
  `checked 240 documents, 0 mismatches`.
- Language rule: per-class index (0-based) even -> `it`, odd -> `en`
  (15 it + 15 en per class, 120/120 overall).
- Split rule: global order (classes as listed above, then index):
  first 180 = `dev`, last 60 = `heldout` (exactly `email_eml` +
  `multilingual_txt`). Heldout is reported below and was not used for
  any tuning (none was performed).
- Scanned variants cycle `clean -> rotated180 -> low_contrast` by
  per-class index modulo 3 (20 documents per variant across the two
  scanned classes), recorded per document in the manifest.
- `born_digital_pdf`: minimal single-page PDF, Helvetica Type1, real
  `Tj` text layer, correct xref (verified structurally and by test;
  `pdfinfo`/`pdftotext` are not installed on this host, checked with
  `strings` + xref offset assertion).
- `email_eml`: multipart, text body + `attachment.txt` attachment.
  Documented choice: `expected_text` = body text + newline +
  attachment text. (No email CER was measured: see Failures.)

## Host class (NOT Profile A)

- Host: `nproc` 16; `free -h` Mem 37 GiB total (13 GiB available at
  boot, swap 15 GiB); kernel `Linux herdr 7.0.14-30-pve x86_64`.
- This is a direct Proxmox host, **not Profile A** (the 6 GB WSL2
  envelope in `inference-selection.md`). The Profile A measurement
  stays NOT RUN with reason: no 6 GB WSL2 environment was available
  on this host; profile-a compose limits were applied but the host
  itself is unconstrained. Do not read these figures as Profile A.

## Stack run method

- Disposable stack in `/tmp/paperless-full95`, Compose project
  `paperless-full95`, from `stacks/paperless/compose.yaml` +
  `compose.profile-a.yaml`, loopback port 18081 (re-checked free via
  `ss` before boot), generated temp secrets (never printed),
  `createsuperuser --noinput` exit 0, token API via `localhost`
  (127.0.0.1 returns DisallowedHost 400, verified).
- Boot to all-three-healthy: 71.6 s (start 2026-12-10T20:59:37Z).
- Fixtures were first copied into `consume/` in per-class subdirs.
  The consumer did **not** recurse: 0 documents after 80 s. At
  t=80.2 s the fixtures were flattened into the `consume/` root
  (basenames already carry the class prefix, so filenames stayed
  unique) and the subdir copies were moved out of `consume/` to
  prevent duplicate ingestion. Ingestion then proceeded.
- API polled every ~20 s (75 polls) counting documents with
  non-empty `content`, up to the 25 min cap. `docker stats` sampled
  in a background loop every ~30 s during ingestion (47 snapshots).
- After the poll: all documents fetched via paginated API, matched
  by `original_file_name`, CER/WER computed by importing
  `cer`/`wer` from `benchmarks/run_benchmark.py` (whitespace
  normalization identical to #88/#91). Aggregates below are means
  over matched documents with non-empty content; missing documents
  are counted separately and excluded from the means.

## Completion curve (poll-resolution, t from ingestion start)

| t (s) | with-content |
|---|---|
| 0 | 0 |
| 281.3 | 30 |
| 482.5 | 60 |
| 704.0 | 90 |
| 906.4 | 120 |
| 1089.4 | 150 |
| 1292.6 | 180 |
| 1496.5 | 210 |

The 25 min poll cap expired at 210/240 with-content (last poll
1496.5 s; ingest window 1517.7 s measured from first consume start,
whose ~20 s offset vs the poll clock explains the overrun past the
1500 s cap). The remaining 30 files in
`consume/` were exactly the `email_eml` fixtures.

## Results (stack-measured)

Overall over 210 matched documents: mean CER 0.094512, mean WER
0.132942. Empty-content documents: **0 of 210 matched** (30 missing,
see Failures).

### Per class

| Class | n | matched | empty | missing | mean CER | mean WER |
|---|---|---|---|---|---|---|
| born_digital_pdf | 30 | 30 | 0 | 0 | 0.0 | 0.0 |
| scanned_pdf | 30 | 30 | 0 | 0 | 0.330163 | 0.461418 |
| scanned_png | 30 | 30 | 0 | 0 | 0.331421 | 0.469177 |
| text_txt | 30 | 30 | 0 | 0 | 0.0 | 0.0 |
| form_txt | 30 | 30 | 0 | 0 | 0.0 | 0.0 |
| table_txt | 30 | 30 | 0 | 0 | 0.0 | 0.0 |
| email_eml | 30 | 0 | 0 | 30 | NOT MEASURED | NOT MEASURED |
| multilingual_txt | 30 | 30 | 0 | 0 | 0.0 | 0.0 |

### Scanned classes per variant (each cell n=10)

| Class | Variant | mean CER | mean WER |
|---|---|---|---|
| scanned_pdf | clean | 0.031030 | 0.193489 |
| scanned_pdf | low_contrast | 0.020582 | 0.134340 |
| scanned_pdf | rotated180 | 0.938878 | 1.056426 |
| scanned_png | clean | 0.028690 | 0.175234 |
| scanned_png | low_contrast | 0.025121 | 0.157489 |
| scanned_png | rotated180 | 0.940453 | 1.074809 |

Rotated180 outcome repeats #91 at scale: auto-rotate did not rescue
the rotated fixtures (20 documents, CER ~0.94, content present but
unusable).

### Per language (matched n=105 per language)

| Lang | matched | missing | mean CER | mean WER |
|---|---|---|---|---|
| it | 105 | 15 (email) | 0.093952 | 0.129714 |
| en | 105 | 15 (email) | 0.095072 | 0.136170 |

### Per split (heldout reported, not tuned on)

| Split | n | matched | missing | mean CER | mean WER |
|---|---|---|---|---|---|
| dev | 180 | 180 | 0 | 0.110264 | 0.155099 |
| heldout | 60 | 30 | 30 (email) | 0.0 (multilingual only) | 0.0 (multilingual only) |

## Resources (stack-measured, sampled every ~30 s, n=47)

| Container | Idle mem | Idle CPU | Peak mem (sampled) | Peak CPU (sampled) |
|---|---|---|---|---|
| paperless-webserver | 572.1 MiB / 3 GiB | 0.09% | 788.3 MiB / 3 GiB | 103.03% |
| paperless-db | 36.86 MiB / 1 GiB | 0.04% | 46.32 MiB / 1 GiB | 9.69% |
| paperless-broker | 3.996 MiB / 256 MiB | 0.41% | 5.531 MiB / 256 MiB | 2.74% |

Peaks are maxima across the ~30 s samples, not continuous cgroup
peaks. Volume sizes after ingestion (`du -sb` in-container):
media 5,717,812 B; data 2,300,151 B; db-data 72,711,901 B.

## Archive check (closes the #91 sub-item)

- `media/documents/archive/` inside the webserver: **60 files**
  (the 60 OCR'd scanned documents: 30 scanned_pdf + 30 scanned_png;
  born-digital/txt documents produce no archive PDF). Originals:
  210 files under `media/documents/originals/`.
- Sampled archive SHA-256 values (first 5 files found:
  `0000069.pdf`, `0000074.pdf`, `0000150.pdf`, `0000158.pdf`,
  `0000164.pdf`) all differ from every original fixture SHA-256 in
  the manifest (checked programmatically). Archive present: yes.

## Failures

- Consumed with content: **210/240**. Empty-content among matched:
  **0**. Missing: **30**, all `email_eml` (15 it + 15 en); those 30
  `.eml` files were still in `consume/` at poll end. No email CER/WER
  is claimed.
- Consumer error class (bounded `docker logs --tail 500` of the
  webserver): `documents.parsers.ParseError: Error while converting
  email to PDF: [Errno 111] Connection refused`, wrapped as
  `ConsumerError` / celery task failure (example
  `full-email_eml-it-13.eml`). At least one `.eml` reached the parser
  and failed this way; whether all 30 were attempted before the poll
  cap is not established by the tail. Root cause: the rendered stack
  (base + profile-a) has **no Gotenberg/Tika conversion service** -
  Paperless's email parser converts `.eml` to PDF via that external
  endpoint, which this stack does not provide, hence connection
  refused. Email ingestion in Profile A therefore requires adding a
  Gotenberg service (or accepting email as unsupported).
- Accuracy failures: both rotated180 cells (see above).

## NOT RUN

- Profile A (6 GB WSL2) measurement: NOT RUN (host is not Profile A;
  see Host class).
- Per-page / per-word Tesseract confidence: NOT RUN in this stack
  run (The Paperless API does not expose it). Residual capture added
  2026-12-11 as direct-CLI figures only: see
  `benchmarks/confidence-evidence.md` (60/60 scanned documents,
  measured-direct-cli, not stack-measured).
- flobernd/paperless-paddleocr comparison: NOT RUN.
- Accuracy on real scans: NOT RUN (synthetic generated fixtures only).
- email_eml CER/WER: NOT MEASURED (30/30 missing, see Failures).

## Wall time and cleanup

- Runner wall total: 1608.6 s (boot 71.6 s; ingestion poll capped at
  25 min reaching 210/240; then scoring, archive check, cleanup).
  Corpus generation is sub-second and included in the run window
  budget, not in the 1608.6 s runner figure.
- Cleanup verified: `docker compose down -v` for project
  `paperless-full95`; no `paperless-*` containers remain; port 18081
  free; `/tmp/paperless-full95` removed. Repository changes are only
  under `benchmarks/` plus the generator test under `tests/`;
  nothing was committed.

## Residual update (2026-12-11, #95)

- Email class closed by PR #140 (30/30 with tika+gotenberg override;
  see `benchmarks/email-evidence.md`).
- Profile A limits run: PR #143 (240/240 under compose limits, peak
  simultaneous sampled RSS 1.39 GiB; see `benchmarks/profile-a-evidence.md`).
  Real WSL2 6 GB measurement remains NOT VERIFIED, awaiting operator
  decision (run it, or amend the criterion) - see
  `benchmarks/confidence-evidence.md` NOT RUN section.
- Per-page confidence: captured direct-CLI, see above.
