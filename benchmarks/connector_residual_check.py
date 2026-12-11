#!/usr/bin/env python3
"""Offline residual checker for the WF-09 Tier T connector (#94).

Synthetic/doc-level only: reads this repo's spec doc, makes no network
calls, starts no containers, uses no credentials. Exit 0 means the
documented residual verdicts still match section 7 of
docs/document-intelligence/second-brain-connector.md - it does NOT prove
live behaviour. Live evidence lives in pi-second-brain-backend and is
cited, not re-run, here (the backend suite was re-run offline on
2026-12-11 at origin/dev 27b25b7; see the doc addendum).

Residual verdicts this checker guards (issue #94 comment, 2026-12-11):
- dead conditional in ingestDetail: PASS (removed, backend PR #2).
- archive_checksum path, WF-09 tests 1-9, duplicate idempotency, missed
  webhook convergence: PASS offline (backend connector tests 17/17).
- live webhook payload delivery: NOT VERIFIED (needs a live disposable
  Paperless stack run by the operator).
- Postgres connector store adapter: NOT VERIFIED (in-memory store only).
- dedicated connector-user minimal permission set: NOT VERIFIED (must be
  pinned against a live instance in the benchmark).
- reconcile scheduler cadence: NOT VERIFIED (hourly sweep + daily full
  diff proposed in spec section 4; no scheduler implemented, deployment
  cadence is an operator decision).
- live archive_checksum equivalence on Paperless v3.5.1: NOT VERIFIED.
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
        "origin/dev 27b25b7; full suite 158 pass/33 skipped/0 fail"))

    rows.append(check(
        "duplicate/replayed webhooks idempotent; missed-webhook convergence",
        "PASS",
        "PASS" if "duplicate delivery" in spec and "missed webhook" in spec else "missing",
        "backend tests 4 and 5/5b (offline, synthetic fixtures)"))

    rows.append(check(
        "live webhook payload delivery",
        "NOT VERIFIED",
        "NOT VERIFIED" if "live webhook delivery: not verified" in spec else "missing",
        "disposable-stack attempt observed no POST within ~150 s; "
        "params-mode/host-routing cause undetermined"))

    rows.append(check(
        "Postgres connector store adapter",
        "NOT VERIFIED",
        "NOT VERIFIED" if "postgres store adapter: not verified" in spec else "missing",
        "connector-store.js is in-memory Maps (interface only)"))

    rows.append(check(
        "dedicated connector-user minimal permission set",
        "NOT VERIFIED",
        "NOT VERIFIED" if "minimal permission set: not verified" in spec else "missing",
        "section 5 set is proposed; pinning needs a live benchmark run"))

    rows.append(check(
        "reconcile scheduler cadence (deployed)",
        "NOT VERIFIED",
        "NOT VERIFIED" if "scheduler cadence: not verified" in spec else "missing",
        "hourly modified sweep + daily full diff proposed (section 4); "
        "no scheduler implemented in the connector"))

    rows.append(check(
        "live archive_checksum equivalence on Paperless v3.5.1",
        "NOT VERIFIED",
        "NOT VERIFIED" if "live archive_checksum equivalence: not verified" in spec else "missing",
        "offline tuple path only; no live instance compared"))

    mismatches = [r for r in rows if r["expected"] != r["actual"]]
    print(json.dumps({
        "summary_checks": len(rows),
        "mismatches": len(mismatches),
        "residual_verdicts": {
            "dead_conditional": "PASS",
            "archive_checksum_offline": "PASS",
            "wf09_tests_offline": "PASS",
            "live_webhook": "NOT VERIFIED",
            "postgres_adapter": "NOT VERIFIED",
            "minimal_perms": "NOT VERIFIED",
            "scheduler_cadence": "NOT VERIFIED",
            "live_archive_checksum": "NOT VERIFIED",
        },
    }))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
