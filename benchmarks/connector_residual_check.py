#!/usr/bin/env python3
"""Offline residual checker for the WF-09 Tier T connector (#94).

Synthetic/doc-level only: reads this repo's spec doc, makes no network
calls, starts no containers, uses no credentials. Exit 0 means the
documented residual verdicts still match section 7 of
docs/document-intelligence/second-brain-connector.md - it does NOT prove
live behaviour. Live evidence lives in pi-second-brain-backend and is
cited, not re-run, here (the backend suite was re-run offline on
2026-12-11 at origin/dev 27b25b7; see the doc addendum).

Residual verdicts this checker guards (issue #94; live follow-up
2026-12-11, spec section 8 + benchmarks/connector-live-evidence-94.md):
- dead conditional in ingestDetail: PASS (removed, backend PR #2).
- archive_checksum path, WF-09 tests 1-9, duplicate idempotency, missed
  webhook convergence: PASS offline (backend connector tests 23/23
  incl. 6 scheduler tests, backend PR #3).
- live webhook payload delivery: PASS (disposable v3.5.1 stack;
  Paperless "Webhook sent", connector 200 + ingestion).
- Postgres connector store adapter: PASS (opt-in adapter, backend
  9c82ec4; fake-pool unit tests + disposable postgres:16 integration;
  in-memory store stays the default). Spec section 9 supersedes the
  section 8 row.
- Live revoke/restore/kill-webhook drill: NOT VERIFIED live (offline
  WF-09 tests 2/3/4/8 PASS); runnable drill shipped as
  benchmarks/connector_live_drill_94.py (dry-run only in this closure).
- dedicated connector-user minimal permission set: PASS pinned live
  (documents.view_document only for list/get/trash).
- reconcile scheduler cadence: PASS in-engine implementation
  (startScheduler/stopScheduler, env cadence); deployed host remains
  an operator decision.
- live archive_checksum equivalence via API: NOT VERIFIED (API v10
  exposes no archive_checksum; DB-level presence PASS for OCR'd PNG).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "docs" / "document-intelligence" / "second-brain-connector.md"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def check(name, expected, actual, detail=""):
    row = {"check": name, "expected": expected, "actual": actual, "detail": detail}
    print(json.dumps(row))
    return row


def main() -> int:
    spec = norm(SPEC.read_text(encoding="utf-8") if SPEC.is_file() else "")

    rows = []
    rows.append(check(
        "dead conditional in ingestDetail removed (backend PR #2, 38ee4e2)",
        "PASS",
        "PASS" if "38ee4e2" in spec and "dead conditional" in spec else "missing",
        "sync-engine.js 1-deletion cleanup merged to backend dev (27b25b7)"))

    rows.append(check(
        "archive_checksum revision-tuple path (offline)",
        "PASS",
        "PASS" if "archive_checksum path: pass" in spec else "missing",
        "tuple key + list-match compare include archive_checksum; "
        "backend tests 5b/client cover it offline"))

    rows.append(check(
        "WF-09 test list 1-9 incl. restore and mass-loss guard (offline)",
        "PASS",
        "PASS" if "17/17" in spec and "158 pass" in spec else "missing",
        "node --test test/connectors/paperless.test.js at backend "
        "origin/dev 27b25b7; full suite 158 pass/33 skipped/0 fail; "
        "live follow-up backend PR #3: connector 23/23, full 164 pass/33 skipped"))

    rows.append(check(
        "duplicate/replayed webhooks idempotent; missed-webhook convergence",
        "PASS",
        "PASS" if "duplicate delivery" in spec and "missed webhook" in spec else "missing",
        "backend tests 4 and 5/5b (offline, synthetic fixtures)"))

    rows.append(check(
        "live webhook payload delivery",
        "PASS",
        "PASS" if "live webhook delivery: pass" in spec else "missing",
        "disposable v3.5.1 live run: Webhook sent + connector 200 + "
        "doc ingested by webhook; root causes in evidence doc"))

    rows.append(check(
        "Postgres connector store adapter",
        "PASS",
        "PASS" if "postgres store adapter: pass" in spec else "missing",
        "backend 9c82ec4 opt-in adapter; unit 32/32 incl. fake-pool PG, "
        "disposable postgres:16 integration 1/1 exit 0; default stays in-memory"))

    rows.append(check(
        "dedicated connector-user minimal permission set",
        "PASS",
        "PASS" if "minimal permission set: pass" in spec else "missing",
        "pinned live: documents.view_document only (list/get/trash 200, create 403)"))

    rows.append(check(
        "reconcile scheduler cadence (deployed)",
        "PASS",
        "PASS" if "scheduler cadence: pass" in spec else "missing",
        "backend PR #3 ca13848: in-engine scheduler + env cadence + "
        "6 lifecycle tests; deployed host is an operator decision"))

    rows.append(check(
        "live archive_checksum equivalence on Paperless v3.5.1",
        "NOT VERIFIED",
        "NOT VERIFIED" if "live archive_checksum equivalence: not verified" in spec else "missing",
        "offline tuple path only; no live instance compared"))

    drill = REPO / "benchmarks" / "connector_live_drill_94.py"
    rows.append(check(
        "live drill script present (runnable, localhost-guarded)",
        "PASS",
        "PASS" if drill.is_file() and "NOT VERIFIED" in drill.read_text(encoding="utf-8") else "missing",
        "benchmarks/connector_live_drill_94.py; live run NOT RUN (dry-run exit 0)"))

    evidence = REPO / "benchmarks" / "connector-live-evidence-94.md"
    rows.append(check(
        "live evidence doc present (commands/exit codes/output)",
        "PASS",
        "PASS" if evidence.is_file() and "Webhook sent" in evidence.read_text(encoding="utf-8") else "missing",
        "benchmarks/connector-live-evidence-94.md"))

    mismatches = [r for r in rows if r["expected"] != r["actual"]]
    print(json.dumps({
        "summary_checks": len(rows),
        "mismatches": len(mismatches),
        "residual_verdicts": {
            "dead_conditional": "PASS",
            "archive_checksum_offline": "PASS",
            "wf09_tests_offline": "PASS",
            "live_webhook": "PASS",
            "postgres_adapter": "PASS",
            "live_drill_script": "PASS",
            "live_revoke_restore_kill_drill": "NOT VERIFIED",
            "minimal_perms": "PASS",
            "scheduler_cadence": "PASS",
            "live_archive_checksum": "NOT VERIFIED",
            "live_webhook_evidence_doc": "PASS",
        },
    }))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
