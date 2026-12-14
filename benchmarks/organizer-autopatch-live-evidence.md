# Organizer autopatch live evidence (2026-12-12, disposable)

Worktree `feat/organizer-autopatch` on origin/dev `bf9fdd4`. Stack
`paperless-org2` (base+offline-usable+apt-pipeline, loopback 18093 +
shared Docker net for BrowserOS, disposable ALLOWED_HOSTS entry).
Synthetic fixtures only; WF-01 unchanged.

## Change

`scripts/apt/pec_organizer.py` now polls consumption
(`_find_document`, 3s interval, `PEC_ORGANIZER_POLL_TIMEOUT_S`
default 120s) and PATCHes title/tags/correspondent/document_type by
resolved IDs automatically (`apply_metadata`); per-file state is
`patched` / `not_consumed` / `patch_failed`. XML gets an explicit
`unsupported_by_paperless` record (measured HTTP 400
`File type text/xml not supported`) instead of a crash. Pure-python
stub test proves the wiring in-process (25 tests OK with daticert).

## Live multi-type run (API)

| Input | Kind | Verdict |
|---|---|---|
| lettera.txt | text | patched doc1, content present |
| README.md | markdown | patched doc2, content present |
| pratica.pdf | pdf | patched doc3, content extracted |
| original.eml (PEC) | email-raw | not_consumed (mail parser needs Gotenberg, absent) |
| istanza-sintetica.txt (attachment) | attachment | patched doc4, PEC tags complete |
| scansione.png 1x1 | image | not_consumed (no document; no clear log error) |
| scan-en-clean-4.png (corpus) | image | patched doc5, OCR content present |
| fattura.xml | xml | unsupported_by_paperless (HTTP 400 measured), rc=0 |

API final count = 5 documents, all with organizer-applied metadata.

## BrowserOS neo UI

Page on shared-net address: login (admin synthetic) -> /dashboard
(Total documents: 5; TXT 60% / PDF 20% / PNG 20%); Documents list
shows 5 cards with kind tags (text/markdown/pdf/image + full PEC set
on the PEC card). Screenshot captured via BrowserOS (tmp only,
112997 bytes, not committed). Note: URL `?text=apt-synthetic` filters
title/content (0 hits) -- tag filtering is the separate Tags control.

## NOT RUN

Gotenberg mail conversion, DOCX/XLSX live upload (classify unit-tested
only), real LLM weights, APT execution (WF-01), host firewall (#205),
independent review (#206).
