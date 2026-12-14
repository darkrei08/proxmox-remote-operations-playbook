# #95 residual: per-page OCR confidence capture (direct CLI)

Date: 2026-12-11. Figure class: **measured-direct-cli** (this run).
This closes the "per-page OCR confidence" residual left open by
`full-benchmark-evidence.md` (#95, PR #130) as instrumented capture;
it is **not** a stack measurement (see Scope).

## Scope label (read first)

The Paperless API does not expose per-page Tesseract confidence (recorded
in `full-benchmark-evidence.md`, NOT RUN section), and no OCRmyPDF
sidecar was captured in the stack runs. Confidence here comes from a
direct `tesseract ... tsv` run by `benchmarks/run_benchmark.py` on the
same synthetic fixtures. Do not read these figures as stack-measured,
and do not read them as Profile A figures (host below is not Profile A).

## Method

- Corpus: `benchmarks/generate_full_corpus.py` regenerated locally
  (fixtures are gitignored) and verified:
  `checked 240 documents, 0 mismatches`. Scanned classes only:
  `scanned_pdf` (30) + `scanned_png` (30), all in the dev split.
  Held-out documents (`email_eml`, `multilingual_txt`) were not touched.
- Harness: `run_benchmark.py` 1.1.0. Each measured document gets a
  second tesseract run with TSV output; word confidences are taken
  from level-5 rows with `conf >= 0` and non-empty text. Per document
  the report stores word count, mean/min confidence and per-page means
  grouped by TSV `page_num`. Every fixture here is single-page, so
  each document has exactly one page entry. CER/WER come from the
  unchanged plain-text run.
- PDF rasterization: `pdftoppm` is absent on this host, so the new
  ghostscript fallback was used (`gs` 10.05.1, `pnggray` at 72 dpi,
  page 1 only - fixtures are single-page).
- Tools: tesseract 5.5.0 (leptonica 1.84.1), ghostscript 10.05.1.
  OCR language `ita+eng` (harness default, same for both classes).
- Host (NOT Profile A): `Linux 7.0.14-30-pve x86_64`, `nproc` 16,
  37 GiB RAM - a direct Proxmox host.

Commands (both exit 0, `rows 30 measured=30 NOT_RUN=0 failures=0`):

```bash
python3 benchmarks/run_benchmark.py --manifest benchmarks/corpus/full.manifest.json --corpus-root benchmarks/corpus/full --class scanned_png --out report-scanned_png.json
python3 benchmarks/run_benchmark.py --manifest benchmarks/corpus/full.manifest.json --corpus-root benchmarks/corpus/full --class scanned_pdf --out report-scanned_pdf.json
```

## Results (measured-direct-cli, n=5 per cell)

| Class | Variant | Lang | n | mean CER | mean confidence |
|---|---|---|---|---|---|
| scanned_png | clean | it | 5 | 0.028462 | 83.3611 |
| scanned_png | clean | en | 5 | 0.03276 | 84.3396 |
| scanned_png | rotated180 | it | 5 | 0.92907 | 26.4204 |
| scanned_png | rotated180 | en | 5 | 0.944423 | 26.6611 |
| scanned_png | low_contrast | it | 5 | 0.017626 | 83.9835 |
| scanned_png | low_contrast | en | 5 | 0.022789 | 83.5994 |
| scanned_pdf | clean | it | 5 | 0.036199 | 80.8746 |
| scanned_pdf | clean | en | 5 | 0.02586 | 84.9979 |
| scanned_pdf | rotated180 | it | 5 | 0.93529 | 25.6722 |
| scanned_pdf | rotated180 | en | 5 | 0.942467 | 24.1621 |
| scanned_pdf | low_contrast | it | 5 | 0.018249 | 81.5356 |
| scanned_pdf | low_contrast | en | 5 | 0.022916 | 83.3814 |

Pooled per variant (both languages): clean confidence 83.85 (png) /
82.94 (pdf); low_contrast 83.79 / 82.46; rotated180 26.54 / 24.92.
All 60 documents produced a confidence summary (60/60, no missing
TSV parse); words per document ranged 45-59.

Finding: document mean confidence separates the failure mode cleanly
on these fixtures - rotated180 pages score ~25-27 with CER ~0.93-0.94,
while clean/low_contrast pages score ~81-85 with CER ~0.02-0.04. No
confidence threshold/gate is adopted here; this is the observed
separation only. Stack CER for the same cells stands in
`full-benchmark-evidence.md` and is not restated as a direct-CLI claim.

## NOT RUN / NOT VERIFIED

- Stack per-page confidence (Paperless/OCRmyPDF sidecar): NOT RUN.
  The stack does not surface it through the API used in the #95 runs;
  capturing it would need a sidecar-aware stack run config, which is
  a separate change if the operator wants stack-measured confidence.
- Multi-page documents: NOT RUN (all corpus fixtures are single-page;
  the PDF rasterizer path scores page 1 only).
- Confidence for non-OCR classes (born-digital/text/email): not
  applicable - no OCR engine page exists to score.
- Real WSL2 6 GB Profile A whole-stack measurement: **NOT VERIFIED**,
  awaiting operator decision. PR #143 measured 240/240 under compose
  Profile A limits on a 16-core/37 GiB host (peak simultaneous sampled
  RSS 1.39 GiB, no OOM; see `profile-a-evidence.md`). Remaining choice
  for the operator: (a) run the stack on a real 6 GB WSL2 machine, or
  (b) amend the #95 criterion to accept limits-enforced runs. This
  file does not invent either outcome.
