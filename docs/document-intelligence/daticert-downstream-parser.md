# daticert downstream parser (prototype, #100 P1-PEC-02)

**Status:** DOWNSTREAM prototype only. Code: `scripts/apt/daticert_parser.py`;
tests: `tests/apt/test_daticert_parser.py` (18 tests, stdlib unittest).
Built against the committed synthetic fixtures of #101
(`benchmarks/apt-fixtures/pec/`) and the correlation model in
[apt-downstream-specification.md](apt-downstream-specification.md) section 3,
which this document follows exactly. It is **not** part of the generic stack
and makes no claim about real gestore behaviour (NOT RUN, last section).

## Why it lives under scripts/apt/

The APT repository is gated (spec section 0: WF-01 authorisation unresolved,
no `apt-paperless-ngx` repository exists yet). The prototype therefore sits
in this repository under `scripts/apt/` - downstream space, clearly marked -
and moves to the APT repo on authorisation. The generic layer is untouched:
`scripts/email/recursive_mime.py` (#99) is imported read-only to locate the
`application/xml` part named `daticert.xml` as an opaque leaf (mime type,
filename, SHA-256, stored bytes). It records no daticert field; a test
asserts its record for the accettazione fixture contains no daticert keys
and none of the semantic names below (boundary proof). All interpretation
happens in `scripts/apt/daticert_parser.py`.

## Field model (synthetic-v1 vocabulary)

Element/attribute names are the **synthetic fixture vocabulary** from the
#101 corpus (`postacert` root, namespace
`http://example.invalid/apt-synthetic/daticert/v1`). They are **NOT VERIFIED**
against real gestore specifications. Matching is namespace-agnostic by
local name (tag after any `{ns}` prefix), a deliberate prototype
simplification.

| Source in daticert.xml | Record field | Notes |
|---|---|---|
| `postacert/@tipo` | `tipo` | preferred receipt-kind source |
| `intestazione/tipoRicevuta` | `tipoRicevuta` | fallback when `@tipo` absent |
| `intestazione/riferimentoMessageId` | `riferimentoMessageId` | correlation target (required) |
| `intestazione/identificativoRicevuta` | `identificativoRicevuta` | APT receipt identifier (proposed) |
| `intestazione/erroreSintetico/@codice` + text | `errore {codice, text}` | error receipt detail |
| `dati/mittente` | `mittente` | envelope correspondence |
| `dati/destinatario` | `destinatario` | envelope correspondence |
| `dati/gestore` | `gestore` | envelope correspondence |
| `dati/dataOra` | `dataOra` | envelope correspondence |

Receipt kind mapping: `accettazione` -> `acceptance`, `consegna` ->
`delivery`, any `tipo` starting with `errore` -> `error`, anything else
quarantines as `daticert_unknown_tipo`. Missing `tipo` (both sources) or
`riferimentoMessageId` quarantines as `daticert_missing_field` with the
absent names in `missing_fields`.

Envelope provenance added by `extract_daticert`: `source_eml_sha256`,
`receipt_message_id` (the receipt's own Message-ID header, normalised),
and `part {path, sha256, mime_type, filename}` from the generic record.
The generic part SHA-256 is cross-checked against the stored part bytes
and a stdlib re-read of the source; a disagreement quarantines as
`daticert_malformed` with `part_sha_mismatch: true`.

## Correlation (spec section 3)

- Link: normalised `riferimentoMessageId` == normalised original
  Message-ID header (whitespace stripped, one surrounding `<>` pair
  removed; the fixtures carry the riferimento without brackets). A match
  sets `state: matched`; a mismatch sets `state: unmatched` with reason
  `daticert_unmatched_reference` - explicitly not a malformed quarantine.
- Natural key (spec section 2 derivation, section 3 application):
  `institutional|pec|<receipt Message-ID>`, where the final component is
  the receipt's own Message-ID, falling back to `identificativoRicevuta`
  for XML-only records (the fixtures carry the same value in both). A
  receipt never replaces the original's key.
- Correlation record:
  `{kind: "pec-correlation", original: {message_id, sha256},
  receipts: [{kind, identificativoRicevuta, daticert_sha256, natural_key,
  state, reason_codes, riferimentoMessageId, receipt_message_id}],
  duplicates: [...]}`.
- Duplicates (spec section 3 rule): same `identificativoRicevuta` + same
  daticert SHA-256 processed twice is an idempotent no-op (one entry, the
  correlation record is byte-identical). Same `identificativoRicevuta`
  with a different daticert SHA-256 is a conflict: the first entry wins and
  is flagged `duplicate_conflict: true`; the conflicting bytes appear
  under `duplicates` with `state`/`reason_codes` `duplicate_conflict` and
  `conflicts_with_sha256`. Receipts without an identificativo are never
  deduplicated.

## Security limits

Checked in this order, all failing into the record (never exceptions,
never raw XML or expanded entity values in the record):

1. `len(xml) > max_bytes` (default 1 MiB) -> `daticert_too_large`, before parsing.
2. Encoding-aware raw case-insensitive scan for `<!DOCTYPE` or
   `<!ENTITY`, searched as bytes in ASCII/UTF-8, UTF-16LE/BE and
   UTF-32LE/BE encodings -> `daticert_xxe`. ElementTree is also built
   with `resolve_entities=False` when the stdlib accepts it (3.13 does
   not); ElementTree/expat does not resolve external entities, and
   internal entities cannot be expanded once DOCTYPE-bearing input is
   refused in all of those encodings, before it reaches the parser.
3. Well-formedness failure -> `daticert_malformed`.
4. Element count > 500 (default) -> `daticert_too_large`.
5. Root local-name != `postacert` -> `daticert_unexpected_root`.

A receipt .eml with no `daticert.xml` part quarantines as
`daticert_not_found` (prototype extension; the generic layer does not
flag it).

## CLI

```
python3 scripts/apt/daticert_parser.py RECEIPTS... --original ORIG.eml
```

Prints the correlation JSON (sorted keys). Exit 0 when every receipt is
`matched` and there are no conflicts; 3 on any quarantined, unmatched or
duplicate-conflict receipt; 2 on usage/IO errors.

## Tests (18, all passing at delivery)

1. Accettazione fixture: every field equals the fixture constant, kind
   `acceptance`, part hash cross-checks.
2. Consegna fixture: kind `delivery`, same riferimento.
3. Correlation: both receipts `matched` to `original.eml`; natural keys
   per derivation; record identical on rerun and on duplicated input.
4. Unmatched: wrong original Message-ID -> `unmatched` +
   `daticert_unmatched_reference`, CLI exit 3; matched CLI exit 0.
5. XXE synthetic (`<!ENTITY xxe SYSTEM "file:///etc/passwd">`):
   quarantined `daticert_xxe`, no file content or path in the record.
   UTF-16LE internal entity (billion-laughs-lite), UTF-16LE external
   `file:///etc/passwd` entity, and UTF-16BE internal entity payloads:
   each quarantined `daticert_xxe`, with no expanded filler and no
   `root:` content in the record.
6. Malformed XML, oversize (small limit) and >500 elements, wrong root,
   unknown tipo, missing-field variants -> respective reason codes.
7. Duplicate conflict: same identificativo, modified daticert bytes ->
   `duplicate_conflict` flagged in receipts and duplicates.
8. Boundary: module under `scripts/apt/`; `process_eml` record for the
   same .eml has no daticert keys/semantics (generic layer stayed opaque).

## NOT RUN

- Real gestore daticert variants, namespaces or tipo vocabulary; the
  complete header-to-tipo mapping (spec section 3: downstream + NOT VERIFIED).
- XSD validation of any daticert payload (no pinned XSD exists).
- Paperless-ngx wiring: no manifest is built, nothing is ingested; the
  correlation record is not yet consumed by `scripts/paperless/manifest.py`.
- S/MIME signature verification of receipts: fixtures are unsigned by
  design; this parser reads transport content only and asserts nothing
  about authenticity, legal effect, or administrative completion.
- Any disposition in the gated APT repository (spec section 0).
