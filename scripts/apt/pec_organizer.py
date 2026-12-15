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
import sys
import urllib.request
from email import policy
from email.parser import BytesParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("daticert_parser", HERE / "daticert_parser.py")
daticert = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(daticert)
_XSD_SPEC = importlib.util.spec_from_file_location("fatturapa_xsd", HERE / "fatturapa_xsd.py")
fatturapa_xsd = importlib.util.module_from_spec(_XSD_SPEC)
_XSD_SPEC.loader.exec_module(fatturapa_xsd)
_API_SPEC = importlib.util.spec_from_file_location(
    "paperless_api", HERE / "paperless_api.py")
paperless_api = importlib.util.module_from_spec(_API_SPEC)
_API_SPEC.loader.exec_module(paperless_api)
_FEX_SPEC = importlib.util.spec_from_file_location(
    "fatturapa_extract", HERE / "fatturapa_extract.py")
fatturapa_extract = importlib.util.module_from_spec(_FEX_SPEC)
_FEX_SPEC.loader.exec_module(fatturapa_extract)
_DERIV_SPEC = importlib.util.spec_from_file_location(
    "invoice_derivative", HERE / "invoice_derivative.py")
invoice_derivative = importlib.util.module_from_spec(_DERIV_SPEC)
_DERIV_SPEC.loader.exec_module(invoice_derivative)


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



# Stage 4: API transport in paperless_api.py (loaded above with
# the other sibling modules); names re-exported here.
_api = paperless_api._api
_get_or_create = paperless_api._get_or_create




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


_document_ids = paperless_api._document_ids
_task_outcome = paperless_api._task_outcome
apply_metadata = paperless_api.apply_metadata


# --- XML-first ingestion (2026-12-12): Paperless rejects raw XML at
# upload (measured HTTP 400 'File type text/xml not supported'), so
# the organizer preserves the original bytes (sha256 recorded here
# and in the derivative header), extracts fields deterministically,
# and uploads a generated PDF derivative that the native
# consumer ingests. Extraction never trusts signatures: P7M payload
# is unwrapped with openssl -noverify (content extraction only).


# Bounds mirror daticert_parser (the sibling hardened XML path):
# same byte/element caps, DOCTYPE/ENTITY scan, resolve_entities=False.
# Stage 4 slice 3: XML/FatturaPA extraction in fatturapa_extract.py
# (loaded above with the other sibling modules); re-exported here.
XML_MAX_BYTES = fatturapa_extract.XML_MAX_BYTES
XML_MAX_ELEMENTS = fatturapa_extract.XML_MAX_ELEMENTS
_XML_FIELD_LIMITS = fatturapa_extract._XML_FIELD_LIMITS
_local = fatturapa_extract._local
_path_text = fatturapa_extract._path_text
_parse_xml = fatturapa_extract._parse_xml
_anagrafica_name = fatturapa_extract._anagrafica_name
extract_xml_fields = fatturapa_extract.extract_xml_fields


_clean = fatturapa_extract._clean




INVOICE_MAX_PER_BODY = fatturapa_extract.INVOICE_MAX_PER_BODY
_decimal_or_none = fatturapa_extract._decimal_or_none
_path_elements = fatturapa_extract._path_elements
_first_path_text = fatturapa_extract._first_path_text
extract_fatturapa_invoice = fatturapa_extract.extract_fatturapa_invoice




SIGNATURE_UNVERIFIED = fatturapa_extract.SIGNATURE_UNVERIFIED
extract_p7m_payload = fatturapa_extract.extract_p7m_payload




# Stage 4 slice 4: derivative rendering in invoice_derivative.py
_pdf_escape = invoice_derivative._pdf_escape
render_pdf_derivative = invoice_derivative.render_pdf_derivative
_invoice_derivative_lines = invoice_derivative._invoice_derivative_lines


def xml_first_info(path=None, *, data=None, name=None):
    """Preservation + extraction record and deterministic derivative.

    File mode (path) or in-memory mode (data+name, e.g. a PEC
    attachment blob): identical record and derivative either way.
    """
    src_name = name if data is not None else Path(path).name
    kind, _mime = classify_document(src_name)
    if data is None:
        # Single snapshot: size, hash, extraction and preservation
        # all consume these exact bytes, never a second read.
        data = Path(path).read_bytes()
    size = len(data)
    info = {
        "kind": kind,
        "derivative_filename": Path(src_name).stem + ".pdf",
        "size": size,
        "data": data,
    }
    if kind == "signed-xml":
        info["signature"] = SIGNATURE_UNVERIFIED
    if size > fatturapa_extract.XML_MAX_BYTES:
        info["sha256"] = hashlib.sha256(data).hexdigest()
        fields = {"error": f"xml_too_large: {size} > {fatturapa_extract.XML_MAX_BYTES} bytes"}
    else:
        info["sha256"] = hashlib.sha256(data).hexdigest()
        try:
            xml_data = extract_p7m_payload(data) if kind == "signed-xml" else data
            fields = extract_xml_fields(xml_data)
            # FIN-03: advisory XSD record only; fields/preservation above
            # already stand (simplified extraction: FIN-05).
            if fields.get("root") in ("FatturaElettronica", "FatturaElettronicaSemplificata"):
                root_el = _parse_xml(xml_data)
                tag = root_el.tag if isinstance(root_el.tag, str) else ""
                ns = tag[1:].split("}", 1)[0] if tag.startswith("{") else ""
                local = _local(tag)
                try:
                    info["xsd"] = fatturapa_xsd.validate_fatturapa_xsd(xml_data, local, ns)
                except Exception:
                    info["xsd"] = {"xsd_status": "not_checked", "reason": "validation_error",
                                   "wellformed": True, "schema_file": None,
                                   "schema_sha256": None, "errors": []}
            # FIN-04: structured model on the already-unwrapped bytes
            # (re-parse only, bounded by the same _parse_xml caps).
            # Isolated try: a structured-model failure must never clobber
            # the FIN-02 fields extracted above (mirrors the FIN-03 guard).
            if fields.get("root") in ("FatturaElettronica", "FatturaElettronicaSemplificata"):
                try:
                    info["invoice"] = extract_fatturapa_invoice(xml_data)
                except Exception:
                    info["invoice_error"] = "structured_extraction_failed"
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
                "totale_documento", "causale", "tipo_documento",
                "regime_fiscale", "divisa", "cedente_id_paese",
                "cedente_id_codice", "cedente_codice_fiscale",
                "cessionario_id_paese", "cessionario_id_codice",
                "cessionario_codice_fiscale", "bodies"):
        if key in fields:
            lines.append(f"{key}: {fields[key]}")
    if "xsd" in info:
        lines.append(f"xsd_status: {_clean(info['xsd'].get('xsd_status'), 64)}")
        if info["xsd"].get("schema_file"):
            lines.append(f"xsd_schema: {_clean(info['xsd']['schema_file'], 200)}")
    if "invoice" in info:
        lines.append(f"bodies_structured: {len(info['invoice']['bodies'])}")
        lines.extend(_invoice_derivative_lines(info["invoice"]))
    if "error" in fields:
        lines.append(f"error: {fields['error']}")
    info["derivative_text"] = "\n".join(lines) + "\n"
    info["derivative_bytes"] = render_pdf_derivative(info["derivative_text"])
    info["derivative_mime"] = "application/pdf"
    return info


def build_xml_payload(path, *, synthetic=False, info=None):
    """Payload from a pre-computed xml_first_info (shared with --post)."""
    payload = build_generic_payload(path, synthetic=synthetic)
    info = info if info is not None else xml_first_info(path)
    fields = info["fields"]
    if fields.get("root") in ("FatturaElettronica", "FatturaElettronicaSemplificata") and fields.get("numero") and fields.get("data"):
        payload["title"] = f"Fattura {fields['numero']} del {fields['data']}"
    payload["tags"] = sorted(set(payload["tags"] + ["xml-first"]))
    payload["xml_first"] = {
        "original_sha256": info["sha256"],
        "original_size": info["size"],
        "derivative_filename": info["derivative_filename"],
        "fields": fields,
    }
    if "xsd" in info:
        payload["xml_first"]["xsd"] = info["xsd"]
    if "invoice" in info:
        payload["xml_first"]["invoice"] = info["invoice"]
    if info["kind"] == "signed-xml":
        payload["xml_first"]["signature"] = SIGNATURE_UNVERIFIED
        payload["xml_first"]["signature_unverified"] = True
    return payload


# Stage 4: preservation/store cluster lives in organizer_store.py;
# re-exported here so existing call sites and test patching seams
# (org._write_association, org._preserve_sources, ...) are unchanged.
_STORE_SPEC = importlib.util.spec_from_file_location(
    "organizer_store", HERE / "organizer_store.py")
organizer_store = importlib.util.module_from_spec(_STORE_SPEC)
_STORE_SPEC.loader.exec_module(organizer_store)
_manifest_lib = organizer_store._manifest_lib
_refuse_symlink_chain = organizer_store._refuse_symlink_chain
_store_original = organizer_store._store_original
_load_preserved = organizer_store._load_preserved
_build_manifest = organizer_store._build_manifest
_preserve_sources = organizer_store._preserve_sources
_association_path = organizer_store._association_path
_read_association = organizer_store._read_association
_write_association = organizer_store._write_association

def _source_kind_for(classify_kind):
    return {"xml": "xml", "signed-xml": "signed_container",
            "email": "email"}.get(classify_kind, "document")


def _eml_external_id(raw):
    mid = ""
    try:
        from email import policy as _policy
        from email.parser import BytesParser as _BytesParser
        mid = str(_BytesParser(policy=_policy.default).parsebytes(raw)["Message-ID"] or "").strip()
    except Exception:
        mid = ""
    if mid:
        return f"message-id:{mid}"
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def post_attachments(base, token, eml_path, payload, *, xml_info=None,
                     store_dir=None, tenant_class="personal"):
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
    # DI-02: preserve exact originals + commit WF-04 manifests BEFORE
    # any derivative generation or upload. store_dir is one physical
    # deployment directory (env PAPERLESS_ORGANIZER_STORE_DIR);
    # None disables preservation (pre-DI-02 behavior).
    preserve_records = []
    created = []
    src = payload.get("source_file")
    src_is_file = (bool(src) and Path(src).exists()
                   and classify_document(src)[0] != "email")
    # ONE read per source (Track B snapshot): preservation, hashing,
    # derivative generation and upload all consume the same bytes,
    # so a file changing mid-run cannot split the record.
    src_data = None
    if src_is_file:
        src_data = (xml_info or {}).get("data")
        if src_data is None:
            src_data = Path(src).read_bytes()
    eml_raw = None
    eml_attachments = []
    if not src_is_file:
        eml_raw = Path(eml_path).read_bytes()
        eml_attachments = _attachments(data=eml_raw)
    if store_dir:
        sources = []
        if src_is_file:
            skind0, smime0 = classify_document(src)
            sources.append({
                "data": src_data, "filename": Path(src).name,
                "mime_type": smime0, "source_kind": _source_kind_for(skind0),
                "system": "pec-organizer",
                "external_id": "sha256:" + hashlib.sha256(src_data).hexdigest()})
        else:
            parent_id = _eml_external_id(eml_raw)
            sources.append({
                "data": eml_raw, "filename": Path(eml_path).name,
                "mime_type": "message/rfc822", "source_kind": "email",
                "system": "pec-organizer", "external_id": parent_id})
            for idx, (fn0, blob0, ctype0) in enumerate(eml_attachments, 1):
                sources.append({
                    "data": blob0, "filename": fn0, "mime_type": ctype0,
                    "source_kind": _source_kind_for(classify_document(fn0)[0]),
                    "system": "pec-organizer",
                    "external_id": f"{parent_id}#att-{idx}"})
        preserve_records = _preserve_sources(store_dir, sources, tenant_class)
    preserve_iter = iter(preserve_records)

    def _skip_upload(prec):
        return bool(prec) and prec["outcome"] in (
            "QUARANTINE", "DUPLICATE_NOOP", "preservation_failed")

    def _upload_item(filename, blob, ctype, prec):
        skip = _skip_upload(prec)
        if (skip and prec["outcome"] == "DUPLICATE_NOOP" and store_dir
                and prec.get("manifest_digest")
                and not _association_path(store_dir,
                                          prec["manifest_digest"]).exists()):
            # QA-01: manifest committed but a crash before any upload
            # attempt (e.g. derivative generation) left no association
            # file at all: nothing reached Paperless, upload for real.
            # A present-but-unreadable file fails closed (skip stays).
            skip = False
        intent_ok = True
        if not skip and store_dir and prec and prec.get("manifest_digest"):
            try:
                # Pre-POST intent: distinguishes "never attempted" from
                # "attempted, response lost" (ambiguous, never re-post).
                # Fail-closed: an unpersistable intent blocks the POST.
                _write_association(store_dir, prec, None, None)
            except Exception:
                intent_ok = False
        task = None if (skip or not intent_ok) else _upload(filename, blob, ctype)
        # Checkpoint (Track B): record the task id BEFORE polling or
        # patching, so a crash after upload can resume on rerun
        # instead of losing the task->document link.
        if (store_dir and prec and prec.get("manifest_digest")
                and isinstance(task, str)):
            try:
                _write_association(store_dir, prec, task, None)
            except Exception:
                pass  # best-effort checkpoint; final write reports errors
        return task

    if src_is_file:
        kind, mime = classify_document(src)
        if kind in ("xml", "signed-xml"):
            info = (xml_info if (xml_info is not None and "data" in xml_info)
                    else xml_first_info(data=src_data, name=Path(src).name))
            prec = next(preserve_iter, None)
            item = {"task": _upload_item(
                                info["derivative_filename"],
                                info["derivative_bytes"],
                                info.get("derivative_mime", "application/pdf"), prec),
                    "filename": info["derivative_filename"],
                    "source_filename": Path(src).name,
                    "kind": "xml-derivative", "preserve": prec,
                    "original_sha256": info["sha256"]}
            if info["fields"].get("error"):
                item["extraction_error"] = info["fields"]["error"]
            created.append(item)
        else:
            prec = next(preserve_iter, None)
            created.append({"task": _upload_item(
                                Path(src).name, src_data, mime, prec),
                            "filename": Path(src).name, "kind": kind,
                            "preserve": prec})
    else:
        prec = next(preserve_iter, None)
        created.append({"task": _upload_item(
                            Path(eml_path).name, eml_raw, "message/rfc822", prec),
                        "filename": Path(eml_path).name, "kind": "email-raw",
                        "preserve": prec})
        for filename, blob, ctype in eml_attachments:
            prec = next(preserve_iter, None)
            if classify_document(filename)[0] in ("xml", "signed-xml"):
                # XML-first also inside PEC: Paperless cannot consume
                # raw XML/P7M, so upload the deterministic derivative.
                info = xml_first_info(data=blob, name=filename)
                item = {"task": _upload_item(
                                    info["derivative_filename"],
                                    info["derivative_bytes"],
                                    info.get("derivative_mime", "application/pdf"), prec),
                        "filename": info["derivative_filename"],
                        "source_filename": filename,
                        "kind": "xml-derivative", "preserve": prec,
                        "attachment": True,
                        "original_sha256": info["sha256"]}
                if info["fields"].get("error"):
                    item["extraction_error"] = info["fields"]["error"]
                created.append(item)
            else:
                created.append({"task": _upload_item(filename, blob, ctype, prec),
                                "filename": filename, "kind": "attachment",
                                "preserve": prec})
    patched = []
    timeout_s = _wait_timeout_s()
    seen_ids = set()
    for item in created:
        record = {"filename": item.get("filename")}
        if item.get("extraction_error"):
            record["extraction_error"] = item["extraction_error"]
        prec = item.get("preserve")
        if prec and prec.get("store_ref"):
            record["store_ref"] = prec["store_ref"]
        if prec and prec.get("natural_key"):
            record["natural_key"] = prec["natural_key"]
        if prec and prec["outcome"] == "QUARANTINE":
            patched.append({**record, "state": "quarantined",
                            "reason_codes": prec.get("reason_codes", [])})
            continue
        if prec and prec["outcome"] == "preservation_failed":
            patched.append({**record, "state": "preservation_failed",
                            "error": prec.get("error", "")})
            continue
        if prec and prec["outcome"] == "DUPLICATE_NOOP":
            raw_assoc = (_read_association(store_dir, prec.get("manifest_digest"))
                         if store_dir else None)
            assoc = raw_assoc or {}
            rdoc_existing = assoc.get("document_id")
            atask = assoc.get("task_id")
            if not rdoc_existing and atask and not isinstance(item.get("task"), str):
                # Resume: a previous run uploaded (checkpointed task
                # id) but crashed before linking the document.
                tstate, rdoc, detail = _task_outcome(
                    base, token, atask, timeout_s=timeout_s)
                if tstate == "success" and rdoc and rdoc not in seen_ids:
                    try:
                        apply_metadata(base, token, rdoc, payload,
                                       tag_ids=tag_ids, corr_id=corr_id,
                                       dt_id=dt_id)
                        seen_ids.add(rdoc)
                        _write_association(store_dir, prec, atask, rdoc)
                        patched.append({**record, "state": "patched",
                                        "resumed": True,
                                        "document_id": rdoc})
                    except Exception as exc:
                        patched.append({**record,
                                        "state": "duplicate_preserved",
                                        "document_id": rdoc_existing,
                                        "error": _clean(f"{type(exc).__name__}: {exc}", 200)})
                    continue
                if tstate != "success":
                    record["resume_error"] = detail
            if isinstance(item.get("task"), str):
                # Uploaded this run (QA-01 crash-before-upload recovery):
                # fall through to the normal authoritative task handling.
                pass
            elif raw_assoc is None and not rdoc_existing:
                # Intent could not be persisted this run: no POST was
                # attempted (fail-closed in _upload_item).
                patched.append({**record, "state": "pending_reconciliation",
                                "error": "association unreadable or upload "
                                         "intent could not be persisted; "
                                         "no POST attempted"})
                continue
            elif raw_assoc and not rdoc_existing and not atask:
                # Intent recorded but no task id: remote outcome unknown
                # (crash after intent or lost response). Explicit state,
                # never re-post, never filename-match.
                patched.append({**record, "state": "pending_reconciliation",
                                "error": "upload intent recorded without "
                                         "task id; remote outcome unknown"})
                continue
            else:
                patched.append({**record, "state": "duplicate_preserved",
                                "document_id": rdoc_existing})
                continue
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
            assoc_error = ""
            if store_dir and prec and prec.get("manifest_digest"):
                try:
                    _write_association(store_dir, prec, task_id, doc_id)
                except Exception as exc:
                    assoc_error = _clean(f"{type(exc).__name__}: {exc}", 200)
            rec = {**record, "state": "patched", "document_id": doc_id}
            if assoc_error:
                rec["association_error"] = assoc_error
            patched.append(rec)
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
        print(json.dumps({"uploaded": post_attachments(base, token, args.file, payload, xml_info=xml_info, store_dir=(os.environ.get("PAPERLESS_ORGANIZER_STORE_DIR") or None), tenant_class=os.environ.get("DI_TENANT_BOUNDARY_CLASS", "personal"))}))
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
        uploaded = post_attachments(base, token, args.original, payload, store_dir=(os.environ.get("PAPERLESS_ORGANIZER_STORE_DIR") or None), tenant_class=os.environ.get("DI_TENANT_BOUNDARY_CLASS", "personal"))
        print(json.dumps({"uploaded": uploaded}))
    if payload["receipts"] and not payload["all_matched"]:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
