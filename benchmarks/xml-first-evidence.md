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
  agnostic local-name lookup anchored to the FatturaPA schema
  paths under `FatturaElettronicaBody` (empty decoy siblings are
  skipped); FatturaPA fields numero, data, totale_documento,
  causale, cedente, cessionario, root tag. Non-FatturaElettronica
  roots yield no invoice fields and no `Fattura ...` title.
  Field values are whitespace-collapsed and length-bounded so no
  value can forge derivative header lines. Parsing reuses the
  daticert hardened pattern (1 MiB cap, DOCTYPE/ENTITY scan,
  `resolve_entities=False`, 500-element cap) before parse and on
  openssl output.
- `.p7m`: payload unwrapped with `openssl smime -verify -noverify`
  (content extraction only, DER then SMIME). The derivative and
  payload carry an explicit `signature: UNVERIFIED` marker; strict
  DSS validation remains the separate dss-service track. Extraction
  failure is recorded as an `error` field in the derivative and
  payload (and `extraction_error` in the uploaded record), never
  silent. The `xml_first` info is computed once and shared between
  payload and upload (no recompute/TOCTOU divergence).
- Derivative: fixed-order plain text (`.txt`, native Paperless
  ingestion), uploaded instead of the XML; metadata PATCH by IDs
  as for every other kind. Title becomes
  `Fattura <numero> del <data>` when both fields exist.
- Poll fix bundled: xml-derivative uploads poll `filename_only`
  (first live run matched the previous document by identical title;
  derivative filenames are the reliable key) and exclude document
  IDs present before upload, so re-ingestion or same-stem inputs
  cannot PATCH a pre-existing document.

## Evidence

Unit (`tests/apt/test_pec_organizer.py`, 19 tests OK): anchored
field extraction on synthetic FatturaPA XML (decoy/empty-sibling
resistance, generic-root gating), whitespace/length sanitization,
oversize/DOCTYPE error records, baseline-excluded poll, shared
`extraction_error` surfacing, UNVERIFIED signature marker,
deterministic derivative bytes + sha256 preservation, payload
title/tags, garbage P7M and invalid XML error records, real
openssl-signed P7M extraction.

Live disposable (base stack, synthetic fixtures, teardown
`down -v` verified): organizer `--file ... --synthetic --post`
for XML -> task accepted, derivative consumed, `metadata_patch`
state `patched` doc 1; then P7M (openssl-signed same XML) ->
`patched` doc 2. API: count=2, both titles
`Fattura 00001 del 2026-12-01`, content contains numero, totale
122.00, cedente and sha256 header for XML; `kind: signed-xml`
derivative present for P7M.

## PDF derivative (second slice, 2026-12-12)

The derivative is now a deterministic minimal text PDF
(`render_pdf_derivative`: fixed layout, no CreationDate/ID/metadata,
cp1252-replaced text, escaped strings, 92-char wrap, 48 lines/page)
uploaded as `application/pdf`; the plain text is kept in
`derivative_text` for tests/debugging. Unit: byte-identical renders,
`%PDF-1.4` header/EOF, escaping, no `/ID`. Live disposable rerun:
XML -> doc 1 (`IT01234567890_00001.pdf`) and P7M -> doc 2
(`IT01234567890_00001.xml.pdf`) both `patched`; API count=2 and
content extracted from the PDF carries numero, totale 122.00,
cedente, causale and the UNVERIFIED marker. Teardown clean.

## NOT RUN / next slices

- Richer PDF rendering (fonts/tables/line items; v1 is plain text lines).
- Strict FatturaPA schema validation and signature trust (DSS
  track owns trust verdicts; extraction here is unverified).
- XML/P7M arriving as PEC email attachments: implemented for
  XML in PR #241 with live disposable-stack evidence in
  `pec-attachment-live-evidence.md` (P7M attachment live still
  stub-only).
- BrowserOS visual verification (API evidence only).
- Idempotent re-ingestion keys beyond Paperless checksum dedupe.
