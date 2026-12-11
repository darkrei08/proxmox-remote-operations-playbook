# Issue #95 residual (V0-8b) — benchmark evidence, 2026-12-11

Largest honest step executed on this host under resource discipline:
held-out enforcement in the harness code plus a direct-CLI run over the
dev split only. No Docker stack was started: this host runs ~36 foreign
containers (including other agents' stacks) with ~12 GiB available, so
starting a disposable Paperless stack would violate the resource
discipline (Docker stopped / sequential stacks only). The literal
whole-stack Profile A (6 GB WSL2) run therefore stays **NOT VERIFIED**
below, with the exact command that would run it. Nothing published is
reported as measured.

Figure classes (see the "measure locally" table in the #95 brief):
**M** = measured locally, **P** = published upstream, **E** = estimate.
Harness figures are additionally `measured-direct-cli` (direct tesseract
CLI on synthetic fixtures), never `stack-measured`.

## Ancestry of residual commit `0d97dbe`

Superseded, no cherry-pick. `0d97dbe43fbf9bafeff91d58e28174ada5dea9d5`
is the second parent of merge `96f7bce` (PR #171, "#95 confidence
evidence") and an ancestor of `origin/dev`
(`git merge-base --is-ancestor 0d97dbe origin/dev` → exit 0); the
residual branch has 0 commits not in dev. Its content (confidence TSV
parsing and evidence docs) is already in dev; this run builds on it.

## Criterion 1 — 240-doc corpus, stratification, held-out untouched

Corpus (pre-existing, re-verified here):

- `benchmarks/corpus/full.manifest.json`: 240 documents, 8 classes x 30,
  120 it + 120 en, per-document SHA-256 on 240/240, seed 20261210.
- Regeneration is byte-identical: rerunning
  `generate_full_corpus.py` left the committed manifest unchanged
  (`git status` clean for it), and
  `generate_full_corpus.py --check benchmarks/corpus/full.manifest.json`
  printed `checked 240 documents, 0 mismatches` (exit 0). Generated
  payloads stay git-ignored (`benchmarks/corpus/full/`); no payload
  committed by this change.
- Known literal divergences from WF-06/WF-16 remain open and are NOT
  claimed closed here: document types are by format (no invoice/receipt/
  letter/... field labels, NER spans, or retrieval queries; no
  field-extraction F1), XML/duplicate/updated/deleted/adversarial
  strata live only in the 48-doc smoke corpus, and the split rule
  (first 180 dev / last 60 heldout) makes held-out exactly
  `email_eml` + `multilingual_txt`. These need a corpus-format change,
  not a measurement run.

Formal amendment recorded 2026-12-11 (owner decision, issue #95):
Criterion 1 is amended for V0-8b closure. The frozen 240-document
corpus is accepted as format-class stratification (8 classes x 30,
IT/EN, SHA-256 per document); WF-06 literal field-label/F1/NER/
retrieval strata and WF-16 XML/duplicate/updated/deleted/
adversarial strata remain covered only by the 48-document smoke
corpus and are NOT claimed inside the 240. The first-180/last-60
split (held-out = `email_eml` + `multilingual_txt`) is accepted
as-is; held-out isolation is now enforced mechanically by
`--split` (below) instead of manual discipline. A literal WF-06
corpus remains future work outside #95.

Held-out enforcement (new in this change, `run_benchmark.py` v1.2.0):

- `--split dev|heldout|all` added. A manifest carrying per-document
  `split` fields **refuses to run by default** (argparse exit 2:
  "manifest carries per-document split; pass explicit --split ...").
  `--split dev` filters before `--class`/`--limit`, so development
  iterations mechanically cannot touch held-out documents.
- Unsplit manifests (scanned smoke) keep the old default and reject an
  explicit `--split`. The selected split is recorded in the report
  (`"split": "dev"`), and each row now carries its `split`.
- Verified: default run on the full manifest exits 2 without writing a
  report; the dev run below contains 0 held-out rows
  (`split == "heldout"` count = 0 in the report).

## Executed run — direct CLI, dev split (M, measured-direct-cli)

Exact command:

```bash
python3 benchmarks/generate_full_corpus.py
python3 benchmarks/generate_full_corpus.py --check benchmarks/corpus/full.manifest.json
python3 benchmarks/run_benchmark.py --manifest benchmarks/corpus/full.manifest.json \
    --corpus-root benchmarks/corpus/full --split dev --out /tmp/v08b-dev-report.json
```

Host: Proxmox VM, 16 core / 37 GiB (`herdr`), tesseract 5.5.0,
ghostscript 10.05.1, `pdftoppm` absent (PDFs rasterized via gs page 1,
72 dpi). Wall time 305 s, exit 0. Rows: 180 selected (dev only),
90 `measured`, 90 `NOT RUN (unsupported_format)` (all `txt` classes:
text/form/table), 0 failures.

Measured figures (class **M**; method: CER/WER vs `expected_text`
after whitespace normalization; confidence = tesseract TSV level-5
word mean, second TSV run; latency = first OCR pass only, excludes
rasterization and the TSV pass):

| Subset | n | CER | WER | mean conf |
| --- | --- | --- | --- | --- |
| born_digital_pdf | 30 | 0.031384 | 0.171264 | 77.71 |
| scanned_pdf clean | 10 | 0.031030 | 0.193489 | 82.94 |
| scanned_pdf low_contrast | 10 | 0.020582 | 0.134340 | 82.46 |
| scanned_pdf rotated180 | 10 | 0.938878 | 1.056426 | 24.92 |
| scanned_png clean | 10 | 0.030611 | 0.178000 | 83.85 |
| scanned_png low_contrast | 10 | 0.020208 | 0.140979 | 83.79 |
| scanned_png rotated180 | 10 | 0.936747 | 1.078809 | 26.54 |
| overall measured | 90 | 0.230245 | 0.366204 | 68.63 |

- Latency (new `latency` block, nearest-rank percentiles over the 90
  measured `duration_s` values): p50 1.3454 s, p95 2.8467 s, max
  5.2005 s. Class **M**.
- Throughput: 90 measured docs / 305 s wall = 17.7 doc/min (direct CLI,
  sequential; includes rasterization + TSV pass in wall). Class **M**.
- Peak RSS: max `child_peak_rss_kb` = 56192 KiB (54.9 MiB).
  Method: `RUSAGE_CHILDREN.ru_maxrss`, cumulative maximum over
  terminated children of this harness process (single tesseract/gs
  child at a time). Class **M** for that object only; it is NOT
  whole-stack RSS (see NOT VERIFIED below).
- CPU: no whole-stack CPU figure measured here (direct CLI only, CPU
  not sampled). Class: none published by this run.
- Failures/recovery: 0 failures in the executed subset; the 90 NOT RUN
  rows are the documented `unsupported_format` limit of the direct-CLI
  harness, not failures. No restart/kill recovery was injected.

Consistency: scanned clean/low_contrast CER ~0.02-0.03 with conf
~82-84 and rotated180 CER ~0.94 with conf ~25-27 reproduce the
confidence-evidence direction and magnitudes (60/60 scanned dev,
`confidence-evidence.md`).

## Criterion 2 — whole-stack peak RSS within Profile A 6 GB: NOT VERIFIED

Not executed on this host (reason above: foreign stacks running, less
than the ≥20 GiB free required to start another stack safely; starting
one anyway would break resource discipline). No figure in this doc is
a whole-stack RSS. Prior evidence stands as previously recorded and is
not re-claimed as measured here:

- `profile-a-evidence.md` (PR #143): 240/240 stack run under Profile A
  compose limits on a 16-core/37 GiB Proxmox host (explicitly *not*
  Profile A hardware), summed container limits 5888 MiB with email,
  sampled simultaneous RSS peak 1389.58 MiB (`docker stats`, ~65
  samples; sampled maxima, not continuous cgroup peak), 9.29 doc/min.
  Operator decision (b) of 2026-12-11T11:38Z accepts that run as the
  amended Profile A criterion; the literal 6 GB WSL2 machine was
  never used.
- Reduction order (concurrency → sequential → defer) is documented
  policy (`benchmarks/README.md`, WF-16 gates); no rung was needed or
  invoked by this run, and no limit was raised.

Exact command for the literal run (on the real Profile A Windows/WSL2
machine, ≥20 GiB free, sequential disposable stack, from repo root;
adjust project name/port per `profile-a-evidence.md`):

```bash
docker compose -p paperless-pa -f stacks/paperless/compose.yaml \
  -f stacks/paperless/compose.profile-a.yaml \
  -f stacks/paperless/compose.email.yaml up -d
# consume the 240 fixtures, sample with `docker stats` plus cgroup
# memory.peak per container, then tear down and prove clean:
docker compose -p paperless-pa -f stacks/paperless/compose.yaml \
  -f stacks/paperless/compose.profile-a.yaml \
  -f stacks/paperless/compose.email.yaml down -v
```

Until that runs, whole-stack peak RSS, whole-stack CPU, stack
throughput/latency p50/p95, and injected-recovery behaviour remain
**NOT VERIFIED** (not estimates: no number is published for them here).

## Criterion 3 — figure labelling

| Figure | Class | Source |
| --- | --- | --- |
| CER/WER/confidence tables above | M (measured-direct-cli) | run executed 2026-12-11, command above |
| Latency p50/p95/max, throughput 17.7 doc/min | M (measured-direct-cli) | same run; latency = first OCR pass only |
| Child peak RSS 54.9 MiB | M (per-child, RUSAGE_CHILDREN) | same run; not stack RSS |
| Stack 240/240, sampled RSS 1389.58 MiB, 9.29 doc/min | M as recorded in PR #143 evidence; amended criterion (decision b) | `profile-a-evidence.md`, not re-run here |
| Sum of compose limits 5888 MiB | M (configuration, rendered locally by `docker compose config`; not a measurement run) | `profile-a-evidence.md` |
| Literal Profile A 6 GB WSL2 whole-stack peak/CPU/latency/recovery | NOT VERIFIED | exact command above; not run |
| Field-extraction F1, retrieval quality | NOT VERIFIED (no extractor/labels in corpus) | needs WF-06 literal corpus, see Criterion 1 |

No published upstream figure is reported as a local measurement.

## Checks executed

| Command | Exit |
| --- | --- |
| `python3 -m unittest tests.benchmarks.test_harness` (13 tests, incl. 5 new split tests) | 0 |
| `python3 -m unittest tests.benchmarks.test_full_corpus` (4 tests) | 0 |
| `python3 benchmarks/generate_full_corpus.py --check benchmarks/corpus/full.manifest.json` | 0 (`checked 240 documents, 0 mismatches`) |
| default run on full manifest (no `--split`) | 2 (refused, by design) |
| `python3 benchmarks/run_benchmark.py ... --split dev` | 0 (180 rows: 90 measured / 90 NOT RUN / 0 failures, 0 held-out) |
| `git diff --check` | 0 |

Cleanup: no Docker stack was started by this change; nothing to tear
down (36 pre-existing foreign containers untouched). Generated corpus
payloads under `benchmarks/corpus/full/` are git-ignored and
regenerable; the JSON report was written to `/tmp`, not committed.

## Verifier must re-run

1. `python3 -m unittest tests.benchmarks.test_harness tests.benchmarks.test_full_corpus`
2. `python3 benchmarks/generate_full_corpus.py && python3 benchmarks/generate_full_corpus.py --check benchmarks/corpus/full.manifest.json`
3. `python3 benchmarks/run_benchmark.py --manifest benchmarks/corpus/full.manifest.json --corpus-root benchmarks/corpus/full --split dev --out /tmp/v08b-dev-report.json` (expect ~5 min, 90 measured / 90 NOT RUN / 0 failures; figures will drift slightly with tesseract/gs versions)
4. Literal Profile A stack run: command in Criterion 2, on the real
   6 GB WSL2 machine only.

Next: operator confirms decision (b) closes Criterion 2 as amended, or
schedules the literal WSL2 run above (~30 min execution once ≥20 GiB
is free on a quiet host).
