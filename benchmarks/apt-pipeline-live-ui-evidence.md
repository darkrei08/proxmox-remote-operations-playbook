# APT pipeline live UI evidence (2026-12-12, disposable)

Stack `paperless-aptui` (base+offline-usable+apt-pipeline, loopback
18092 + shared Docker net for BrowserOS reachability, disposable
ALLOWED_HOSTS entry). Synthetic admin + synthetic PEC fixtures only.

## Injection (organizer --post, live)

- v1 (raw .eml only): upload HTTP 200 task, consumer FAIL
  `ParseError: Error while converting email to PDF: [Errno 111]
  Connection refused` — Paperless mail parser needs Gotenberg, absent
  in this stack. Document count stayed 0 for that task.
- v2 (attachments + ID-resolved PATCH): document id=1 created from
  `istanza-sintetica.txt`, content present; PATCH title/tags[1..5]/
  correspondent/document_type HTTP 200. Tags: accettazione,
  apt-synthetic, consegna, pec, pec-correlated; correspondent
  mittente-sintetico@pec.example.invalid; type PEC.
- Generic organizer now uploads the raw document FIRST for every
  kind (eml/xml/pdf/txt/md/docx/xlsx/csv/png/jpg) with attachment
  fallback for EML, and classifies via `classify_document`.

## BrowserOS neo UI verification

- MCP 127.0.0.1:9010 initialize OK; page opened on the shared-net
  address (loopback unreachable from the browser container — same
  Docker host, different netns; fixed for the test only by
  `docker network connect data-research-stack` + disposable
  ALLOWED_HOSTS, both removed at teardown).
- Login form filled (admin synthetic, password sensitive/redacted),
  Sign in -> /dashboard. Search "Pratica sintetica" -> Documents
  filtered to 1 document showing all five tags, correspondent,
  type PEC, date Dec 12 2026. Screenshot captured via BrowserOS
  (tmp only, 80803 bytes; not committed).

## Checks

- `python3 -m unittest tests.apt.test_pec_organizer tests.apt.test_daticert_parser` — 24 tests OK.
- LLM stub completions live in-network: HTTP 200 stub text.
- privacy-scan + compose config: see PR body.

NOT RUN: Gotenberg mail conversion (absent service), real LLM
weights, APT workstation execution (WF-01), host firewall (#205).
