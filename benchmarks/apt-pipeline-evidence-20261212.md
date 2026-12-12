# APT pipeline evidence (2026-12-12, disposable)

Worktree `feat/paperless-apt-pipeline` on origin/dev `d46a408`.
Synthetic fixtures only; WF-01 gate unchanged (no institutional
endpoint, repository or data touched).

## OCR pipeline (ready, re-verified)

- Compose config render: base+profile-a rc=0; base+offline-usable rc=0.
- E2E smoke harness (`benchmarks/e2e_smoke_check.py`, project
  `paperless-e2e-stab03`, loopback 18003): overall PASS rc=0, 13 steps
  (boot/readiness, superuser, token, native+scanned ingest, text +
  SHA-256 match, duplicate no-op, API search count=2, restart
  persistence, exporter, teardown). Guarded-restore step in that
  harness remains NOT VERIFIED there (covered by STAB-04 harness).
- OCR baseline retained: Tesseract `ita+eng`, `PAPERLESS_OCR_MODE=auto`
  (stack figure #91; direct-CLI re-measure PR #227).

## PEC organizer + local LLM stub (new)

- `scripts/apt/pec_organizer.py`: daticert correlation (#100) ->
  Paperless payload (title=Subject, correspondent=From,
  document_type=PEC, tags pec/[apt-synthetic]/accettazione/consegna/
  pec-correlated-only-if-all-matched). Dry-run default; `--post`
  uploads the original .eml via `/api/documents/post_document/`
  (token from env, never printed). Optional local-LLM summary via
  `--llm-url` (failure recorded, no cloud fallback).
- `services/local-llm/generate.py`: stdlib OpenAI-compatible
  `/v1/chat/completions`, extractive stub (no weights), Bearer key,
  `/healthz`. Swap handler body for llama.cpp when authorized.
- `stacks/paperless/compose.apt-pipeline.yaml`: llm on backend network
  only, no published port, healthcheck via /healthz.
- Live disposable run (project `paperless-aptpipe`, loopback 18091,
  base+offline-usable+apt-pipeline): `up -d --build` rc=0, login page
  HTTP 200, llm `/healthz` `{"ok": true, "stub": true}` from inside
  the llm container, teardown down + own volumes removed, temp env
  dir deleted. Organizer `--post` against a live Paperless was NOT
  RUN in this pass (payload + unit tests only); UI is the native
  Paperless UI on loopback (no custom frontend built).

## Checks

- `python3 -m unittest tests.apt.test_pec_organizer tests.apt.test_daticert_parser` — 22 tests OK.
- Organizer dry-run on committed PEC fixtures: all_matched=true, tags
  [accettazione, apt-synthetic, consegna, pec, pec-correlated].
- privacy-scan PASS; git diff --check PASS; compose config with
  LOCAL_LLM_API_KEY set rc=0.

NOT RUN: organizer --post live upload, llama.cpp weights, APT
workstation execution (WF-01/separately authorized), host firewall
(#205), independent review (#206).
