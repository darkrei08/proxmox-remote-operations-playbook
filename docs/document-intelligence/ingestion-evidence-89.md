# #89 V0-2 ingestion evidence: byte-identical originals, retained mail

Consolidated record for issue #89 acceptance. Synthetic fixtures only.
Prior stack-measured runs are the evidence; the static check on this
branch re-verifies those records without booting Docker. Nothing here
claims a live drill on this branch.

## Acceptance criteria

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Directory, API, and mail-rule paths consume synthetic documents | PASS (prior runs) | PR #121 `d1778da` (directory + API + GreenMail attachment); PR #140 `c8a14c5` (30 `.eml` via Tika/Gotenberg override); PR #163 `6fcd6b7` (IMAP mail rule, 17/17) |
| 2 | Consumed originals byte-identical, proven by before/after hash | PASS (prior runs) | Hash table below |
| 3 | Email original retained on server per WF-08 native behaviour | PASS (prior run, mark-read only) | PR #163: same UID, `BODY.PEEK[]` pre == post, flags `()` -> `(\Seen)`, no duplicate on second trigger |

## Hashes (SHA-256, before == after)

| Path | Fixture | Before (host/manifest) | After (stored/API) |
|---|---|---|---|
| Directory | `smoke-born_digital-it-1.txt` | `cb772e7baad61e47251a0cee96913fbccb718c59776d8487cbc455555b1e9126` | host == API checksum == in-container `sha256sum` of stored original (PR #121) |
| API upload | `smoke-born_digital-en-1.txt` | `8d9d022d38ccb310f0f21360ea0c021e32060d108813482db2f5d0bfb3e5183a` | same triple agreement; `POST /api/documents/post_document/` HTTP 200 (PR #121) |
| Mail attachment | `synth-attachment-89.txt` | `18bfd79816fd144e872f28cf78d619e2bebeea5e24e74112c9ce802e14f0f4db` | API `versions[0].checksum` identical (PR #163 JSON) |
| `.eml` (sample) | `full-email_eml-it-01.eml` | `9c52ee41c142b2013c23ab52a9a57953c3b703dabe7a29118ac2630fff654db6` | 30/30 stored originals matched host fixture hashes (PR #140) |
| Mail retention | IMAP message, UID 1 | `BODY.PEEK[]` `1dd9c4809450ecbc51aecef55d4f870aa4af70dde72b3252a2731b54fb7d3830` | identical hash post-processing; flags `()` -> `(\Seen)` (PR #163) |

Note on the consumption directory: Paperless removes the consumed
file from the consumption directory after successful ingestion and
keeps the original in the `media` volume. Byte-identical applies to
the stored original, not to a file left behind in `consume/`.

## Configuration as run

- Consumption dir: `stacks/paperless/compose.yaml` bind-mounts
  `./consume:/usr/src/paperless/consume` (read/write; required, the
  consumer unlinks the input after success). Superseded by STAB-FU
  #233: per-deployment `consume/<project>` or explicit
  `PAPERLESS_CONSUME_DIR` (see `benchmarks/consume-isolation-233-evidence.md`).
- Mail rule (disposable GreenMail only, `compose.mailtest.yaml`):
  account `imap_security=1` (no encryption, loopback/private network
  only), rule `action=3` (mark as read, do not process read mails),
  `attachment_type=1`, `consumption_scope=1` (attachments only),
  folder `INBOX`. Created via API by
  `benchmarks/imap_mail_rule_check.py`; the full record, secrets
  redacted, is `benchmarks/mail-rule-imap-evidence.json`.
- API: native `POST /api/documents/post_document/`; no override.

## This branch: static check, no live drill

```bash
python3 benchmarks/verify_ingestion_hashes_89.py   # 12/12 PASS, exit 0
python3 -m unittest discover -s tests/paperless    # see run record
```

The script checks manifest hashes for the fixtures above, internal
agreement of the PR #163 JSON record, and the consumption mount.

- Static record check: PASS (exit 0).
- Live consume drill on this branch: NOT RUN / NOT VERIFIED. No Docker
  stack was started for this consolidation (resource discipline);
  criterion status above rests on the merged PR #121/#140/#163
  stack-measured records.
- Real mailbox providers, TLS/OAuth2, and destructive mail actions
  (delete/move/flag/tag): NOT VERIFIED. Operator/deployment choices,
  per PR #163.

## Sources

- [Ingestion evidence (2026-12-10 run)](../../benchmarks/ingestion-evidence.md)
- [Email evidence, 30/30 `.eml`](../../benchmarks/email-evidence.md)
- [IMAP mail-rule evidence](../../benchmarks/mail-rule-imap-evidence.md)
  and [machine-readable record](../../benchmarks/mail-rule-imap-evidence.json)
