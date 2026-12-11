# Trust anchors (template directory - no real anchors here)

This directory intentionally contains **no certificates**. It is the
mount point for pinned trust anchors, mounted read-only at `/anchors`
in the container (`DSS_TRUST_ANCHOR_DIR=/anchors`).

## How to pin an anchor (change-controlled, config only)

1. Obtain the anchor certificate(s) (for example a root CA certificate
   from an official trust list) through the operator's normal,
   reviewed channel. Never download anchors into this directory with
   an unreviewed one-liner as part of normal operation.
2. Place PEM (`.pem`/`.crt`) or DER (`.cer`/`.der`) X.509 certificate
   files here. A single `.pem` may contain a bundle (multiple blocks).
   Keep real anchors out of git: this README is committed, anchor
   certificates are operator-supplied local state.
3. Restart the service (`docker compose ... restart dss-validator`).
   Anchors are loaded once at boot; the boot log prints each anchor's
   SHA-256 fingerprint and subject (`trust-anchor sha256=...`), and
   nothing else about the key material.
4. Verify: `GET /healthz` returns `ok`, and a document signed under a
   chain to a pinned anchor stops returning `unverifiable-offline`.

## Semantics

- No anchor file (empty directory): signed documents are always
  `unverifiable-offline`, never `valid`. Unsigned documents stay
  `unsigned`.
- Anchors are the only trust root configured. Revocation data is never
  fetched online (offline verifier copy): no OCSP, CRL, or AIA requests
  leave the container.
- Changing this directory is a trust-policy change: review it like a
  configuration change, record what was pinned and why, and restart to
  apply. Removing a file and restarting revokes that trust.
