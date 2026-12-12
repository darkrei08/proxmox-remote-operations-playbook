# APT full-stack live evidence (2026-12-12, disposable)

Worktree `feat/paperless-full-stack` on origin/dev `a58c9d0`. Stack
`paperless-full` (base + offline-usable + email + apt-pipeline +
apt-full, loopback 18094, Tika 3.3.1.0 + Gotenberg 8.38 digest-pinned
from the local registry cache, backend-only). Synthetic fixtures
only; WF-01 unchanged. Admin/token synthetic disposable.

The new `stacks/paperless/compose.apt-full.yaml` only attaches
tika/gotenberg to the backend network: before it, a service defined
in `compose.email.yaml` and listed after `compose.offline-usable.yaml`
lands on the default bridge, not the internal backend.

## Live multi-type run (API + organizer --post)

| Input | Kind | Verdict |
|---|---|---|
| original.eml (PEC grezzo) | email-raw | patched doc1, content 382 chars, PEC tags complete (`accettazione`, `apt-synthetic`, `consegna`, `pec`, `pec-correlated`) |
| istanza-sintetica.txt (attachment) | attachment | patched doc2, content 58 chars |
| real.docx (python-docx) | word | patched doc3, content extracted (Tika) |
| foglio.xlsx (openpyxl) | excel | patched doc5, content extracted (Tika) |
| pratica.pdf (reportlab) | pdf | patched doc7, content extracted |
| scan-it-clean-1.png | image | patched doc8, OCR content 342 chars |
| nota.txt | text | patched doc6, content 59 chars |
| fattura.xml | xml | `unsupported_by_paperless` record, rc=0 (Paperless HTTP 400 `File type text/xml not supported`) |

Negative control: hand-zipped minimal `x.docx`/`x.xlsx` (no proper
package parts) failed consumption with Tika HTTP 422 — fixture
invalid, not a stack defect; replaced by library-generated files.

API final count = 8 documents, all with organizer-applied metadata.

## BrowserOS neo UI

Page on shared-net address (loopback unreachable from the browser
container; fixed for the test only by attaching the webserver to
`data-research-stack` + disposable `ALLOWED_HOSTS=*`, both removed
at teardown): login (admin synthetic) -> /dashboard (Total
documents: 8; Text/Microsoft Office OOXML Spreadsheet/Email
Message/PDF/PNG breakdown) -> /documents shows all 8 cards with kind
tags; the EML card shows correspondent
`mittente-sintetico@pec.example.invalid`, type PEC and all five PEC
tags. Screenshot captured via BrowserOS (tmp only, not committed).

## Checks

- `python3 -m unittest tests.paperless.test_apt_full_stack tests.apt.test_pec_organizer tests.apt.test_daticert_parser` — 29 tests OK.
- `docker compose ... config -q` (5 files) — PASS.

## NOT RUN

External OCR/metadata plugins (`flobernd` PaddleOCR, `clusterzx`
paperless-ai, `icereed` paperless-gpt, `toweosp` mail parser): all
BENCHMARK-gated by WF-03/WF-16 — no pinned-v3.5.1 round-trip, Italian
accuracy, CPU-only memory/latency or licence gate has passed here, so
none is installed. OCR baseline remains in-image Tesseract/OCRmyPDF
(ita+eng). Real LLM weights, APT execution (WF-01), host firewall
(#205), independent review (#206), quiet-host benchmark (#36).
