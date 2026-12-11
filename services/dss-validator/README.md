# dss-validator

Thin, optional, offline EU DSS verdict service (issue #97, P1-SIG-02).
See `docs/document-intelligence/dss-service.md` for architecture, the
verdict mapping table, runbook, and measured evidence.

Licence note: EU DSS 6.5.1 is LGPL-2.1. This service links the DSS
libraries via Maven dependencies only (`dss-validation`, `dss-cades`,
`dss-pades-pdfbox`, `dss-policy-jaxb`); no DSS source is copied into or
merged with this repository.

## API

- `GET /healthz` -> `ok`
- `POST /validate` (multipart/form-data, field `document`, optional
  field `original` for detached content) -> JSON verdict for the first
  signature: `verdict`, `wf04_state`, `reason_codes[]`,
  `dss_indication`, `dss_sub_indication`, `signer_cert_sha256`,
  `signing_time`, `backend`.

## Run

```sh
docker compose -f stacks/signature-dss/compose.yaml build
docker compose -f stacks/signature-dss/compose.yaml up -d
curl -F document=@file.pdf http://127.0.0.1:18090/validate
```

Trust anchors are pinned at boot from `DSS_TRUST_ANCHOR_DIR` (PEM/DER
certificates mounted read-only). No anchor configured means signed
documents are always `unverifiable-offline`, never `valid`. OCSP/CRL
fetching is disabled (offline copy of the verifier).
