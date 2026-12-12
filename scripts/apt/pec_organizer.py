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


# --- generic document classification (operator direction 2026-12-12):
# the organizer must accept EML (raw), XML, PDF, TXT/Markdown/README,
# DOCX, XLSX/CSV and images, categorizing each -- not only PEC receipts.
KIND_BY_EXT = {
    ".eml": ("email", "message/rfc822"),
    ".xml": ("xml", "application/xml"),
    ".pdf": ("pdf", "application/pdf"),
    ".txt": ("text", "text/plain"),
    ".md": ("markdown", "text/markdown"),
    ".docx": ("word", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".xlsx": ("excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ".csv": ("excel", "text/csv"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".tif": ("image", "image/tiff"),
    ".tiff": ("image", "image/tiff"),
}


def classify_document(path):
    """Return (kind, mime) by extension; README (any dir) is markdown."""
    name = Path(path).name.lower()
    if name == "readme" or name.startswith("readme."):
        return "markdown", "text/markdown"
    return KIND_BY_EXT.get(Path(path).suffix.lower(), ("other", "application/octet-stream"))


def build_generic_payload(path, *, synthetic=False):
    kind, mime = classify_document(path)
    stem = Path(path).stem
    tags = [kind]
    if synthetic:
        tags.append("apt-synthetic")
    return {
        "title": stem,
        "kind": kind,
        "mime": mime,
        "document_type": {"email": "PEC", "pdf": "PDF", "word": "Word",
                          "excel": "Excel", "image": "Image", "xml": "XML"}.get(kind, "Document"),
        "tags": sorted(set(tags)),
        "source_file": str(path),
    }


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



def _api(base, token, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Authorization": f"Token {token}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8") or "null")


def _get_or_create(base, token, endpoint, name):
    """Paperless tags/correspondents/document_types are ID-keyed."""
    listing = _api(base, token, "GET", endpoint + "?page=1")
    for item in listing.get("results", []):
        if item.get("name") == name:
            return item["id"]
    created = _api(base, token, "POST", endpoint, {"name": name})
    return created["id"]


def _attachments(eml_path):
    """Yield (filename, bytes, content_type) for each MIME attachment.

    The raw .eml is NOT uploaded: Paperless mail parsing needs an
    external converter (Gotenberg) that this stack does not run, so
    attachments are the consumable documents (measured 2026-12-12).
    """
    msg = BytesParser(policy=policy.default).parsebytes(Path(eml_path).read_bytes())
    out = []
    for part in msg.iter_attachments():
        filename = part.get_filename() or "attachment"
        payload = part.get_payload(decode=True) or b""
        out.append((filename, payload, part.get_content_type()))
    if not out:
        # No attachments: fall back to the plain-text body as .txt so
        # the original is still consumable/searchable in the UI.
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain" and not part.get_filename():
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
        out.append(("original.txt", body.encode(), "text/plain"))
    return out



def _wait_timeout_s():
    try:
        return float(os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S", "120"))
    except ValueError:
        return 120.0


def _find_document(base, token, *, original_filename=None, title=None, timeout_s=120.0):
    """Poll GET /api/documents/ until a consumed doc matches, or None.

    Match keys (consumer is async, filename/title in the API may be
    the stored original name or the generated title): prefer exact
    original_file_name, then exact title, then newest document.
    Poll interval 3s, bounded by timeout_s (0 = single check).
    """
    import time as _time
    deadline = _time.monotonic() + max(0.0, timeout_s)
    last = None
    while True:
        listing = _api(base, token, "GET", "/api/documents/?page=1&page_size=25")
        results = listing.get("results", []) if isinstance(listing, dict) else []
        last = results or last
        for doc in results:
            if original_filename and doc.get("original_file_name") == original_filename:
                return doc
        for doc in results:
            if title and doc.get("title") == title:
                return doc
        if results and original_filename is None and title is None:
            return results[0]
        if _time.monotonic() >= deadline:
            return None
        _time.sleep(3)


def apply_metadata(base, token, doc_id, payload, *, tag_ids, corr_id, dt_id):
    """PATCH title/tags/correspondent/document_type by resolved IDs."""
    body = {"title": payload["title"], "tags": tag_ids}
    if corr_id is not None:
        body["correspondent"] = corr_id
    if dt_id is not None:
        body["document_type"] = dt_id
    return _api(base, token, "PATCH", f"/api/documents/{doc_id}/", body)


XML_UNSUPPORTED_REASON = (
    "Paperless rejects XML documents at upload (measured HTTP 400: "
    "'File type text/xml not supported'); XML stays a parsed record "
    "via daticert/XML tooling, never a Paperless document."
)


def post_attachments(base, token, eml_path, payload):
    """Upload documents via Paperless post_document, metadata by IDs.

    PEC path: the raw .eml is uploaded FIRST (operator direction:
    every document type is a first-class input). Paperless mail
    parsing needs an external converter (Gotenberg) this stack does
    not run, so if the raw-.eml task produces no document the
    attachments are uploaded as fallback (measured 2026-12-12).
    Generic path (build_generic_payload sources): the file itself.
    Returns task ids + resolved metadata IDs; the caller polls.
    """
    import uuid as _uuid
    tag_ids = [_get_or_create(base, token, "/api/tags/", t) for t in payload["tags"]]
    corr_name = payload.get("correspondent") or ""
    corr_id = _get_or_create(base, token, "/api/correspondents/", corr_name) if corr_name else None
    dt_id = _get_or_create(base, token, "/api/document_types/", payload["document_type"])

    def _upload(filename, blob, ctype):
        boundary = "----pecorganizer" + _uuid.uuid4().hex
        parts = [(f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; "
                  f"filename=\"{filename}\"\r\nContent-Type: {ctype}\r\n\r\n").encode() + blob + b"\r\n",
                 f"--{boundary}--\r\n".encode()]
        req = urllib.request.Request(
            base + "/api/documents/post_document/",
            data=b"".join(parts),
            headers={"Authorization": f"Token {token}",
                     "Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST")
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))

    created = []
    src = payload.get("source_file")
    if src and Path(src).exists() and classify_document(src)[0] != "email":
        kind, mime = classify_document(src)
        if kind == "xml":
            return {"tasks": [{"filename": Path(src).name, "kind": kind,
                               "state": "unsupported_by_paperless",
                               "reason": XML_UNSUPPORTED_REASON}],
                    "tag_ids": tag_ids, "correspondent_id": corr_id,
                    "document_type_id": dt_id, "metadata_patch": []}
        created.append({"task": _upload(Path(src).name, Path(src).read_bytes(), mime),
                        "filename": Path(src).name, "kind": kind})
    else:
        raw = Path(eml_path).read_bytes()
        created.append({"task": _upload(Path(eml_path).name, raw, "message/rfc822"),
                        "filename": Path(eml_path).name, "kind": "email-raw"})
        for filename, blob, ctype in _attachments(eml_path):
            created.append({"task": _upload(filename, blob, ctype),
                            "filename": filename, "kind": "attachment"})
    patched = []
    timeout_s = _wait_timeout_s()
    for item in created:
        doc = _find_document(base, token, original_filename=item.get("filename"),
                             title=payload.get("title"), timeout_s=timeout_s)
        if doc is None:
            patched.append({"filename": item.get("filename"), "state": "not_consumed"})
            continue
        try:
            apply_metadata(base, token, doc["id"], payload,
                           tag_ids=tag_ids, corr_id=corr_id, dt_id=dt_id)
            patched.append({"filename": item.get("filename"), "state": "patched",
                            "document_id": doc["id"]})
        except Exception as exc:  # recorded, upload verdict stays visible
            patched.append({"filename": item.get("filename"), "state": "patch_failed",
                            "document_id": doc["id"], "error": f"{type(exc).__name__}: {exc}"[:200]})
    return {"tasks": created, "tag_ids": tag_ids,
            "correspondent_id": corr_id, "document_type_id": dt_id,
            "metadata_patch": patched}


def main(argv=None):
    ap = argparse.ArgumentParser(description="PEC -> Paperless organizer (dry-run default)")
    ap.add_argument("original", nargs="?", default=None)
    ap.add_argument("--file", default=None, help="generic document: eml/xml/pdf/txt/md/docx/xlsx/png/jpg")
    ap.add_argument("receipts", nargs="*")
    ap.add_argument("--synthetic", action="store_true",
                    help="add apt-synthetic tag (synthetic fixture runs)")
    ap.add_argument("--post", action="store_true",
                    help="upload to Paperless (env PAPERLESS_BASE_URL/PAPERLESS_API_TOKEN)")
    ap.add_argument("--llm-url", default=None,
                    help="local LLM base URL, e.g. http://127.0.0.1:11434 (key from LOCAL_LLM_API_KEY)")
    args = ap.parse_args(argv)
    if args.file:
        payload = build_generic_payload(args.file, synthetic=args.synthetic)
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        if not args.post:
            return 0
        base = os.environ.get("PAPERLESS_BASE_URL", "").rstrip("/")
        token = os.environ.get("PAPERLESS_API_TOKEN", "")
        if not base or not token:
            print(json.dumps({"error": "PAPERLESS_BASE_URL/PAPERLESS_API_TOKEN unset"}))
            return 2
        print(json.dumps({"uploaded": post_attachments(base, token, args.file, payload)}))
        return 0
    if not args.original:
        ap.error("original PEC .eml required unless --file is given")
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
        uploaded = post_attachments(base, token, args.original, payload)
        print(json.dumps({"uploaded": uploaded}))
    if payload["receipts"] and not payload["all_matched"]:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
