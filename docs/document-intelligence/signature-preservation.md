# P7M/CAdES preservation and signed-document provenance

**Status:** Implemented beside-Paperless prototype (issue #98, P1-SIG-03),
stacked on the #96 verdict adapter. **Evidence:** 14 new tests
(`tests/signature/test_preserve_p7m.py`) plus the 20 adapter tests still
green, on synthetic openssl fixtures only. **NOT RUN:** see the NOT RUN
section; nothing here talks to Paperless.

## 1. Flow

Preservation is not acceptance. The received bytes survive verbatim
whatever the verdict; the verdict only decides where the extracted
payload lives and which WF-04 state beside Paperless the document is in.

```
  IN.p7m (read-only, never modified)
      |
      v
  [1] PRESERVE   sha256 = source identity (basis original_file)
      |          copy bytes verbatim -> out/preserved/<sha256>.p7m
      |          (already present with same hash -> reused, no-op)
      v
  [2] VERIFY     verdict_adapter.verdict() (#96, reused, not duplicated)
      |          crypto + chain to caller anchors + expiry/revocation ports
      v
  [3] EXTRACT    attached: openssl cms -verify -noverify output
      |          detached: supplied --original bytes, verbatim
      |          none extractable -> derived_path null, never fabricated
      v
  [4] ROUTE      accepted    -> out/derived/<payload_sha256>.bin
      |          quarantined -> out/derived-quarantined/<payload_sha256>.bin
      v
  [5] RECORD     WF-07-shaped JSON -> out/provenance/<record_sha256>.json
                 (canonical JSON, sorted keys; sha256 = citation-chain link)
```

Payload extraction honesty rules:

- Attached extraction uses `openssl cms -verify -binary -noverify`:
  the signature/digest check is openssl's, the chain is the adapter
  verdict's. When verification fails but openssl still emits non-empty
  content (tampered embedded payload), those bytes are kept as
  **unverified recovered payload** under `derived-quarantined/`, and the
  record's `extraction` block says `verified: false` with the openssl
  exit code. Empty output on failure means no payload.
- Detached payload bytes are the caller-supplied original, verbatim;
  the adapter verdict is what judges them. Without an original there
  is no payload and the verdict is `unverifiable-offline`.
- Payload bytes are written whenever extractable, accepted or not:
  quarantined payloads are evidence, kept apart, never promoted.

## 2. API and CLI

```python
from preserve_p7m import preserve

rec = preserve("IN.p7m", out_dir="out/", anchors=[ca_pem],
               detached_original_path="ORIG",       # detached CMS only
               revoked_serials=None, revocation_status=None)
# rec.record (dict), rec.record_sha256, rec.preserved_path,
# rec.derived_path | None, rec.payload_sha256, rec.outcome,
# rec.wf04_state, rec.reason_codes, rec.reused, rec.preserved_reused
```

```sh
python3 scripts/signature/preserve_p7m.py IN.p7m --out DIR \
    [--original ORIG] [--anchors PEM ...] \
    [--revoked-serial HEX ...] [--revocation-status unreachable]
```

Stdout prints the record JSON plus envelope fields `record_sha256`,
`reused`, `preserved_reused` (these three are **outside** the hashed
record). Exit codes: `0` accepted, `3` quarantined, `2` usage/IO error
(missing input, original or anchor). Signature outcomes never raise.

Idempotency: a second run with identical source, detached original,
verdict inputs and verdict reuses the existing preserved copy and the
existing record (same `record_sha256`, no duplicate files). Matching
is on every record field except `created_at`; the first run's record
file is immutable and is returned as-is.

## 3. Provenance record

WF-07 `transforms[]` shape (section 2 of `provenance-standard.md`),
adapted to this processor. File content is exactly the canonical JSON
(sorted keys, compact separators, `ensure_ascii=false`, NFC strings,
no floats) of the record **without** envelope fields; the filename is
the SHA-256 of those bytes, so an auditor recomputes the link from the
file alone. `validation_context` pins the exact verdict inputs (anchor
DER fingerprints, revoked serials as supplied, revocation status) so
reuse matching and later re-verification see the same basis.

Example below is real output from a synthetic-fixture test run
(hashes truncated for print):

```json
{
  "record_kind": "signature-preservation",
  "source": {"kind": "original_file", "sha256": "9b429ffc…", "size_bytes": 2378, "filename": "attached.p7m"},
  "detached_original": null,
  "verdict": {"outcome": "valid", "wf04_state": "accepted", "reason_codes": [],
              "backend": "openssl-cms", "signer_cert_sha256": "4e7174a6…",
              "signing_time": "2026-12-11T02:54:47+00:00"},
  "validation_context": {"anchors_sha256": ["57308796…"], "revoked_serials": [], "revocation_status": null},
  "transforms": [
    {"step_id": "preserve-copy", "tool": {"name": "preserve_p7m", "version": "1"},
     "inputs": [{"kind": "original_file", "hash": "9b429ffc…"}],
     "outputs": [{"kind": "preserved_copy", "hash": "9b429ffc…"}], "processing_status": "complete"},
    {"step_id": "extract-payload", "tool": {"name": "preserve_p7m", "version": "1"},
     "inputs": [{"kind": "original_file", "hash": "9b429ffc…"}],
     "outputs": [{"kind": "extracted_payload", "hash": "a203f1d5…"}],
     "extraction": {"method": "openssl-cms-verify-noverify-attached", "openssl_exit_code": 0, "verified": true},
     "processing_status": "complete"}],
  "parents": ["9b429ffc…"],
  "preserved_path": "preserved/9b429ffc….p7m",
  "derived_path": "derived/a203f1d5….bin",
  "created_at": "2026-12-11T02:55:48.490143+00:00"
}
```

Paths in the record are relative to `out_dir` (portable across moves);
the returned `PreservationRecord` carries absolute `Path` objects.

## 4. Verdict -> state mapping

Reused verbatim from the adapter (WF-08 section 3); this module adds
no mapping of its own. `reason_codes` are the WF-08 `signature_*`
names; `scripts/paperless/manifest.py` defines no signature codes of
its own, so none are invented here.

| Verdict outcome | WF-04 state | Reason code | Payload location |
|---|---|---|---|
| `valid` | accepted | - | `derived/` |
| `unsigned` | accepted | - | `derived/` if extractable (CMS processor: normally none) |
| `invalid` | quarantined | `signature_invalid` | `derived-quarantined/` |
| `expired` | quarantined | `signature_expired` | `derived-quarantined/` |
| `revoked` | quarantined | `signature_revoked` | `derived-quarantined/` |
| `check-unavailable` | quarantined | `signature_check_unavailable` | `derived-quarantined/` |
| `unverifiable-offline` | quarantined | `signature_unverifiable_offline` | `derived-quarantined/` |

Every outcome above is covered by a test scenario in
`test_preserve_p7m.py` (valid, invalid tampered, invalid wrong
detached original, unverifiable-offline with and without anchor,
expired, revoked, check-unavailable, unsigned).

## 5. B1 limitation (carried from #96)

CMS `signingTime` is signer-asserted: it sits inside the signed
attributes, so tampering with it breaks the signature, but it is not
a trusted timestamp. Expiry is judged at that asserted time, so a
backdated `signingTime` on a since-expired certificate is a known
prototype limit (B1). Until the DSS service (#97) supplies trusted
timestamps/LTV, every verdict here is **advisory**, and fiduciary use
must not treat `valid` as definitive.

## 6. Limits of this prototype

- CLI/library handle CMS SignedData (`.p7m`/`.p7s`) only. PAdES
  verdicts exist in the adapter, but PAdES payload extraction is not
  part of this processor.
- Source and payload bytes are held in memory (adapter loads them
  too); no streaming/size cap. Fine for prototypes, not for ingest.
- Revocation is a caller-supplied input port
  (`revoked_serials` / `revocation_status="unreachable"`); no
  OCSP/CRL fetching happens here.
- The first signer matched by the adapter supplies the recorded
  signer fields; multi-signer semantics are NOT RUN.

## NOT RUN

ASiC/XAdES containers; real (institutional) trust anchors and real
signed documents; Paperless ingest wiring (this is beside-Paperless
only: no manifest emission, no tags, no API calls); multi-signer
documents; trusted timestamps/LTV (DSS #97); OCSP/CRL fetching;
large-file streaming. The fixture certs are synthetic
(`example.test`) and prove plumbing, not institutional validity.
