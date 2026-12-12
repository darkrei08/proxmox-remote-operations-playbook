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

## NOT RUN

- P7M attachment live (stub-API only in PR #241; signed-file
  live path was covered for `--file` in PR #239).
- Same-stem real-PDF + XML-derivative collision live
  (stub test in PR #241).
- Raw `.eml` consumption (needs the apt-full Gotenberg profile).
- BrowserOS visual verification (API evidence only).
