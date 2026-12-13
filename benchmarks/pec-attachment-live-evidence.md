# PEC attachment XML-first - live evidence (2026-12-13)

Slice: PEC MIME attachments `.xml`/`.p7m` routed through the
XML-first derivative (merged PR #241, commit `f3e3f85` on `dev`),
branch `feat/paperless-pec-attachment-live-evidence` from
`origin/dev` `84a954b`. This closes the "live stack NOT RUN"
note of PR #241 for the attachment path.

## Setup (disposable, synthetic only)

- Base stack `stacks/paperless/compose.yaml`, project
  `paperless-pecattlive`, loopback port `127.0.0.1:18099`,
  explicit disposable consume dir under `/tmp`, generated
  secrets (never printed, files removed at teardown).
- Synthetic PEC fixture: subject `PEC fattura synthetic`, one
  FatturaPA XML attachment `IT01234567890_00001.xml` (589 bytes,
  sha256 `df6e874c3a5cf97c64fa6eb964dd166fb0abade9f35cbf7bd72672812f0603b1`)
  and one `nota.txt` attachment.
- Admin created via `createsuperuser --noinput`; API token via
  `POST /api/token/` (same pattern as `e2e_smoke_check.py`).

## Run

`pec_organizer.py pec.eml --synthetic --post` (exit 0):

| upload | kind | result |
|---|---|---|
| `pec.eml` (raw) | `email-raw` | `not_consumed` (expected: base stack has no mail converter) |
| `IT01234567890_00001.pdf` | `xml-derivative` | `patched`, document 1, `original_sha256` matches fixture |
| `nota.txt` | `attachment` | `patched`, document 2 |

## API verification (independent script, ALL PASS)

- `GET /api/documents/`: count=2; document 1
  `original_file_name=IT01234567890_00001.pdf`, title from PEC
  payload, document_type/tags patched by IDs.
- Document 1 `content` (PDF text layer) contains
  `numero: 00001`, `totale_documento: 122.00`, cedente
  `ACME Synthetic SRL`, causale `Vendita synthetic`, and the
  `sha256: df6e874c...` derivative header.
- No document with a raw `.xml` original filename exists.

## Teardown

`docker compose down -v` exit 0; zero `pecattlive` containers
remain, loopback port free, consume dir and token/credential
temp files removed.

## Closure probes (2026-12-13)

Baseline tested: `62e9c09` (code from PR #241 `f3e3f85`).
One disposable stack (base compose, project
`paperless-pecclose`, loopback :18099), probes in sequence
with acceptance criteria fixed before the run; independent
oracle review of results: PASS/PASS.

Fixtures (synthetic, sha256): FatturaPA XML
`df6e874c3a5cf97c64fa6eb964dd166fb0abade9f35cbf7bd72672812f0603b1`;
openssl-signed P7M (DER)
`77c6a4aaee40d0f5869ab6f812cc3215dab9620ff252ee8c8cee0a7d82906af1`;
pre-existing `fattura.pdf` (distinct content)
`14e0ad00b2b5a1256f4bcbec2e9fe842f094d209fe1400d347e6a5e782be17b9`.

Probe 1 - valid signed P7M attachment: PEC `--post` ->
`xml-derivative` patched doc 1, `original_sha256` = P7M hash.
Probe 2 - same-stem collision: pre-existing `fattura.pdf`
uploaded first (doc 2, API snapshot of title/tags/
document_type/correspondent/content hash), then collision PEC
with real `fattura.pdf` + `fattura.xml` -> both patched as
distinct docs 3 (real) and 4 (derivative).

Independent API verification: 17 checks ALL PASS - doc 1
content has numero, UNVERIFIED, P7M sha256 header; doc 3
carries only the real-PDF marker; doc 4 carries only the
derivative fields (numero + XML sha256); doc 2 title, tags,
document_type, correspondent and content hash identical to
the pre-collision snapshot.

Residual risk (recorded, no fix slice before closure):
the ordinary-PDF poll matches the first exact filename
without baseline-id exclusion, so if the new PDF is not yet
visible it could select the pre-existing one. This run
passed on newest-first ordering and does not prove safety
under every timing. Reopen only on an observed wrong PATCH
or if the guarantee becomes an approved requirement
(stop-rule).

Teardown: `docker compose down -v` exit 0, zero containers,
loopback port free, consume dir and token files removed.

## NOT RUN

- Raw `.eml` consumption (needs the apt-full Gotenberg profile).
- BrowserOS visual verification (under the #205/B1 track;
  out of APT closure scope - API evidence only here).
- Rich PDF rendering, strict FatturaPA schema, DSS trust,
  suffixless classification (out of APT closure scope).
