# APT workstation procedure (STAB-10, #212)

Status: **PREPARATION ONLY — no APT execution authorized or performed**
by this document. It records how the APT workstation (Profile A in
[hardware-profiles.md](hardware-profiles.md)) would run the downstream
synthetic-fixture pipeline from
[apt-downstream-specification.md](apt-downstream-specification.md)
once WF-01 authorisation resolves. The specification's section 0 gate
is unchanged and blocking: no real SUAP/MDA endpoint, PEC address or
SIST/CIN/CIR code appears anywhere; fixtures stay synthetic
(`example.invalid`, `SYNTH` markers).

## 1. Machine envelope (from hardware-profiles.md, Profile A)

- Lenovo ThinkCentre M70q Gen 4, i5-13400T (10c/16t), 16 GB DDR4-3200
  single-channel, UHD 730 iGPU (shared RAM), WD SN740 512 GB, about
  313 GiB free on the Windows volume (SUPPLIED class).
- OS Windows 11 Pro; Docker in WSL2 capped at 6 GB RAM, 4 GB swap.
  The 6 GB WSL2 cap — not the 16 GB physical RAM — is the hard limit.
- Workable split inside 6 GB (ESTIMATE): Postgres+pgvector 1-1.5 GB,
  embedding 0.5-1 GB, classifier/worker 1-2 GB, one OCR worker
  1.5-2 GB. Two heavy workers contend/swap; reserve ~2 logical threads
  for Windows (ESTIMATE). Exact WSL2 CPU allocation: NOT VERIFIED.

## 2. Pre-flight before any fixture run

1. Confirm the synthetic-only boundary: fixtures under
   `benchmarks/apt-fixtures/` (committed corpus) regenerated only by
   `benchmarks/generate_apt_fixtures.py`; no hand-edited fixture values
   with real identifiers.
2. Confirm budget headroom: projected corpus + extracted text below
   the 80-100 GiB unallocated floor on the Windows volume
   (ESTIMATE from hardware-profiles.md storage budget).
3. Confirm the container cap: WSL2 Docker limited to the 6 GB envelope
   above; stop if two heavy workers (OCR + LLM) would run concurrently.
4. Confirm provenance/provenance headers: every ingested fixture
   carries the WF-07 provenance fields; a fixture without provenance
   is rejected, never salvaged silently.

## 3. Execution shape (when authorized)

1. Ingest synthetic fixtures through the V0 local pipeline only
   (never a network PEP/PEC endpoint — none exists by design).
2. OCR step: one worker at a time inside the 6 GB envelope
   (tesseract baseline ita+eng per compose.yaml profile A).
3. Validate extraction against the downstream XSD/schema contract in
   the specification; failures are recorded per fixture, not retried
   with relaxed thresholds.
4. Record per-run evidence: fixture ids, OCR engine/version, timings,
   memory peak observed, failures. Throughput numbers measured here
   supersede the ESTIMATE bandwidth bounds in hardware-profiles.md.

## 4. Stop conditions

- WSL2 memory pressure beyond the 6 GB cap (swap thrash): stop, record.
- Any fixture value resembling a real endpoint/address/code: stop,
  quarantine the fixture, notify the operator (WF-01 gate).
- Disk headroom approaching the 80 GiB floor: stop before ingestion.

## 5. Explicitly NOT RUN by this document

- Any fixture execution, OCR run, or parser/XSD validation on the
  workstation: NOT RUN (preparation only).
- Any real endpoint contact, PEC/SUAP/SIST interaction: NOT RUN and
  not authorized.
- Throughput measurement on Profile A hardware: NOT VERIFIED until a
  separately approved run produces it.

## Verification (this document)

- Markdown relative-link check + privacy scan: see PR #212 body.
- Hardware figures are quoted with their SUPPLIED/ESTIMATE class from
  hardware-profiles.md; nothing was re-measured for #212.
