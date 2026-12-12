#!/usr/bin/env python3
"""PEC organizer: daticert correlation -> Paperless document payload.

APT downstream helper (scripts/apt/, WF-01 gate unchanged: synthetic
fixtures only until the operator resolves ownership). Takes one
original PEC .eml plus its receipt .eml files, runs the existing
daticert parser/correlation (#100), and builds the Paperless-ngx
upload payload that *organizes* the document in the UI:

- title: original Subject (fallback: synthetic marker, never salvaged)
- correspondent: sender address of the original (string; the caller
  resolves/creates the Paperless correspondent object)
- tags: pec, apt-synthetic (only with --synthetic), accettazione and/or
  consegna when the matching receipt kind is observed, plus
  pec-correlated only when build_correlation reports all matched
- document_type: "PEC" (caller maps to a Paperless document type)

Dry-run by default: prints the payload JSON and exits 0 without any
network call. --post actually uploads to a running Paperless instance
(PAPERLESS_BASE_URL + PAPERLESS_API_TOKEN env; token never printed).
Quarantined/unmatched receipts never gain the pec-correlated tag and
are listed under "receipts" with reason codes; the payload is still
built for the original so a human can review it in the UI.

Optional LLM summary (--llm-url + LOCAL_LLM_API_KEY): POSTs the
original subject/body to the local stub/llama.cpp endpoint and stores
the returned text under "llm_summary". Failure is recorded, never
fatal, and never sent anywhere else (no cloud fallback, WF-11).

CLI:
  pec_organizer.py ORIGINAL.eml RECEIPT... [--synthetic] [--dry-run]
  pec_organizer.py ORIGINAL.eml RECEIPT... --post [--llm-url URL]
Exit: 0 payload built (dry-run) / uploaded; 3 quarantined or unmatched
receipt present (payload still printed); 2 usage/IO.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import urllib.request
from email import policy
from email.parser import BytesParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("daticert_parser", HERE / "daticert_parser.py")
daticert = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(daticert)


def _original_headers(eml_path):
    data = Path(eml_path).read_bytes()
    msg = BytesParser(policy=policy.default).parsebytes(data)
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                try:
                    body = part.get_content()
                except Exception:
                    body = ""
                break
    else:
        try:
            body = msg.get_content() or ""
        except Exception:
            body = ""
    return {
        "message_id": str(msg.get("Message-ID") or ""),
        "subject": str(msg.get("Subject") or "").strip(),
        "from": str(msg.get("From") or "").strip(),
        "to": str(msg.get("To") or "").strip(),
        "body": body.strip(),
    }


def _llm_summary(url, api_key, subject, body):
    prompt = f"Subject: {subject}\n\n{body}".strip()
    req = {
        "model": "local-stub-extractive-v1",
        "messages": [{"role": "user", "content": prompt}],
    }
    http_req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(req).encode(),
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(http_req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"]


def build_payload(original_eml, receipt_emls, *, synthetic=False,
                  llm_url=None, llm_key=None):
    headers = _original_headers(original_eml)
    correlation = daticert.build_correlation(original_eml, list(receipt_emls))
    receipts = correlation.get("receipts", [])
    kinds = sorted({r.get("kind") for r in receipts if r.get("kind")})
    tags = ["pec"]
    if synthetic:
        tags.append("apt-synthetic")
    for k in kinds:
        if k in ("acceptance", "delivery"):
            tags.append("accettazione" if k == "acceptance" else "consegna")
    all_matched = bool(receipts) and all(r.get("state") == "matched" for r in receipts)
    if all_matched:
        tags.append("pec-correlated")
    summary = None
    llm_error = None
    if llm_url:
        try:
            summary = _llm_summary(llm_url, llm_key or "", headers["subject"], headers["body"])
        except Exception as exc:  # recorded, never fatal, no fallback call
            llm_error = f"{type(exc).__name__}: {exc}"[:200]
    payload = {
        "title": headers["subject"] or "(senza oggetto)",
        "correspondent": headers["from"],
        "document_type": "PEC",
        "tags": sorted(set(tags)),
        "original_message_id": headers["message_id"],
        "receipts": [
            {"kind": r.get("kind"), "state": r.get("state"),
             "reason_codes": r.get("reason_codes", []),
             "natural_key": r.get("natural_key")}
            for r in receipts
        ],
        "all_matched": all_matched,
    }
    if summary is not None:
        payload["llm_summary"] = summary
    if llm_error is not None:
        payload["llm_error"] = llm_error
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser(description="PEC -> Paperless organizer (dry-run default)")
    ap.add_argument("original")
    ap.add_argument("receipts", nargs="*")
    ap.add_argument("--synthetic", action="store_true",
                    help="add apt-synthetic tag (synthetic fixture runs)")
    ap.add_argument("--post", action="store_true",
                    help="upload to Paperless (env PAPERLESS_BASE_URL/PAPERLESS_API_TOKEN)")
    ap.add_argument("--llm-url", default=None,
                    help="local LLM base URL, e.g. http://127.0.0.1:11434 (key from LOCAL_LLM_API_KEY)")
    args = ap.parse_args(argv)
    try:
        payload = build_payload(args.original, args.receipts,
                                synthetic=args.synthetic,
                                llm_url=args.llm_url,
                                llm_key=os.environ.get("LOCAL_LLM_API_KEY", ""))
    except FileNotFoundError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if args.post:
        base = os.environ.get("PAPERLESS_BASE_URL", "").rstrip("/")
        token = os.environ.get("PAPERLESS_API_TOKEN", "")
        if not base or not token:
            print(json.dumps({"error": "PAPERLESS_BASE_URL/PAPERLESS_API_TOKEN unset"}))
            return 2
        # Upload original .eml as document with metadata form fields.
        import uuid
        boundary = "----pecorganizer" + uuid.uuid4().hex
        eml_bytes = Path(args.original).read_bytes()
        parts = []
        def field(name, value):
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode())
        field("title", payload["title"])
        field("correspondent", payload["correspondent"])
        field("document_type", payload["document_type"])
        for t in payload["tags"]:
            field("tags", t)
        parts.append(
            (f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; "
             f"filename=\"{Path(args.original).name}\"\r\n"
             "Content-Type: message/rfc822\r\n\r\n").encode() + eml_bytes + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(
            base + "/api/documents/post_document/",
            data=b"".join(parts),
            headers={"Authorization": f"Token {token}",
                     "Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            print(json.dumps({"upload_status": resp.status}))
    if payload["receipts"] and not payload["all_matched"]:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
