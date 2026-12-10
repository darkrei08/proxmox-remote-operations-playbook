#!/usr/bin/env python3
"""Thin offline isolation checker for WF-13 (#93), ledger/cache level only.

Exercises scripts/paperless/manifest.py (IngestLedger, validate_manifest,
cache_key_v1) with synthetic manifests in throwaway sqlite ledgers.
It proves nothing about live Paperless deployments; live evidence is in
benchmarks/isolation-evidence.md. Prints one JSON object per check plus a
summary line. Exit 0 when every check matches its expected value, 1 on
any mismatch (library exceptions still propagate as tracebacks).
Secrets: none used.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "paperless"))
from manifest import IngestLedger, cache_key_v1, validate_manifest  # noqa: E402

EXAMPLE = REPO / "docs/document-intelligence/schemas/examples/valid-scanned-bundle.json"


def make_manifest(boundary: str, ext_id: str, content: bytes) -> dict:
    m = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    m["tenant_boundary_class"] = boundary
    m["source"]["external_id"] = ext_id
    m["source"]["size_bytes"] = len(content)
    m["content_hash"]["value"] = hashlib.sha256(content).hexdigest()
    m["idempotency"]["natural_key"] = (
        f"{boundary}|{m['source']['system']}|{ext_id}"
    )
    return m


def check(name, expected, actual, detail=""):
    row = {"check": name, "expected": expected, "actual": actual, "detail": detail}
    print(json.dumps(row))
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keep", help="directory to keep ledger DBs in (default: temp)")
    args = ap.parse_args()
    work = Path(args.keep) if args.keep else Path(tempfile.mkdtemp(prefix="iso-ledger-"))
    work.mkdir(parents=True, exist_ok=True)
    rows = []

    content = b"synthetic shared content for isolation checks\n"
    personal = make_manifest("personal", "bundle-0001", content)
    institutional = make_manifest("institutional", "bundle-0001", content)

    with IngestLedger(work / "ledger-a.sqlite") as la, \
            IngestLedger(work / "ledger-b.sqlite") as lb:
        d = la.register(personal)
        rows.append(check("ledger-A register personal", "ACCEPT_NEW",
                          d.outcome.value, f"seq={d.document_version_seq}"))
        d = la.register(personal)
        rows.append(check("ledger-A re-register identical", "DUPLICATE_NOOP",
                          d.outcome.value, f"seq={d.document_version_seq}"))
        # Same system/external_id + same content, different boundary_class:
        # natural key differs by construction (boundary is a key component).
        d = la.register(institutional)
        rows.append(check("ledger-A same id, different boundary_class",
                          "recorded as separate key (no cross-boundary dedup)",
                          d.outcome.value,
                          f"natural_key={d.natural_key} count_A={la.count()}"))
        d = lb.register(personal)
        rows.append(check("ledger-B register same personal manifest",
                          "ACCEPT_NEW (independent ledger)",
                          d.outcome.value, f"count_B={lb.count()} seq={d.document_version_seq}"))
        # Boundary/natural-key mismatch (ambiguous boundary metadata).
        bad = make_manifest("institutional", "bundle-0001", content)
        bad["idempotency"]["natural_key"] = personal["idempotency"]["natural_key"]
        v = validate_manifest(bad)
        d = la.register(bad)
        rows.append(check("boundary != natural_key prefix", "QUARANTINE (fail-closed)",
                          d.outcome.value,
                          f"reasons={','.join(d.reason_codes) or ','.join(v.reason_codes)}"))
        # Missing boundary_class entirely.
        missing = copy.deepcopy(personal)
        del missing["tenant_boundary_class"]
        d = la.register(missing)
        rows.append(check("missing tenant_boundary_class", "QUARANTINE (fail-closed)",
                          d.outcome.value, f"reasons={','.join(d.reason_codes)}"))
        # Empty-string boundary (ambiguous).
        empty = make_manifest("personal", "bundle-0002", content)
        empty["tenant_boundary_class"] = ""
        d = la.register(empty)
        rows.append(check("empty tenant_boundary_class", "QUARANTINE (fail-closed)",
                          d.outcome.value, f"reasons={','.join(d.reason_codes)}"))
        rows.append(check("ledger-A final count", "2 entries (personal + institutional keys)",
                          str(la.count())))
        rows.append(check("ledger-B final count", "1 entry", str(lb.count())))

    # Institutional-only ledger (synthetic profile-C shape, #93 test 9).
    with IngestLedger(work / "ledger-c.sqlite") as lc:
        d = lc.register(institutional)
        rows.append(check("ledger-C register valid institutional", "ACCEPT_NEW",
                          d.outcome.value, f"seq={d.document_version_seq}"))
        miss = copy.deepcopy(institutional)
        del miss["tenant_boundary_class"]
        d = lc.register(miss)
        rows.append(check("ledger-C missing boundary", "QUARANTINE",
                          d.outcome.value, f"reasons={','.join(d.reason_codes)}"))

    # cache_key_v1: identical inputs -> identical key (unit equality only;
    # the key deliberately has no boundary component, isolation is the
    # separate store per deployment).
    kwargs = dict(stage="ocr", input_value_hex=hashlib.sha256(content).hexdigest(),
                  input_basis="original_file", tool_name="tesseract",
                  tool_version="5.x", model_file_sha256_or_null=None,
                  config_fingerprint="synthetic", contract_major=1)
    k1 = cache_key_v1(**kwargs)
    k2 = cache_key_v1(**kwargs)
    rows.append(check("cache_key_v1 twice, identical inputs", "equal",
                      "equal" if k1 == k2 else "DIFFERENT", f"key_prefix={k1[:16]}"))

    print(json.dumps({"summary_checks": len(rows), "workdir": str(work)}))
    mismatches = [r for r in rows if r["expected"] != r["actual"]]
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
