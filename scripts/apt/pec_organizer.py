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
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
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


def _find_document(base, token, *, original_filename=None, title=None, timeout_s=120.0,
                   filename_only=False, exclude_ids=frozenset()):
    """Poll GET /api/documents/ until a consumed doc matches, or None.

    Match keys (consumer is async, filename/title in the API may be
    the stored original name or the generated title): prefer exact
    original_file_name, then exact title, then newest document.
    Docs whose id is in exclude_ids (present before upload) never
    match, so a re-ingested or same-stem derivative cannot PATCH a
    pre-existing document. Poll interval 3s, bounded by timeout_s
    (0 = single check).
    """
    import time as _time
    deadline = _time.monotonic() + max(0.0, timeout_s)
    last = None
    while True:
        listing = _api(base, token, "GET", "/api/documents/?page=1&page_size=100")
        results = [d for d in (listing.get("results", []) if isinstance(listing, dict) else [])
                   if d.get("id") not in exclude_ids]
        last = results or last
        for doc in results:
            if original_filename and doc.get("original_file_name") == original_filename:
                return doc
        if not filename_only:
            for doc in results:
                if title and doc.get("title") == title:
                    return doc
        if results and original_filename is None and title is None:
            return results[0]
        if _time.monotonic() >= deadline:
            return None
        _time.sleep(3)


def _document_ids(base, token):
    """IDs of ALL documents present now (pre-upload baseline).

    Paginates every page and raises on failure or malformed
    responses: callers must abort rather than proceed with an
    empty (no-exclusion) baseline (DI-01 #245).
    """
    ids = set()
    page = 1
    while True:
        listing = _api(base, token, "GET",
                       f"/api/documents/?page={page}&page_size=100")
        if not isinstance(listing, dict) or not isinstance(listing.get("results"), list):
            raise RuntimeError("documents list response malformed")
        for doc in listing["results"]:
            if isinstance(doc, dict) and doc.get("id") is not None:
                ids.add(doc["id"])
        total = listing.get("count")
        if not listing["results"] or (isinstance(total, int) and len(ids) >= total):
            return frozenset(ids)
        page += 1


def _task_outcome(base, token, task_id, timeout_s=120.0):
    """Poll GET /api/tasks/?task_id=<id> until a terminal state.

    Paperless 3.5.1: post_document returns the Celery task UUID;
    the task record exposes status + result_data.document_id
    (or result_data.duplicate_of for duplicate consumption).
    Returns (state, document_id, detail) with state in
    success | duplicate | failed | no_document | ambiguous | pending.
    `pending` means no terminal record within timeout; every
    terminal state is authoritative and never falls back to
    filename matching (strict correlation, #250).
    """
    import time as _time
    from urllib.parse import quote as _quote
    deadline = _time.monotonic() + max(0.0, timeout_s)
    while True:
        try:
            data = _api(base, token, "GET",
                        "/api/tasks/?task_id=" + _quote(str(task_id), safe=""))
        except Exception:
            data = None
        results = data.get("results") if isinstance(data, dict) else data
        rec = None
        if isinstance(results, list):
            for item in results:
                if isinstance(item, dict) and str(item.get("task_id")) == str(task_id):
                    rec = item
                    break
            if rec is None and len(results) == 1 and isinstance(results[0], dict):
                rec = results[0]  # server filtered by task_id
        if rec is not None:
            status = str(rec.get("status") or "").lower()
            rd = rec.get("result_data") if isinstance(rec.get("result_data"), dict) else {}
            if status == "success":
                # Strict identity (#250): related_document_ids also
                # carries duplicate_of upstream. Multiplicity or any
                # contradiction is ambiguous - never pick the first id.
                doc_id = rd.get("document_id")
                dup_id = rd.get("duplicate_of")
                distinct = list(dict.fromkeys(
                    rec.get("related_document_ids") or []))
                if doc_id is not None and dup_id is not None:
                    return ("ambiguous", None,
                            "document_id and duplicate_of both set")
                if doc_id is not None:
                    if distinct and set(distinct) != {doc_id}:
                        return ("ambiguous", None,
                                "document_id contradicts related_document_ids")
                    return ("success", doc_id, "")
                if dup_id is not None:
                    if distinct and set(distinct) != {dup_id}:
                        return ("ambiguous", None,
                                "duplicate_of contradicts related_document_ids")
                    return ("duplicate", dup_id, "")
                if len(distinct) == 1:
                    return ("success", distinct[0], "")
                if len(distinct) > 1:
                    return ("ambiguous", None, "multiple related_document_ids")
                return ("no_document", None, "task success without document_id")
            if status in ("failure", "revoked"):
                detail = str(rd.get("message") or rd.get("error") or status)
                return ("failed", None, _clean(detail, 200))
        if _time.monotonic() >= deadline:
            return ("pending", None, "task record not terminal within timeout")
        _time.sleep(min(3.0, max(0.0, deadline - _time.monotonic())))


def apply_metadata(base, token, doc_id, payload, *, tag_ids, corr_id, dt_id):
    """PATCH title/tags/correspondent/document_type by resolved IDs."""
    body = {"title": payload["title"], "tags": tag_ids}
    if corr_id is not None:
        body["correspondent"] = corr_id
    if dt_id is not None:
        body["document_type"] = dt_id
    return _api(base, token, "PATCH", f"/api/documents/{doc_id}/", body)


# --- XML-first ingestion (2026-12-12): Paperless rejects raw XML at
# upload (measured HTTP 400 'File type text/xml not supported'), so
# the organizer preserves the original bytes (sha256 recorded here
# and in the derivative header), extracts fields deterministically,
# and uploads a generated PDF derivative that the native
# consumer ingests. Extraction never trusts signatures: P7M payload
# is unwrapped with openssl -noverify (content extraction only).


# Bounds mirror daticert_parser (the sibling hardened XML path):
# same byte/element caps, DOCTYPE/ENTITY scan, resolve_entities=False.
XML_MAX_BYTES = daticert.DEFAULT_MAX_BYTES
XML_MAX_ELEMENTS = daticert.DEFAULT_MAX_ELEMENTS
_XML_FIELD_LIMITS = {"numero": 64, "data": 64, "totale_documento": 64,
                     "cedente": 200, "cessionario": 200, "causale": 500}


def _local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _clean(value, limit=200):
    """Collapse whitespace (no forged derivative lines) and truncate."""
    return " ".join(str(value).split())[:limit] or None


def _path_text(root, *path_locals):
    """Text at an anchored direct-children path (local names).

    Collects every matching child per level and returns the first
    non-empty final text, so decoys elsewhere in the document and
    empty sibling elements cannot shadow the real field.
    """
    current = [root]
    for name in path_locals:
        nxt = [cand for node in current for cand in list(node)
               if _local(cand.tag) == name]
        if not nxt:
            return None
        current = nxt
    for node in current:
        text = _clean(node.text or "", 500)
        if text:
            return text
    return None


def _parse_xml(data):
    """Hardened parse (daticert pattern): size, DOCTYPE scan, entity cap."""
    if len(data) > XML_MAX_BYTES:
        raise ValueError(f"xml_too_large: {len(data)} > {XML_MAX_BYTES} bytes")
    upper = data.upper()
    if any(pattern in upper for pattern in daticert._DOCTYPE_ENTITY_PATTERNS):
        raise ValueError("xml_doctype_or_entity_forbidden")
    try:
        parser = ET.XMLParser(resolve_entities=False)  # type: ignore[call-arg]
    except TypeError:
        parser = ET.XMLParser()
    root = ET.fromstring(data, parser=parser)
    if sum(1 for _ in root.iter()) > XML_MAX_ELEMENTS:
        raise ValueError(f"xml_too_many_elements: > {XML_MAX_ELEMENTS}")
    return root


def extract_xml_fields(data):
    """Anchored FatturaPA extraction (namespace-agnostic local names).

    Only FatturaElettronica roots yield fields, taken from their
    schema paths under FatturaElettronicaBody; other roots return
    just the root tag, so generic XML is never mistitled.
    """
    root = _parse_xml(data)
    fields = {"root": _local(root.tag)}
    if fields["root"] != "FatturaElettronica":
        return fields
    body = ("FatturaElettronicaBody",)
    doc = body + ("DatiGenerali", "DatiGeneraliDocumento")
    wanted = {
        "numero": doc + ("Numero",),
        "data": doc + ("Data",),
        "totale_documento": doc + ("TotaleDocumento",),
        "causale": doc + ("Causale",),
        "cedente": body + ("CedentePrestatore", "DatiAnagrafici", "Denominazione"),
        "cessionario": body + ("CessionarioCommittente", "DatiAnagrafici", "Denominazione"),
    }
    for key, path_locals in wanted.items():
        value = _path_text(root, *path_locals)
        if value:
            fields[key] = _clean(value, _XML_FIELD_LIMITS.get(key, 200))
    return fields


SIGNATURE_UNVERIFIED = "UNVERIFIED (content extraction only, openssl -noverify; no trust claim)"


def extract_p7m_payload(data):
    """Unwrap a CMS/P7M payload via openssl (no trust verification)."""
    if len(data) > XML_MAX_BYTES:
        raise ValueError(f"p7m_too_large: {len(data)} > {XML_MAX_BYTES} bytes")
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "in.p7m"
        dst = Path(td) / "out.xml"
        src.write_bytes(data)
        last_err = ""
        for inform in ("DER", "SMIME"):
            proc = subprocess.run(
                ["openssl", "smime", "-verify", "-noverify", "-inform", inform,
                 "-in", str(src), "-out", str(dst)],
                capture_output=True, text=True, timeout=60)
            if proc.returncode == 0 and dst.exists():
                payload = dst.read_bytes()
                if len(payload) > XML_MAX_BYTES:
                    raise ValueError(f"p7m_payload_too_large: {len(payload)} > {XML_MAX_BYTES} bytes")
                return payload
            last_err = _clean(proc.stderr or proc.stdout, 200) or ""
        raise ValueError(f"openssl p7m extraction failed: {last_err}")


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pdf_escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_pdf_derivative(text):
    """Deterministic minimal text PDF (no timestamps/IDs/metadata)."""
    wrapped = []
    for raw in text.splitlines():
        line = raw
        while len(line) > 92:
            cut = line.rfind(" ", 0, 93)
            if cut <= 0:
                wrapped.append(line[:92])
                line = line[92:]
                continue
            wrapped.append(line[:cut])
            line = line[cut + 1:]
        wrapped.append(line)
    pages = [wrapped[i:i + 48] for i in range(0, max(1, len(wrapped)), 48)]
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        (f"<< /Type /Pages /Kids ["
         + " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
         + f"] /Count {len(pages)} >>").encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >>",
    ]
    for i, page_lines in enumerate(pages):
        stream_lines = [b"BT /F1 11 Tf 14 TL 50 790 Td"]
        for line in page_lines:
            safe = _pdf_escape(line).encode("cp1252", errors="replace")
            stream_lines.append(b"(" + safe + b") Tj T*")
        stream_lines.append(b"ET")
        stream = b"\n".join(stream_lines)
        objects.append(
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
             f"/Contents {5 + 2 * i} 0 R "
             f"/Resources << /Font << /F1 3 0 R >> >> >>").encode())
        objects.append(b"<< /Length " + str(len(stream)).encode()
                       + b" >>\nstream\n" + stream + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{idx} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def xml_first_info(path=None, *, data=None, name=None):
    """Preservation + extraction record and deterministic derivative.

    File mode (path) or in-memory mode (data+name, e.g. a PEC
    attachment blob): identical record and derivative either way.
    """
    src_name = name if data is not None else Path(path).name
    kind, _mime = classify_document(src_name)
    size = len(data) if data is not None else Path(path).stat().st_size
    info = {
        "kind": kind,
        "derivative_filename": Path(src_name).stem + ".pdf",
        "size": size,
    }
    if kind == "signed-xml":
        info["signature"] = SIGNATURE_UNVERIFIED
    if size > XML_MAX_BYTES:
        info["sha256"] = (hashlib.sha256(data).hexdigest() if data is not None
                          else _sha256_file(path))
        fields = {"error": f"xml_too_large: {size} > {XML_MAX_BYTES} bytes"}
    else:
        if data is None:
            data = Path(path).read_bytes()
        info["sha256"] = hashlib.sha256(data).hexdigest()
        try:
            xml_data = extract_p7m_payload(data) if kind == "signed-xml" else data
            fields = extract_xml_fields(xml_data)
        except Exception as exc:  # recorded in derivative, never silent
            fields = {"error": _clean(f"{type(exc).__name__}: {exc}", 300)}
    info["fields"] = fields
    lines = [
        "XML-FIRST DERIVATIVE (original preserved separately)",
        f"source: {_clean(src_name, 200)}",
        f"sha256: {info['sha256']}",
        f"kind: {kind}",
    ]
    if kind == "signed-xml":
        lines.append(f"signature: {SIGNATURE_UNVERIFIED}")
    for key in ("root", "numero", "data", "cedente", "cessionario",
                "totale_documento", "causale", "error"):
        if key in fields:
            lines.append(f"{key}: {fields[key]}")
    info["derivative_text"] = "\n".join(lines) + "\n"
    info["derivative_bytes"] = render_pdf_derivative(info["derivative_text"])
    info["derivative_mime"] = "application/pdf"
    return info


def build_xml_payload(path, *, synthetic=False, info=None):
    """Payload from a pre-computed xml_first_info (shared with --post)."""
    payload = build_generic_payload(path, synthetic=synthetic)
    info = info if info is not None else xml_first_info(path)
    fields = info["fields"]
    if fields.get("root") == "FatturaElettronica" and fields.get("numero") and fields.get("data"):
        payload["title"] = f"Fattura {fields['numero']} del {fields['data']}"
    payload["tags"] = sorted(set(payload["tags"] + ["xml-first"]))
    payload["xml_first"] = {
        "original_sha256": info["sha256"],
        "original_size": info["size"],
        "derivative_filename": info["derivative_filename"],
        "fields": fields,
    }
    if info["kind"] == "signed-xml":
        payload["xml_first"]["signature"] = SIGNATURE_UNVERIFIED
        payload["xml_first"]["signature_unverified"] = True
    return payload


def post_attachments(base, token, eml_path, payload, *, xml_info=None):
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

    # Baseline before any upload: every poll excludes these IDs so
    # re-ingestion/same-stem cannot PATCH a pre-existing doc. If the
    # baseline cannot be read, abort BEFORE uploading (DI-01): an
    # empty baseline would silently disable the exclusion.
    try:
        baseline_ids = _document_ids(base, token)
    except Exception as exc:
        return {"tasks": [], "tag_ids": tag_ids,
                "correspondent_id": corr_id, "document_type_id": dt_id,
                "metadata_patch": [],
                "baseline_error": _clean(f"{type(exc).__name__}: {exc}", 200)}
    created = []
    src = payload.get("source_file")
    if src and Path(src).exists() and classify_document(src)[0] != "email":
        kind, mime = classify_document(src)
        if kind in ("xml", "signed-xml"):
            info = xml_info if xml_info is not None else xml_first_info(src)
            item = {"task": _upload(info["derivative_filename"],
                                    info["derivative_bytes"],
                                    info.get("derivative_mime", "application/pdf")),
                    "filename": info["derivative_filename"],
                    "source_filename": Path(src).name,
                    "kind": "xml-derivative",
                    "original_sha256": info["sha256"]}
            if info["fields"].get("error"):
                item["extraction_error"] = info["fields"]["error"]
            created.append(item)
        else:
            created.append({"task": _upload(Path(src).name, Path(src).read_bytes(), mime),
                            "filename": Path(src).name, "kind": kind})
    else:
        raw = Path(eml_path).read_bytes()
        created.append({"task": _upload(Path(eml_path).name, raw, "message/rfc822"),
                        "filename": Path(eml_path).name, "kind": "email-raw"})
        for filename, blob, ctype in _attachments(eml_path):
            if classify_document(filename)[0] in ("xml", "signed-xml"):
                # XML-first also inside PEC: Paperless cannot consume
                # raw XML/P7M, so upload the deterministic derivative.
                info = xml_first_info(data=blob, name=filename)
                item = {"task": _upload(info["derivative_filename"],
                                        info["derivative_bytes"],
                                        info.get("derivative_mime", "application/pdf")),
                        "filename": info["derivative_filename"],
                        "source_filename": filename,
                        "kind": "xml-derivative",
                        "attachment": True,
                        "original_sha256": info["sha256"]}
                if info["fields"].get("error"):
                    item["extraction_error"] = info["fields"]["error"]
                created.append(item)
            else:
                created.append({"task": _upload(filename, blob, ctype),
                                "filename": filename, "kind": "attachment"})
    patched = []
    timeout_s = _wait_timeout_s()
    seen_ids = set()
    for item in created:
        record = {"filename": item.get("filename")}
        if item.get("extraction_error"):
            record["extraction_error"] = item["extraction_error"]
        task_id = item.get("task") if isinstance(item.get("task"), str) else None
        if task_id:
            record["task_id"] = task_id
        # DI-01 + strict follow-up (#250): the upload's own task is
        # authoritative. No terminal task identity within the bounded
        # poll means pending reconciliation - filename matching alone
        # never authorizes a PATCH or a durable association.
        if task_id:
            tstate, doc_id, detail = _task_outcome(base, token, task_id,
                                                   timeout_s=timeout_s)
        else:
            tstate, doc_id, detail = "pending", None, "no task id returned"
        if tstate == "duplicate":
            seen_ids.add(doc_id)
            patched.append({**record, "state": "duplicate", "document_id": doc_id})
            continue
        if tstate == "failed":
            patched.append({**record, "state": "task_failed", "error": detail})
            continue
        if tstate == "no_document":
            patched.append({**record, "state": "task_no_document", "error": detail})
            continue
        if tstate == "ambiguous":
            patched.append({**record, "state": "ambiguous", "error": detail})
            continue
        if tstate != "success":
            patched.append({**record, "state": "pending_reconciliation",
                            "error": detail})
            continue
        else:
            try:
                _api(base, token, "GET", f"/api/documents/{doc_id}/")
            except Exception as exc:
                patched.append({**record, "state": "task_doc_missing",
                                "document_id": doc_id,
                                "error": _clean(f"{type(exc).__name__}: {exc}", 200)})
                continue
        if doc_id in seen_ids:
            patched.append({**record, "state": "duplicate_document",
                            "document_id": doc_id})
            continue
        seen_ids.add(doc_id)
        try:
            apply_metadata(base, token, doc_id, payload,
                           tag_ids=tag_ids, corr_id=corr_id, dt_id=dt_id)
            patched.append({**record, "state": "patched", "document_id": doc_id})
        except Exception as exc:  # recorded, upload verdict stays visible
            patched.append({**record, "state": "patch_failed", "document_id": doc_id,
                            "error": _clean(f"{type(exc).__name__}: {exc}", 200)})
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
    xml_info = None
    if args.file:
        if classify_document(args.file)[0] in ("xml", "signed-xml"):
            xml_info = xml_first_info(args.file)
            payload = build_xml_payload(args.file, synthetic=args.synthetic, info=xml_info)
        else:
            payload = build_generic_payload(args.file, synthetic=args.synthetic)
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        if not args.post:
            return 0
        base = os.environ.get("PAPERLESS_BASE_URL", "").rstrip("/")
        token = os.environ.get("PAPERLESS_API_TOKEN", "")
        if not base or not token:
            print(json.dumps({"error": "PAPERLESS_BASE_URL/PAPERLESS_API_TOKEN unset"}))
            return 2
        print(json.dumps({"uploaded": post_attachments(base, token, args.file, payload, xml_info=xml_info)}))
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
