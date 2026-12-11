# EU DSS signature verdict service (issue #97, P1-SIG-02)

Separate, optional JVM service that runs EU DSS validation offline and
maps the first signature's DSS result onto the WF-08 seven-outcome
vocabulary (`valid`, `invalid`, `expired`, `revoked`,
`check-unavailable`, `unverifiable-offline`, `unsigned`; see
`email-pec-signature-ingestion.md` section 3). It is an extension
point next to the #96 clean-room adapter (`scripts/signature/`), not a
replacement wired into ingestion: nothing in the Paperless stack calls
it, and `stacks/signature-dss/compose.yaml` is independent of
`stacks/paperless/` (removing it cannot affect Paperless).

## Architecture

- Code: `services/dss-validator/` - a thin JDK `HttpServer` (no
  framework) over the DSS libraries, built in a multi-stage Dockerfile
  (`maven:3.9-eclipse-temurin-21` build, `eclipse-temurin:21-jre`
  runtime). No Maven is assumed on the host.
- Licence: EU DSS 6.5.1 is LGPL-2.1. This service links DSS via Maven
  dependencies only (`dss-validation`, `dss-cades`, `dss-pades-pdfbox`,
  `dss-policy-jaxb`, plus the runtime implementation artifacts DSS
  requires on the classpath: `dss-utils-apache-commons`,
  `dss-cms-object`, `dss-crl-parser-x509crl`). No DSS source is copied
  into or merged with this repository; the official DSS demonstration
  webapp is intentionally not used.
- Validation mode: offline copy of the certificate verifier (no
  OCSP/CRL/AIA fetching; only revocation data embedded in the document
  itself could be considered), validation level `BASIC_SIGNATURES`,
  DSS default validation policy. One known quirk, handled in code: the
  builder's offline copy installs an empty trust-anchor verifier, so
  the pinned anchors are restored onto it explicitly.
- Report access: the JAXB-backed `SimpleReport` model
  (`getIndication`, `getSubIndication`, `getSigningTime`, validation
  error keys) is read directly. No XML parsing of DSS reports is
  needed, so there is no XXE surface in this service.

### API

- `GET /healthz` -> `ok`
- `POST /validate` - `multipart/form-data`, field `document`, optional
  field `original` (detached content). Body limit 26 MiB.
  Response JSON describes the **first** signature only:

```json
{"verdict":"check-unavailable","wf04_state":"quarantined",
 "reason_codes":["signature_check_unavailable"],
 "dss_indication":"INDETERMINATE","dss_sub_indication":"CERTIFICATE_CHAIN_GENERAL_FAILURE",
 "signer_cert_sha256":"8498dd8c...430","signing_time":"2026-12-11T02:31:02Z",
 "backend":"eu-dss-6.5.1"}
```

`signing_time` is DSS's signing time for the signature. Unless the
signature carries a trusted timestamp/proof of existence, this is the
signer-asserted time: the B1 backdating residual from #96 applies and
is bounded, not fixed, here (see NOT RUN).

## Trust anchors (pinned, change-controlled)

- Anchors are operator-supplied X.509 certificates (PEM bundle or DER)
  placed in `stacks/signature-dss/trust-anchors/`, mounted read-only at
  `/anchors`, loaded once at boot from `DSS_TRUST_ANCHOR_DIR`. Boot logs
  print each anchor's SHA-256 fingerprint and subject, never key
  material.
- **No anchors are bundled** in the image or this repository
  (template directory with a README only). Real anchors are local,
  uncommitted operator state, changed only through review; restarting
  the service applies a change.
- No anchor configured (empty/missing directory): every signed
  document is `unverifiable-offline`, never `valid`. Unsigned
  documents stay `unsigned`.

## Verdict mapping: DSS -> WF-08

Applied in this precedence order (`VerdictMapper`):

| Condition | WF-08 outcome |
|---|---|
| No signatures in document (`NO_SIGNATURE_FOUND` / count 0), or DSS cannot recognise the format and no signature is claimed (no CMS SignedData OID, no PDF `/ByteRange`) | `unsigned` |
| Signed document but no trust anchor configured | `unverifiable-offline` |
| SubIndication `REVOKED`, `REVOKED_NO_POE`, `REVOKED_CA_NO_POE` | `revoked` |
| SubIndication `EXPIRED`, `NOT_YET_VALID` | `expired` |
| Claimed signing time outside signing-certificate validity (DSS error `BBB_SAV_ISQPSTWSCVR_ANS`), even if the overall indication is masked by missing revocation data | `expired` |
| SubIndication `HASH_FAILURE`, `SIG_CRYPTO_FAILURE`, `FORMAT_FAILURE`, `SIGNED_DATA_NOT_FOUND`, `NO_SIGNING_CERTIFICATE_FOUND`; or indication `FAILED`/`TOTAL_FAILED` with no more specific mapping; or DSS rejects a claimed signature outright | `invalid` |
| SubIndication `NO_CERTIFICATE_CHAIN_FOUND`, `NO_CERTIFICATE_CHAIN_FOUND_NO_POE` (chain does not reach a pinned anchor) | `unverifiable-offline` |
| SubIndication `NO_POE`, `TRY_LATER`, `OUT_OF_BOUNDS_NOT_REVOKED`, `OUT_OF_BOUNDS_NO_POE`, `REVOCATION_OUT_OF_BOUNDS_NO_POE` (revocation/proof-of-existence unavailable offline) | `check-unavailable` |
| Indication `INDETERMINATE` with any other sub-indication (observed in practice: `CERTIFICATE_CHAIN_GENERAL_FAILURE` when revocation data is missing, DSS error `BBB_XCV_IRDPFC_ANS`) | `check-unavailable` |
| Indication `PASSED` / `TOTAL_PASSED` with anchors configured | `valid` |

WF-04 state/reason codes follow WF-08 section 3 exactly (`valid` and
`unsigned` -> `accepted`, everything else -> `quarantined` with the
matching `signature_*` code).

Measured surprises (binding for future work):

1. Under the DSS default policy, missing revocation data does **not**
   surface as `NO_POE`; DSS reports
   `INDETERMINATE / CERTIFICATE_CHAIN_GENERAL_FAILURE` with error
   `BBB_XCV_IRDPFC_ANS` ("No revocation data found"). The mapping
   above routes that to `check-unavailable`.
2. A CRL embedded into the CMS `SignedData` by the test fixture was
   **not** picked up by the offline verifier copy: the CRL-bearing
   fixture returned the same `check-unavailable` as without the CRL.
   Reaching `valid` offline therefore needs embedded revocation data
   in a form the offline copy accepts (for example DSS/PAdES LTV
   structures), which is NOT RUN below.
3. The flipped byte in the tampered fixture fell inside the embedded
   signer certificate, so DSS extracted a different (corrupted) signer
   certificate (different `signer_cert_sha256`) and still concluded
   `TOTAL_FAILED / SIG_CRYPTO_FAILURE` -> `invalid`.

## Runbook

```sh
# pin anchors (operator state, never committed): files in stacks/signature-dss/trust-anchors/
docker compose -f stacks/signature-dss/compose.yaml build
docker compose -f stacks/signature-dss/compose.yaml up -d
curl -s http://127.0.0.1:18090/healthz
curl -s -F document=@signed.pdf http://127.0.0.1:18090/validate
curl -s -F document=@detached.p7s -F original=@original.txt http://127.0.0.1:18090/validate
docker compose -f stacks/signature-dss/compose.yaml logs -f
docker compose -f stacks/signature-dss/compose.yaml down
```

Container properties (compose): loopback-only `127.0.0.1:18090:8080`,
`mem_limit 1024m`, read-only rootfs with `tmpfs /tmp`, all capabilities
dropped, anchor directory mounted read-only, no extra networks.
Config is via `stacks/signature-dss/.env` (see `.env.example`):
`DSS_PORT`, `DSS_TRUST_ANCHOR_DIR`. Per-request DSS validation errors
and warnings are logged (`dss-validation-error key=... value=...`).

## Measured evidence (disposable run, 2026-12-11)

Host: JDK 21 present but no Maven on host; Docker 26.1.5. Build inside
`maven:3.9-eclipse-temurin-21`. First (cold, dependencies downloaded)
build attempt failed on two compile errors of this service, fixed;
the first successful build took 2m31s wall including dependency
download, subsequent rebuilds ~40s. Final image
`signature-dss-validator:0.1.0` (id `a677dc4123c2`, 340 MB).
Fixtures: synthetic CA (`ca.crt` sha256
`17323487fe788984357f3d3ac1611cda3e2cbc6cbc3ee122532b0369fa4397c8`),
signer (sha256 `8498dd8ca911401f90bcd15765c4c195847b622e280d7e4259a5aec16fa0a430`),
expired signer (2020-2021), generated with openssl following the #96
fixture approach; PAdES signed with the #96 pyHanko venv. Fixture
sha256: attached.p7m `81f2bb1966546fa8d1b6843d1ff7c1e1de6f0e8c85aeae0c040645b840f51605`,
attached-crl.p7m `f8d688d617fd3f801afc9fec05949e36a70f940d61fc4f49308aa4b003039af6`,
tampered.p7m `62bc8d0f2754074daa8e014cc327aa9c36ec174fffcff703ab771035b625d766`,
expired.p7m `c2f1c3f08271b2b487c944a00663075b8c6c26a069f7a7ef1fb2c5d010dcabb7`,
expired-crl.p7m `29fecd75ab02113e264d41a22d0a378b35a208287418fe88c16b7857f8c3ae9b`,
signed.pdf `2043853123296f8d78b475a01b211cbb49c731b57295b219238d7df081bda7b3`,
unsigned.txt `505c01e7b5dde1035b91dcc8e8b056d4259079dbf5e468d7251ab5a8d5ed1ec7`.

With the synthetic CA pinned as the only anchor:

| Fixture | Verdict | DSS indication / sub-indication |
|---|---|---|
| attached.p7m (CMS, chain to pinned CA, no revocation data) | `check-unavailable` | INDETERMINATE / CERTIFICATE_CHAIN_GENERAL_FAILURE |
| attached-crl.p7m (same, CRL embedded in CMS) | `check-unavailable` | INDETERMINATE / CERTIFICATE_CHAIN_GENERAL_FAILURE |
| tampered.p7m (one byte flipped) | `invalid` | TOTAL_FAILED / SIG_CRYPTO_FAILURE |
| expired.p7m (signer cert 2020-2021) | `expired` | INDETERMINATE / CERTIFICATE_CHAIN_GENERAL_FAILURE + `BBB_SAV_ISQPSTWSCVR_ANS` |
| expired-crl.p7m (same, CRL embedded) | `expired` | same as expired.p7m |
| signed.pdf (PAdES via pyHanko) | `check-unavailable` | INDETERMINATE / CERTIFICATE_CHAIN_GENERAL_FAILURE |
| unsigned.txt | `unsigned` | - (no signature claimed) |

`valid` was **not observed** in this run: no fixture carried
revocation data in a form the offline verifier accepts, so DSS never
concluded `PASSED`. The `valid` mapping above is implemented but
undemonstrated by these fixtures.

Without anchors (empty anchor directory, service restarted):

| Fixture | Verdict |
|---|---|
| attached.p7m / expired.p7m / signed.pdf | `unverifiable-offline` (DSS: INDETERMINATE / NO_CERTIFICATE_CHAIN_FOUND) |
| tampered.p7m | `unverifiable-offline` (no-anchor precedence over DSS `TOTAL_FAILED / SIG_CRYPTO_FAILURE`) |
| unsigned.txt | `unsigned` |

No signed fixture returned `valid` without anchors, as required.
Cleanup after recording: containers and network removed
(`docker compose down`), image left in place, temporary fixtures,
keys and pinned synthetic anchor deleted, no anchor files remain in
the repository.

## NOT RUN

- Real trust lists / EU trusted-list anchors, qualified certificates,
  production wiring into Paperless ingestion.
- Online OCSP/CRL/AIA fetching (disabled by design; `valid` via
  embedded LTV/revocation data in an accepted form also NOT RUN - see
  surprise 2).
- ASiC-E / XAdES containers, detached-content round trip via
  `original` against a live fixture (code path present, not exercised
  in this run), multi-signature documents (only the first signature
  is reported).
- LTV/timestamp authority validation and the B1 trusted-timestamp fix
  path: `signing_time` remains signer-asserted where no timestamp is
  present.
- Revoked-certificate fixture (`revoked` mapping implemented from the
  DSS enum, not demonstrated with a revoked signer).
