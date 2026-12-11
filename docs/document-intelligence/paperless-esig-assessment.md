# paperless-esig compatibility assessment (P1-SIG-01, issue #96)

**Verdict: DO NOT ADOPT the code. Build (only) the clean-room verdict
adapter in `scripts/signature/`; defer real revocation/trust services to
ticket #97 (DSS).** No production enforcement is introduced by this work.

## 1. Licence review (re-verified 2026-12-11)

Evidence commands run in this worktree on 2026-12-11:

```sh
gh repo view Exerra/paperless-esig --json licenseInfo,pushedAt,stargazerCount,isFork,url
# {"isFork":false,"licenseInfo":null,"pushedAt":"2026-08-13T10:57:40Z",
#  "stargazerCount":6,"url":"https://github.com/Exerra/paperless-esig"}
gh api repos/Exerra/paperless-esig/license
# {"message":"Not Found", ..., "status":"404"}
```

Findings, unchanged from chief verification and from the licence
register (`docs/document-intelligence/licence-register.md` line 43,
which already states this correctly and is therefore **not edited**):

- `licenseInfo=null`, `GET /license` returns 404, not a fork, 6 stars,
  `pushedAt 2026-08-13`, no release. **No licence grant exists; all
  rights are reserved by default.** Web claims of GPL-3.0 are
  unverified: there is no `LICENSE` file for GitHub to detect.
- Register policy: "Exclude unlicensed repositories from adoption
  until explicit permission is established." That is the operative
  rule; the repository is **BLOCKED**, not adoptable as a service,
  library, or copy source.

### Clean-room statement (what was actually inspected)

Inspected, for capability facts only: GitHub repository metadata
(`gh repo view`), the licence-endpoint 404 above, and the upstream
project **README** (`gh api repos/Exerra/paperless-esig/readme`).
**No source file was read, cloned, or copied**, and no code, text, or
structure from that repository appears in this work. The adapter in
`scripts/signature/verdict_adapter.py` was written from the WF-08
vocabulary (section 3 below), the pyHanko/openssl public APIs of the
installed packages, and the README-level capability facts quoted in
section 2. This is a provisional policy assessment, not legal advice;
permission from the upstream author would reopen the question.

## 2. Capability gap vs WF-08

Upstream README facts: ASiC-E (`.edoc/.asice/.bdoc/.adoc`, XAdES
inside) and CAdES `.p7m` are parsed to a PDF rendition; PAdES PDFs keep
their signature; signing time, signer certificate, chain, and OCSP
*presence* are exposed as metadata; detached `.p7s` is detected and
rejected. Crucially, in the README's own words verification is offline
only: it proves digest and signature value consistency with the signer
certificate and **does not validate trust chains, revocation status,
or timestamps**.

WF-08 (`email-pec-signature-ingestion.md` section 3) requires seven
outcomes with distinct WF-04 states. Gap table:

| WF-08 outcome | Meaning | paperless-esig (README) | Gap |
|---|---|---|---|
| `valid` | Chain valid at signing time, digest OK, no revocation evidence | Digest + signature value offline only | **Cannot map 1:1**: no chain-to-trusted-anchor check; its "verified" is not WF-08 `valid` |
| `invalid` | Digest/signature/chain failure, tampered content | Digest mismatch detectable | Partial: no chain-failure case exists to map |
| `expired` | Signing time outside cert validity, no trusted timestamp/LTV | Signing time extracted, timestamp *presence* shown | No expiry verdict; no trusted-timestamp validation |
| `revoked` | Positively listed revoked (definitive) | OCSP presence only, no status fetch | **Missing** |
| `check-unavailable` | OCSP/CRL unreachable/stale (retryable, distinct from revoked) | No revocation fetch at all | **Missing**; conflating absence with revoked would violate WF-08 retry semantics |
| `unverifiable-offline` | No pinned trust anchor/material | No trust-anchor concept | **Missing** |
| `unsigned` | No signature present/claimed | Parser only fires on signed formats | Compatible in principle |

Conclusion: even if the licence allowed it, upstream's offline-crypto
"valid" must never be translated into WF-08 `valid` (chain-valid-at-
signing-time). Compatibility verdict: **incompatible as a verdict
source**; at most a rendition extractor if licenced, which it is not.

## 3. Clean-room adapter design

`scripts/signature/verdict_adapter.py` (stdlib + pyHanko + openssl CLI):

```python
verdict(file_bytes_or_path, *, trust_anchors=None, revoked_serials=None,
        revocation_unreachable=False, revocation_status=None,
        signing_time=None, detached_content=None)
  -> Verdict{outcome, wf04_state, reason_codes, signer_cert_sha256,
             signer_cert_serial, signing_time, backend, detail}
```

- **Format sniff**: `%PDF` with `/ByteRange`+`/Sig` -> pyHanko PAdES;
  CMS SignedData OID (`1.2.840.113549.1.7.2`) or PEM PKCS7/CMS ->
  openssl CMS; otherwise `unsigned` (only when no signature is
  present/claimed). If pyHanko is absent, a signed PDF yields
  `unverifiable-offline`, never `valid`.
- **Crypto before chain**: CMS uses `openssl cms -verify -noverify`
  (digest/signature/content); chain uses `openssl verify -CAfile
  <supplied anchors> [-attime signing_time]`. PAdES uses pyHanko
  `validate_pdf_signature` with `ValidationContext(trust_roots=
  supplied, allow_fetching=False)` — empty roots, never the OS store,
  when no anchor is supplied.
- **Precedence**: crypto-invalid > expired-at-signing-time > revoked
  (supplied set) > check-unavailable (unreachable input port) >
  unverifiable-offline (no anchor) > valid. WF-04 mapping per section 3:
  `valid`/`unsigned` -> `accepted`; all others -> `quarantined` with
  `signature_invalid|_expired|_revoked|_check_unavailable|_unverifiable_offline`.
- **`valid` invariant**: returned only when crypto passes, the chain
  validates to a supplied trust anchor at signing time, the cert is
  inside its validity window, the serial is not revoked, and
  revocation is not flagged unreachable.
  **Security review B1 (8e3703c7):** the signing time used for the
  validity-window and chain checks is signer-asserted (CMS
  `signingTime`) or signer-reported (PAdES), not a trusted timestamp.
  A key holder signing with an expired-now certificate can backdate
  it into the validity window and still reach `valid`; expiry is
  therefore proven only for honestly-dated signatures. Fiduciary use
  requires a trusted timestamp / DSS validation (#97) or evaluating
  at `now`; until then this adapter is advisory-only. Related sniff
  limit: malformed/unknown signed-looking files can degrade to
  `unsigned` (WF-08 `accepted`) - never `valid`, but a consumer on
  expected-signed inputs must treat unknown containers as
  quarantined, not unsigned.
- **Prototype honesty**: revocation is a caller-supplied input port
  (`revoked_serials`, `revocation_unreachable`/`revocation_status=
  "unreachable"`); real OCSP/CRL is DSS ticket #97, NOT RUN. CMS
  `signingTime` is signer-asserted, not a trusted timestamp. Detached
  CMS without `detached_content` -> `unverifiable-offline` (missing
  validation material). Advisory only; no ingestion path consumes it.

Dependencies: pyHanko **0.38.2** (MIT, register-pinned tag; resolved
with `pyhanko-certvalidator 0.33.1`) installed in a throwaway venv at
`/tmp/sig96-venv` for tests; openssl CLI 3.5.10 via subprocess.

## 4. Fixtures and test results (2026-12-11)

Environment: Python 3.13.5, OpenSSL 3.5.10. Fixtures are synthetic,
generated in temp dirs by `tests/signature/test_verdict_adapter.py`
(test CA + signer with `nonRepudiation`; expired signer via
`openssl x509 -not_before 20200101000000Z -not_after 20210101000000Z`).

| Outcome | Covered by | Result |
|---|---|---|
| `valid` | CMS attached + anchor; CMS detached + content; PAdES + anchor | PROVEN |
| `invalid` | Detached content mismatch; tampered attached `.p7m`; tampered PAdES byte | PROVEN |
| `expired` | Expired-cert fixture (2020-2021 cert, signed now); signing-time input beyond notAfter | PROVEN for honestly-dated signatures (B1 backdating limit above) |
| `revoked` | `revoked_serials` input port (CMS + PAdES); precedence over unreachable | PROVEN (input port only) |
| `check-unavailable` | `revocation_unreachable=True` and `revocation_status="unreachable"` (CMS + PAdES) | PROVEN (input port only) |
| `unverifiable-offline` | No trust anchor (CMS + PAdES); detached without content | PROVEN |
| `unsigned` | Plain text; unsigned minimal PDF | PROVEN |

Runs:

- `python3 -m unittest discover tests/signature` (system Python, no
  pyHanko): **20 tests, OK, 5 skipped** — the 5 PAdES tests skip with
  "PAdES NOT RUN" because pyHanko is not installed system-wide.
- `/tmp/sig96-venv/bin/python -m unittest discover tests/signature`
  (pyhanko 0.38.2): **20 tests, OK** (0 skipped).
- CLI demo: `verdict_adapter.py doc.p7m --trust-anchor ca.crt` ->
  `{"outcome": "valid", "backend": "openssl-cms", ...}`; plain text ->
  `{"outcome": "unsigned", "backend": "sniff", ...}`.

## 5. NOT RUN

ASiC-E/XAdES containers; real trust anchors and LTV/timestamp
validation; real OCSP/CRL revocation (ticket #97, DSS service);
BER/indefinite-length CMS variants; production enforcement
(explicitly out of scope); uptake by any ingestion path.
