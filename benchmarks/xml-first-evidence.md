# XML-first ingestion - evidence (2026-12-12)

Slice: organizer `--file` for `.xml` and `.p7m` (FatturaPA-style),
branch `feat/xml-first-ingestion` from `origin/dev` bbfa877.

## Design

Paperless rejects raw XML uploads (measured HTTP 400 earlier), so
the organizer is XML-first around the derivative:

- Original bytes preserved by the caller; sha256 + size recorded in
  the payload (`xml_first.original_sha256`) and in the derivative
  header. No byte of the original is modified or uploaded as-is.
- Deterministic extraction (`extract_xml_fields`): namespace-
  agnostic local-name lookup; FatturaPA fields numero, data,
  totale_documento, descrizione, cedente, cessionario, root tag.
- `.p7m`: payload unwrapped with `openssl smime -verify -noverify`
  (content extraction only, DER then SMIME). No signature trust is
  claimed anywhere (strict DSS validation remains the separate
  dss-service track). Extraction failure is recorded as an `error`
  field in the derivative and payload, never silent.
- Derivative: fixed-order plain text (`.txt`, native Paperless
  ingestion), uploaded instead of the XML; metadata PATCH by IDs
  as for every other kind. Title becomes
  `Fattura <numero> del <data>` when both fields exist.
- Poll fix bundled: xml-derivative uploads poll `filename_only`
  (first live run matched the previous document by identical title;
  derivative filenames are the reliable key).

## Evidence

Unit (`tests/apt/test_pec_organizer.py`, 13 tests OK): field
extraction on synthetic FatturaPA XML, deterministic derivative
bytes + sha256 preservation, payload title/tags, garbage P7M and
invalid XML error records, real openssl-signed P7M extraction.

Live disposable (base stack, synthetic fixtures, teardown
`down -v` verified): organizer `--file ... --synthetic --post`
for XML -> task accepted, derivative consumed, `metadata_patch`
state `patched` doc 1; then P7M (openssl-signed same XML) ->
`patched` doc 2. API: count=2, both titles
`Fattura 00001 del 2026-12-01`, content contains numero, totale
122.00, cedente and sha256 header for XML; `kind: signed-xml`
derivative present for P7M.

## NOT RUN / next slices

- PDF readable derivative (v1 derivative is `.txt`).
- Strict FatturaPA schema validation and signature trust (DSS
  track owns trust verdicts; extraction here is unverified).
- XML/P7M arriving as PEC email attachments (generic `--file`
  path only in this slice; PEC attachment fallback unchanged).
- BrowserOS visual verification (API evidence only).
- Idempotent re-ingestion keys beyond Paperless checksum dedupe.
