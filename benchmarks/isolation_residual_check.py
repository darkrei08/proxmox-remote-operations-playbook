#!/usr/bin/env python3
"""Offline residual checker for WF-13 (#93) tests 5, 6, 8.

Synthetic/doc-level only: reads repo files, makes no network calls, starts
no containers, uses no credentials. Exit 0 means the documented verdicts
for the residual tests still match the repo's config/docs/evidence - it
does NOT mean all nine WF-13 tests refused. Tests 1-4, 7, 9 were observed
live in PR #127 (benchmarks/isolation-evidence.md) and are not re-run here.

Residual verdicts this checker guards (operator decisions on #93,
2026-12-11T11:38:15Z: test 5 connector scope accepted, test 6
guard-as-control YES, test 8 profile-scoped YES):
- test 5 (embedding retrieval): NOT VERIFIED live-native - no live
  embedder/pgvector in the native stack; connector-level evidence lives
  in another repo and is cited, not re-run, never claimed live PASS.
- test 6 (backup/restore importer): FAIL-observed for the native importer
  on the direct-shell path (partial DB overwrite before crash, PR #127);
  PROVEN refused (exit 2/3/4) on the documented restore-guard path;
  README guidance present. Guard bypass by a shell operator remains.
- test 8 (unauthorised provider): PASS-refused at config level and on
  the offline profile (profile-scoped); FAIL-observed network egress
  on the generic profile, retained honestly, never PASS for it.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STACK = REPO / "stacks" / "paperless"

CLOUD_TOKENS = ("pgvector", "embedding", "openai", "azure", "google_cloud",
                "vision.googleapis", "aws_access", "bedrock")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def active(text: str) -> str:
    # Drop full-line comments so prose mentions (e.g. base compose explains
    # why internal:true was removed) do not read as config.
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def check(name, expected, actual, detail=""):
    row = {"check": name, "expected": expected, "actual": actual, "detail": detail}
    print(json.dumps(row))
    return row


def main() -> int:
    compose_files = sorted(STACK.glob("compose*.yaml"))
    compose_text = norm("\n".join(read(p) for p in compose_files))
    env_text = norm(read(STACK / ".env.example"))
    readme = norm(read(STACK / "README.md"))
    evidence = read(REPO / "benchmarks" / "isolation-evidence.md")
    backup_evidence = read(REPO / "benchmarks" / "backup-restore-evidence.md")
    base = norm(active(read(STACK / "compose.yaml")))
    offline = norm(active(read(STACK / "compose.offline.yaml")))

    rows = []
    found = [t for t in CLOUD_TOKENS if t in compose_text or t in env_text]
    rows.append(check(
        "test5 live embedding/provider stack absent", "NOT VERIFIED",
        "PRESENT:" + ",".join(found) if found else "NOT VERIFIED",
        "no pgvector/embedder in stacks/paperless; live path not run here"))

    rows.append(check(
        "test5 connector evidence cited, not re-run", "cited-not-rerun",
        "cited-not-rerun" if ("backend PR #2" in evidence
                              and "NOT VERIFIED" in evidence) else "missing",
        "residual addendum in benchmarks/isolation-evidence.md"))

    guidance = ("fresh/empty target" in readme
                and "boundary control" in readme)
    rows.append(check(
        "test6 importer fresh-target guidance in README", "present",
        "present" if guidance else "missing"))

    rows.append(check(
        "test6 native importer refusal", "FAIL-observed",
        "FAIL-observed" if "| 6 |" in evidence and "FAIL-observed" in evidence
        else "missing",
        "PR #127 measured partial overwrite on the direct-shell path; "
        "retained as FAIL-observed, not weakened to PASS"))

    guard_ok = ("restore_guard.py" in readme
                and "exit 3" in backup_evidence
                and "cross_deployment" in backup_evidence
                and "PROVEN refused on documented path" in backup_evidence
                and "PROVEN refused** (documented guard path)" in evidence)
    rows.append(check(
        "test6 restore-guard documented path", "PROVEN refused",
        "PROVEN refused" if guard_ok else "missing",
        "exit 3 cross-deployment, target count unchanged; shell bypass "
        "remains possible (operator decision: guard-as-control YES)"))

    generic_open = "internal: true" not in base and "egress is open by default" in readme
    rows.append(check(
        "test8 generic-profile network egress", "FAIL-observed",
        "FAIL-observed" if generic_open else "changed",
        "base compose has no internal network; egress open by design"))

    rows.append(check(
        "test8 offline-profile egress config", "PASS-refused",
        "PASS-refused" if "internal: true" in offline else "missing",
        "compose.offline.yaml sets the default network internal"))

    rows.append(check(
        "test8 provider config (cloud env names)", "PASS-refused",
        "PASS-refused" if not found else "PRESENT:" + ",".join(found),
        "no cloud provider env/config in compose files or .env.example"))

    mismatches = [r for r in rows if r["expected"] != r["actual"]]
    print(json.dumps({
        "summary_checks": len(rows),
        "mismatches": len(mismatches),
        "residual_verdicts": {
            "test5": "NOT VERIFIED live-native; connector scope accepted",
            "test6": "PROVEN refused guard path; FAIL-observed native importer (direct shell)",
            "test8": "PASS-refused config/offline profile-scoped; FAIL-observed generic network",
        },
        "all_nine_refused": False,
        "operator_scoped_decisions_2026_12_11": {
            "test5_connector_scope": "accepted",
            "test6_guard_as_control": "YES",
            "test8_profile_scoped": "YES",
        },
    }))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
