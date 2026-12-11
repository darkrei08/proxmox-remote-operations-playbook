#!/usr/bin/env python3
"""Rerunnable static/config checker for the #93 live-native evidence.

No network, no containers, no credentials. Guards the documented facts
behind benchmarks/isolation-live-evidence-93.md (Tests 5, 6, 8):

- test 5: no embedder/pgvector/ollama service and no provider/embedding
  env in stacks/paperless/compose*.yaml or .env.example (native stack
  has no live embedding boundary to cross; connector evidence is in the
  backend repo, out of scope here).
- test 8: `internal: true` only in compose.offline.yaml (offline profile
  refused egress live; generic profile egress open by design).
- test 6: README importer fresh-target guidance + restore_guard
  documented path, and the guard exit-code contract re-run in a temp dir
  (stamp 0, non-empty REFUSE 4, cross REFUSE 3, fresh ALLOW 0,
  unstamped/no-count REFUSE 2).
- evidence file still carries the three scoped verdicts.

Exit 0 = every check matches. Live behaviour itself is in the evidence
file, not re-proven here.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STACK = REPO / "stacks" / "paperless"
GUARD = STACK / "restore_guard.py"
EVIDENCE = REPO / "benchmarks" / "isolation-live-evidence-93.md"

SERVICE_TOKENS = ("embedder", "pgvector", "ollama")
PROVIDER_TOKENS = ("openai", "azure", "bedrock", "aws_access_key",
                   "google_cloud", "vision.googleapis", "llm_embedding")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def active(text: str) -> str:
    # Drop full-line comments so prose explanations are not read as config.
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def check(name, expected, actual, detail=""):
    row = {"check": name, "expected": expected, "actual": actual, "detail": detail}
    print(json.dumps(row))
    return row


def run_guard(*args: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(GUARD), *args],
                       capture_output=True, text=True, timeout=30)
    return r.returncode, (r.stdout + r.stderr).strip()


def main() -> int:
    compose_files = sorted(STACK.glob("compose*.yaml"))
    compose_active = norm("\n".join(active(read(p)) for p in compose_files))
    env_text = norm(read(STACK / ".env.example"))
    readme = norm(read(STACK / "README.md"))
    base = norm(active(read(STACK / "compose.yaml")))
    offline = norm(active(read(STACK / "compose.offline.yaml")))
    evidence = read(EVIDENCE)

    rows = []
    svc = [t for t in SERVICE_TOKENS if t in compose_active]
    rows.append(check("test5 embedding services absent", "absent",
                      "PRESENT:" + ",".join(svc) if svc else "absent",
                      "native stack has no embedder; live embedder deployment "
                      "is covered by the 2026-12-11 addendum in the evidence file"))
    prov = [t for t in PROVIDER_TOKENS if t in compose_active or t in env_text]
    rows.append(check("test5/8 provider+embedding env absent", "absent",
                      "PRESENT:" + ",".join(prov) if prov else "absent",
                      "no cloud/embedding endpoint or key config in stack"))

    rows.append(check("test8 offline internal network", "PASS-refused",
                      "PASS-refused" if "internal: true" in offline else "missing"))
    rows.append(check("test8 generic profile has no internal network", "open-by-design",
                      "changed" if "internal: true" in base else "open-by-design",
                      "generic egress observed HTTP 200 live (FAIL-observed sub-verdict)"))

    guidance = ("fresh/empty target" in readme and "restore_guard.py" in readme
                and "not** a boundary control" in readme)
    rows.append(check("test6 importer guidance in README", "present",
                      "present" if guidance else "missing"))

    with tempfile.TemporaryDirectory(prefix="iso-live-guard-") as td:
        export_a = Path(td) / "export-a"
        export_a.mkdir()
        (export_a / "manifest.json").write_text('{"synthetic":true}\n', encoding="utf-8")
        rc, out = run_guard("stamp", "--export-dir", str(export_a),
                            "--deployment-id", "deploy-a")
        rows.append(check("test6 guard stamp", "0", str(rc), out[:80]))
        for label, extra, want in (
            ("non-empty target", ["--target-deployment-id", "deploy-a",
                                  "--target-doc-count", "2"], "4"),
            ("cross-deployment", ["--target-deployment-id", "deploy-b",
                                  "--target-doc-count", "0"], "3"),
            ("fresh same-deployment", ["--target-deployment-id", "deploy-a",
                                       "--target-doc-count", "0"], "0"),
            ("missing observed count", ["--target-deployment-id", "deploy-a"], "2"),
        ):
            rc, out = run_guard("check", "--export-dir", str(export_a), *extra)
            rows.append(check(f"test6 guard check {label}", want, str(rc), out[:80]))
        unstamped = Path(td) / "export-unstamped"
        unstamped.mkdir()
        (unstamped / "manifest.json").write_text('{"synthetic":true}\n', encoding="utf-8")
        rc, out = run_guard("check", "--export-dir", str(unstamped),
                            "--target-deployment-id", "deploy-a",
                            "--target-doc-count", "0")
        rows.append(check("test6 guard check unstamped", "2", str(rc), out[:80]))

    verdicts_ok = ("PASS-refused" in evidence and "FAIL-observed" in evidence
                   and "NOT VERIFIED" in evidence
                   and "guard-as-control YES" in evidence
                   and "profile-scoped" in evidence)
    rows.append(check("evidence file scoped verdicts", "present",
                      "present" if verdicts_ok else "missing",
                      "benchmarks/isolation-live-evidence-93.md"))

    mismatches = [r for r in rows if r["expected"] != r["actual"]]
    print(json.dumps({
        "summary_checks": len(rows),
        "mismatches": len(mismatches),
        "live_verdicts": {
            "test5": "PASS-refused native/connector; live embedder+pgvector "
                     "PASS-refused in disposable deployment (evidence addendum); "
                     "native stacks/paperless still has no embedder",
            "test6": "PASS-refused documented guard path; native importer FAIL-observed inherited",
            "test8": "PASS-refused offline profile; generic FAIL-observed (open by design)",
        },
    }))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
