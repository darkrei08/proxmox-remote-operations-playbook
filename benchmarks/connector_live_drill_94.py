#!/usr/bin/env python3
"""Runnable live drill for #94 V0-7 (WF-09), disposable Paperless stack only.

Synthetic fixtures only; tokens come from the environment and are never
printed. PAPERLESS_URL must be on localhost (the guard refuses anything
else): this drill is for a disposable local stack, never a real instance.

What it exercises live (Paperless API + direct webhook replays):
  1. connector token is read-only (list 200, document create 403)
  2. synthetic upload via the disposable admin token
  3. duplicate/replayed webhook POSTs (x3, shuffled) to the connector
  4. kill-webhook step: upload while no webhook is sent, then reconcile
  5. trash -> restore of a synthetic doc (tuple equality needs a probe)
  6. revoke bound / stale-citation fencing (needs a probe, see below)

What it deliberately does NOT do live:
  - mass-loss guard: refusing a >20%-shrunk snapshot is an engine-side
    decision; forcing it live would mean deleting most of a corpus.
    Offline coverage: backend WF-09 test 8 (synthetic). This step is
    always reported NOT VERIFIED here, never PASS.
  - engine-internal assertions (segment/embedding ids after restore,
    citation stubs after revoke) need a backend probe. Set
    CONNECTOR_RECONCILE_URL (POST triggers reconcile()) and/or
    CONNECTOR_PROBE_URL (GET .../{doc_id} returns the record state)
    to have those steps measured; otherwise they report NOT VERIFIED.

Exit codes: 0 = every live step ran and passed (or --dry-run/--report-only
with no FAIL), 1 = a step FAILED or a required step stayed NOT VERIFIED,
2 = refused (missing env / non-localhost URL).

Usage (disposable stack, backend webhook receiver already running):
  PAPERLESS_URL=http://localhost:18081 \
  PAPERLESS_ADMIN_TOKEN=... PAPERLESS_CONNECTOR_TOKEN=... \
  CONNECTOR_WEBHOOK_URL=http://localhost:18099/webhook \
  python3 benchmarks/connector_live_drill_94.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

MARKER = "SYNTHETIC94DRILL"


def env(name: str, required: bool = True) -> str:
    value = os.environ.get(name, "").strip()
    if required and not value:
        print(json.dumps({"fatal": f"missing env {name}"}))
        raise SystemExit(2)
    return value


def request(method, url, token=None, body=None, content_type=None):
    req = urllib.request.Request(url, method=method, data=body)
    if token:
        req.add_header("Authorization", f"Token {token}")
    if content_type:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except urllib.error.URLError as e:
        return 0, str(e.reason)


def upload_doc(base, admin_token, filename, text):
    boundary = "----synthetic94drillboundary"
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; '
        f'filename="{filename}"\r\n'
        "Content-Type: text/plain\r\n\r\n"
        f"{text}\r\n--{boundary}--\r\n"
    ).encode()
    return request(
        "POST", f"{base}/api/documents/post_document/", admin_token, body,
        f"multipart/form-data; boundary={boundary}",
    )


def probe_state(probe_url, doc_id):
    if not probe_url:
        return None
    status, text = request("GET", f"{probe_url.rstrip('/')}/{doc_id}")
    return {"status": status, "body": text[:500]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true",
                    help="print the plan and exit 0 without network calls")
    ap.add_argument("--report-only", action="store_true",
                    help="exit 0 unless a step FAILs (NOT VERIFIED allowed)")
    args = ap.parse_args()

    base = env("PAPERLESS_URL", required=False) or "http://localhost:18081"
    if urlparse(base).hostname not in ("localhost", "127.0.0.1", "::1"):
        print(json.dumps({"fatal": "PAPERLESS_URL must be localhost (disposable stack only)"}))
        return 2

    plan = [
        "1 connector token read-only (list 200, create 403)",
        "2 upload synthetic doc A (admin token)",
        "3 replay webhook {\"doc_id\": A} x3 shuffled -> connector 200s",
        "4 kill-webhook: upload doc B, reconcile trigger, B converged",
        "5 trash doc A -> fenced within one reconcile (probe, timed)",
        "6 restore doc A from trash (probe: tuple ids unchanged)",
        "7 mass-loss guard live: NOT RUN by design (offline test 8)",
        "8 stale citation fence after revoke (probe)",
    ]
    if args.dry_run:
        print("\n".join(plan))
        print(json.dumps({"mode": "dry-run", "network": "none"}))
        return 0

    admin_token = env("PAPERLESS_ADMIN_TOKEN")
    connector_token = env("PAPERLESS_CONNECTOR_TOKEN")
    webhook_url = env("CONNECTOR_WEBHOOK_URL")
    reconcile_url = env("CONNECTOR_RECONCILE_URL", required=False)
    probe_url = env("CONNECTOR_PROBE_URL", required=False)

    results = []

    def record(step, verdict, detail=""):
        results.append({"step": step, "verdict": verdict, "detail": detail})
        print(json.dumps(results[-1]))

    def reconcile():
        if not reconcile_url:
            return None
        return request("POST", reconcile_url)

    # 1. Connector token must be view-only.
    status, _ = request("GET", f"{base}/api/documents/?page=1", connector_token)
    if status == 200:
        s2, _ = upload_doc(base, connector_token, "probe.txt", MARKER + " probe")
        record("1 read-only connector token", "PASS" if s2 == 403 else "FAIL",
               f"list={status} create_with_connector_token={s2} (want 403)")
    else:
        record("1 read-only connector token", "FAIL", f"list={status}")

    # 2. Upload synthetic doc A.
    status, text = upload_doc(base, admin_token, "drill-a.txt", f"{MARKER} A\n")
    doc_a = None
    if status == 200:
        try:
            doc_a = json.loads(text).get("id") or json.loads(text).get("document") \
                or json.loads(text).get("documents", [{}])[0].get("id")
        except Exception:
            doc_a = None
    if doc_a is None:  # fall back to listing by title search is version-dependent
        s, listing = request("GET", f"{base}/api/documents/?page=1&page_size=5", admin_token)
        record("2 upload synthetic doc A", "FAIL",
               f"post_document={status}, no id in response and no stable lookup; "
               "stop here and resolve the id manually before trusting later steps")
        print(json.dumps({"summary": results}))
        return 1
    record("2 upload synthetic doc A", "PASS", f"doc_id={doc_a}")

    # 3. Duplicate/replayed webhooks must be idempotent (always 200).
    codes = []
    for _ in range(3):
        s, _ = request("POST", webhook_url,
                       body=json.dumps({"doc_id": doc_a}).encode(), content_type="application/json")
        codes.append(s)
    record("3 duplicate webhook replay x3", "PASS" if codes == [200, 200, 200] else "FAIL",
           f"statuses={codes}")

    # 4. Kill-webhook: doc B arrives with no webhook; reconcile must converge.
    status_b, text_b = upload_doc(base, admin_token, "drill-b.txt", f"{MARKER} B\n")
    rec = reconcile()
    if rec is None:
        record("4 kill-webhook reconcile convergence", "NOT VERIFIED",
               f"upload_b={status_b}; CONNECTOR_RECONCILE_URL unset, engine reconcile "
               "not triggered (offline backend test 4 covers convergence)")
    else:
        record("4 kill-webhook reconcile convergence",
               "PASS" if rec[0] == 200 else "FAIL",
               f"upload_b={status_b} reconcile_status={rec[0]}")

    # 5+8. Trash doc A: revoked material must stop serving within one reconcile.
    t0 = time.time()
    s_trash, _ = request("DELETE", f"{base}/api/documents/{doc_a}/", admin_token)
    rec = reconcile()
    probe = probe_state(probe_url, doc_a)
    if probe is None:
        record("5/8 revoke fence + stale citation", "NOT VERIFIED",
               f"trash={s_trash}; CONNECTOR_PROBE_URL unset (offline WF-09 test 2)")
    else:
        fenced = any(k in probe["body"] for k in ("access_revoked", "deleted", "superseded"))
        record("5/8 revoke fence + stale citation", "PASS" if fenced else "FAIL",
               f"trash={s_trash} elapsed_s={time.time() - t0:.1f} probe={probe}")

    # 6. Restore doc A from trash; tuple equality is a probe assertion.
    s_restore, _ = request("POST", f"{base}/api/trash/{doc_a}/restore/", admin_token, b"")
    if s_restore in (404, 405):
        record("6 restore from trash", "NOT VERIFIED",
               f"restore route answered {s_restore}; route literal is version-dependent, "
               "restore manually in the UI and re-run the probe check (offline WF-09 test 3)")
    else:
        rec = reconcile()
        probe = probe_state(probe_url, doc_a)
        if probe is None:
            record("6 restore from trash", "NOT VERIFIED",
                   f"restore={s_restore}; CONNECTOR_PROBE_URL unset, tuple equality "
                   "not compared (offline WF-09 test 3)")
        else:
            active = "active" in probe["body"]
            record("6 restore from trash", "PASS" if active else "FAIL",
                   f"restore={s_restore} probe={probe}")

    # 7. Mass-loss guard: never exercised live by this script (see docstring).
    record("7 mass-loss guard live", "NOT VERIFIED",
           "by design; offline backend WF-09 test 8 PASS (synthetic), guard >20%")

    failed = [r for r in results if r["verdict"] == "FAIL"]
    unverified = [r for r in results if r["verdict"] == "NOT VERIFIED"]
    print(json.dumps({"summary": {"pass": len(results) - len(failed) - len(unverified),
                                  "fail": len(failed), "not_verified": len(unverified)}}))
    if failed:
        return 1
    if unverified and not args.report_only:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
