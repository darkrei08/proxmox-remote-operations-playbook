"""PEC/eml payload construction (Stage 4 slice 5).

Extracted verbatim from pec_organizer.py: document classification,
generic payload building, PEC header parsing, optional LLM summary,
daticert-correlated PEC payload construction (parent/child
provenance preserved), and MIME attachment extraction with
attachment identity. pec_organizer re-exports these names.
"""
from __future__ import annotations

import importlib.util
import json
import urllib.request
from email import policy
from email.parser import BytesParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "daticert_parser", HERE / "daticert_parser.py")
daticert = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(daticert)


KIND_BY_EXT = {
    ".eml": ("email", "message/rfc822"),
    ".xml": ("xml", "application/xml"),
    ".p7m": ("signed-xml", "application/pkcs7-mime"),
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
                          "excel": "Excel", "image": "Image", "xml": "XML",
                          "signed-xml": "XML"}.get(kind, "Document"),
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







def _attachments(eml_path=None, *, data=None):
    """Yield (filename, bytes, content_type) for each MIME attachment.

    The raw .eml is NOT uploaded: Paperless mail parsing needs an
    external converter (Gotenberg) that this stack does not run, so
    attachments are the consumable documents (measured 2026-12-12).
    """
    msg = BytesParser(policy=policy.default).parsebytes(
        data if data is not None else Path(eml_path).read_bytes())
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

