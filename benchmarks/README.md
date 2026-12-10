# Benchmark foundation (Document Intelligence, WF-06 / WF-16)

Reproducible synthetic corpus and measurement protocol. The full harness
and 240-document corpus run are tracked by issues #88 (harness + smoke)
and #95 (full run + Profile A measurement); this directory is the
foundation both build on.

## Smoke corpus

`generate_corpus.py` deterministically generates the smoke subset:
12 stratification classes x 2 languages (it/en) x 2 documents = 48
documents, with a SHA-256 manifest (`corpus/smoke.manifest.json`).

```bash
python3 benchmarks/generate_corpus.py            # generate + write manifest
python3 benchmarks/generate_corpus.py --check benchmarks/corpus/smoke.manifest.json
```

The generator is stdlib-only and seed-fixed (20261210): rerunning it
produces byte-identical fixtures and manifest. The `duplicate` class
contains byte-identical twins; `adversarial` contains binary garbage;
`low_quality` simulates degraded scan text. Fixture generation for real
PDF/scanned variants belongs to the harness step (#88).

Note: `xml_document` fixtures are NOT natively consumed by Paperless
3.5.1 (it has no builtin XML parser); XML transport/semantics are
downstream per WF-08. In the full 48-document smoke corpus the 4
`xml_document` fixtures therefore stay unprocessed by native Paperless
(by design, not a scaffold defect); the disposable 6-document smoke run
(five txt + one xml, runs b3fe0edc/fe1d5687) correspondingly consumed
5/6, with the XML fixture remaining in `consume/`.

## Measurement protocol (WF-16)

Every run records: OCR accuracy (Italian first), field-extraction
quality, peak RAM (**whole stack**, not per worker), CPU utilisation,
throughput, latency, failures and recovery behaviour, duplicate
handling, and original preservation. Every figure is labelled
**measured**, **published**, or **estimate** - published figures are
never reported as local measurements.

Gates:

- Native Tesseract/OCRmyPDF is the baseline and permanent fallback.
- flobernd/paperless-paddleocr is adopted only after its WF-16 gates
  pass (pinned v3.5.1 compatibility, Italian accuracy, CPU-only, peak
  memory, latency/throughput, preservation, recovery, licence/security).
- RapidOCR, OpenVINO, Docling and LiteParse are benchmarked only
  against demonstrated limitations, never pre-selected.
- Profile A (6 GB WSL2 cap): if the whole-stack budget fails, reduce
  concurrency, process sequentially, or defer the heavier component -
  never silently raise the hardware requirement.

## Status

NOT RUN: no OCR engine has been measured yet. The first measured run
is the Tesseract baseline over the smoke subset (issue #91).
