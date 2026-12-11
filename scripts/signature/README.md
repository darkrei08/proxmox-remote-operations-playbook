# Signature verdict adapter (prototype, advisory only)

Clean-room implementation of the WF-08 signature verdict vocabulary
(`docs/document-intelligence/email-pec-signature-ingestion.md`, section 3).
Extension point only: no production enforcement, nothing is accepted or
quarantined by this code. Assessment: `docs/document-intelligence/paperless-esig-assessment.md`.

## API

```python
from verdict_adapter import verdict

v = verdict(path_or_bytes,
            trust_anchors=None,          # PEM/DER bytes, paths, or certs
            revoked_serials=None,        # hex strings or ints (input port)
            revocation_unreachable=False,  # or revocation_status="unreachable"
            signing_time=None,           # datetime or ISO string
            detached_content=None)       # required only for detached CMS
# v.outcome, v.wf04_state, v.reason_codes, v.signer_cert_sha256,
# v.signer_cert_serial, v.signing_time, v.backend, v.detail
```

## Mapping (precedence)

unsigned (no signature present) > invalid (crypto) > expired (at signing
time) > revoked (supplied serial set) > check-unavailable (unreachable
input port) > unverifiable-offline (no trust anchor) > valid.

`valid` requires: cryptographic verification OK **and** chain validation
to a supplied trust anchor at signing time. No anchor, no `valid`, ever.

## Backends

- Signed PDF (PAdES): pyHanko, MIT, pinned `pyhanko==0.38.2`.
- CMS SignedData (`.p7m`/`.p7s`, DER or PEM): `openssl cms -verify`
  (crypto, `-noverify`) plus `openssl verify -attime` (chain), via subprocess.
- Detached CMS without supplied content: `unverifiable-offline`
  (content is validation material; prototype limitation).

## Prototype limits (honest)

- Revocation is a caller-supplied input port. Real OCSP/CRL fetching is
  ticket #97 (DSS service), NOT RUN here.
- CMS `signingTime` is signer-asserted (it is inside the signed
  attributes, so tampering breaks the signature, but it is not a trusted
  timestamp). No LTV/timestamp validation in this prototype.
- ASiC-E/XAdES containers are NOT RUN.

## Run

```sh
python3 -m unittest discover tests/signature
python3 scripts/signature/verdict_adapter.py FILE --trust-anchor ca.crt
```
