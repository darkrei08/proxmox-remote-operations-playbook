# scripts/paperless - WF-04 manifests + WF-07 provenance library

Tested Python library implementing issue #90 (V0-3): the WF-04 document
ingestion manifest contract and the WF-07 hash/provenance/idempotency
standard, exactly as specified in
`docs/document-intelligence/ingestion-contract.md` and
`docs/document-intelligence/provenance-standard.md`.

## What it provides

- `validate_manifest(obj)` - JSON Schema (draft 2020-12) validation of a
  v1 manifest plus the semantic natural-key rules, mapping failures to
  quarantine reason codes (fail-closed).
- `nt1_normalize(text)` - NT-1 canonical text (U+000C form feed preserved
  as the page separator).
- `cj1_encode(obj)` - CJ-1 canonical JSON (sorted keys, no whitespace,
  floats forbidden).
- `framed_digest(domain, parts)` and `cache_key_v1(...)` - the WF-07
  framing grammar and the `cache:v1` key (no boundary component in the
  key; cache isolation is separate stores per deployment).
- `document_identity(...)`, `classify_relation(...)` - NEW / DUPLICATE /
  REVISION / RESCAN lineage classification from WF-04 fields only.
- `IngestLedger` - persistent sqlite ledger; duplicate registration is a
  no-op, invalid manifests never create entries.

## CLI

```sh
python3 scripts/paperless/manifest.py validate <manifest.json>   # exit 0 valid, 2 quarantined
python3 scripts/paperless/manifest.py register <ledger-db> <manifest.json>
python3 scripts/paperless/manifest.py --help
```

## Dependency

`jsonschema` (verified installed on this host) plus the Python standard
library. No other dependencies.

## Integration point (future ticket)

A Paperless pre-consume/consumer hook would call `validate_manifest`
before consumption and `IngestLedger.register` to record the decision;
a QUARANTINE outcome maps to the beside-Paperless `failure_state:
quarantined`. This change does NOT wire that hook.

NOT RUN: live Paperless consumer wiring (future ticket); stack boot is
not part of this change. Synthetic data only.

Tests: `python3 tests/paperless/test_manifest.py` or
`python3 -m unittest discover -s tests/paperless`.
