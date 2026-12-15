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
from decimal import Decimal, InvalidOperation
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
                     "cedente": 200, "cessionario": 200, "causale": 500,
                     "tipo_documento": 32, "regime_fiscale": 32, "divisa": 16,
                     "cedente_id_paese": 16, "cedente_id_codice": 64,
                     "cedente_codice_fiscale": 64, "cessionario_id_paese": 16,
                     "cessionario_id_codice": 64, "cessionario_codice_fiscale": 64}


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


def _anagrafica_name(root, dati_anagrafici_path):
    """Party name: Anagrafica/Denominazione, else Nome+Cognome (XSD choice)."""
    # Direct DatiAnagrafici/* is a legacy fallback; schema puts these
    # under Anagrafica, which is tried first.
    bases = (dati_anagrafici_path + ("Anagrafica",), dati_anagrafici_path)
    for base in bases:
        value = _path_text(root, *(base + ("Denominazione",)))
        if value:
            return _clean(value, 200)
    for base in bases:
        parts = [part for part in (_path_text(root, *(base + ("Nome",))),
                                   _path_text(root, *(base + ("Cognome",)))) if part]
        if parts:
            return _clean(" ".join(parts), 200)
    return None


def extract_xml_fields(data):
    """Anchored FatturaPA extraction (namespace-agnostic local names).

    Only FatturaElettronica/FatturaElettronicaSemplificata roots yield
    fields; other roots return just the root tag, so generic XML is
    never mistitled. Parties
    and fiscal ids come from FatturaElettronicaHeader (schema
    location), document data from the first FatturaElettronicaBody.
    Multi-body files are never merged silently: Numero/Data/
    TotaleDocumento/Causale keep first-body behaviour for backward
    compat, and `bodies` (int, >1 only) makes the remaining bodies
    visible instead of dropping them without a trace. Per-body
    extraction is FIN-04 scope.
    """
    root = _parse_xml(data)
    fields = {"root": _local(root.tag)}
    if fields["root"] not in ("FatturaElettronica", "FatturaElettronicaSemplificata"):
        return fields
    simplified = fields["root"] == "FatturaElettronicaSemplificata"
    body = ("FatturaElettronicaBody",)
    doc = body + ("DatiGenerali", "DatiGeneraliDocumento")
    header = ("FatturaElettronicaHeader",)
    # VFSM10 (verified vs pinned XSD): CedentePrestatore carries ids/
    # name/RegimeFiscale directly; CessionarioCommittente carries them
    # under IdentificativiFiscali / AltriDatiIdentificativi. Ordinary
    # carries them under DatiAnagrafici/Anagrafica. Absent simplified
    # elements (TotaleDocumento/Causale) simply yield no key.
    if simplified:
        ced = header + ("CedentePrestatore",)
        ces = header + ("CessionarioCommittente", "IdentificativiFiscali")
        ces_name = header + ("CessionarioCommittente", "AltriDatiIdentificativi")
    else:
        ced = header + ("CedentePrestatore", "DatiAnagrafici")
        ces = header + ("CessionarioCommittente", "DatiAnagrafici")
        ces_name = ces
    wanted = {
        "numero": doc + ("Numero",),
        "data": doc + ("Data",),
        "totale_documento": doc + ("TotaleDocumento",),
        "causale": doc + ("Causale",),
        "tipo_documento": doc + ("TipoDocumento",),
        "divisa": doc + ("Divisa",),
        "regime_fiscale": ced + ("RegimeFiscale",),
        "cedente_id_paese": ced + ("IdFiscaleIVA", "IdPaese"),
        "cedente_id_codice": ced + ("IdFiscaleIVA", "IdCodice"),
        "cedente_codice_fiscale": ced + ("CodiceFiscale",),
        "cessionario_id_paese": ces + ("IdFiscaleIVA", "IdPaese"),
        "cessionario_id_codice": ces + ("IdFiscaleIVA", "IdCodice"),
        "cessionario_codice_fiscale": ces + ("CodiceFiscale",),
    }
    for key, path_locals in wanted.items():
        value = _path_text(root, *path_locals)
        if value:
            fields[key] = _clean(value, _XML_FIELD_LIMITS.get(key, 200))
    for key, path_locals in (("cedente", ced), ("cessionario", ces_name)):
        value = _anagrafica_name(root, path_locals)
        if value:
            fields[key] = value
    bodies = sum(1 for child in list(root)
                 if _local(child.tag) == "FatturaElettronicaBody")
    if bodies > 1:
        fields["bodies"] = bodies
    return fields


INVOICE_MAX_PER_BODY = 500  # lines/vat_summary/payments cap per body (FIN-04)


def _decimal_or_none(text):
    """Original (cleaned) text validated as exact Decimal; malformed -> None.

    The literal string is preserved ("001.00" stays "001.00"); Decimal
    is only the validator, never a float or arithmetic path (#276).
    """
    if text is None:
        return None
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    return text if value.is_finite() else None


def _path_elements(root, *path_locals):
    """All elements at an anchored direct-children path (like _path_text)."""
    current = [root]
    for name in path_locals:
        current = [cand for node in current for cand in list(node)
                   if _local(cand.tag) == name]
        if not current:
            return []
    return current


def _first_path_text(node, *paths):
    for path in paths:
        value = _path_text(node, *path)
        if value:
            return value
    return None


def extract_fatturapa_invoice(data):
    """Versioned (schema_version 1) structured FatturaPA model, per body.

    Additive to the FIN-02 flat fields (unchanged, omit-when-empty);
    here missing elements are explicit None inside structured records.
    Missing is not zero: no totals are invented or reconciled, and
    money/quantity/aliquota values are exact Decimal strings (never
    float, no arithmetic beyond parsing; a present-but-malformed
    numeric becomes None -- extraction never raises on field content,
    only _parse_xml raises on malformed XML). Each FatturaElettronicaBody
    is extracted independently with paths anchored at that body: no
    cross-body merge (closes the FIN-02 review note for this path; the
    flat path keeps its first-non-empty legacy semantics).

    Paths follow Schema_VFPR12 (verified against the pinned XSD):
    lines carry AliquotaIVA/Natura directly, the total is
    ImportoTotaleDocumento, payments are DatiPagamento/DettaglioPagamento,
    linked documents are DatiFattureCollegate (IdDocumento/Data), and
    Allegati sits directly under the body (DescrizioneAttachment).
    The prompt-era names (DatiIVA/*, TotaleDocumento, DatiPagamento
    direct, DocumentiCorrelati/Riferimento*, Descrizione) remain only
    as fallbacks. Lines/vat_summary/payments are capped per body at
    INVOICE_MAX_PER_BODY with an explicit body-level "truncated": True.
    Attachment references only; payloads are never decoded.
    Simplified (VFSM10): same Header/Body names; parties and
    DatiBeniServizi use the schema-true paths above, while absent
    elements (Causale/ImportoTotaleDocumento/DatiPagamento/
    DatiRiepilogo/DettaglioLinee) stay None/empty, never invented.
    """
    root = _parse_xml(data)
    root_name = _local(root.tag)
    if root_name not in ("FatturaElettronica", "FatturaElettronicaSemplificata"):
        return {"schema_version": 1, "root": root_name, "bodies": []}
    simplified = root_name == "FatturaElettronicaSemplificata"
    header = ("FatturaElettronicaHeader",)
    # Explicit per-format path tables (VFSM10 verified vs pinned XSD):
    # simplified has no DatiAnagrafici/Anagrafica/DatiPagamento/
    # DatiRiepilogo/DettaglioLinee; parties are direct (supplier) or
    # under IdentificativiFiscali+AltriDatiIdentificativi (customer).
    if simplified:
        ced = header + ("CedentePrestatore",)
        ces = header + ("CessionarioCommittente", "IdentificativiFiscali")
        ces_name = header + ("CessionarioCommittente", "AltriDatiIdentificativi")
    else:
        ced = header + ("CedentePrestatore", "DatiAnagrafici")
        ces = header + ("CessionarioCommittente", "DatiAnagrafici")
        ces_name = ces

    def _party(id_path, name_path, with_regime):
        party = {
            "name": _anagrafica_name(root, name_path),
            "id_paese": _path_text(root, *(id_path + ("IdFiscaleIVA", "IdPaese"))),
            "id_codice": _path_text(root, *(id_path + ("IdFiscaleIVA", "IdCodice"))),
            "codice_fiscale": _path_text(root, *(id_path + ("CodiceFiscale",))),
        }
        if with_regime:
            party["regime_fiscale"] = _path_text(root, *(id_path + ("RegimeFiscale",)))
        return party

    bodies = []
    body_els = [c for c in list(root) if _local(c.tag) == "FatturaElettronicaBody"]
    for index, body in enumerate(body_els):
        doc = ("DatiGenerali", "DatiGeneraliDocumento")
        bollo = _path_text(body, *(doc + ("DatiBollo", "ImportoBollo")))
        bollo_el = _path_elements(body, *(doc + ("DatiBollo",)))
        lines, vat, payments = [], [], []
        for el in _path_elements(body, "DatiBeniServizi", "DettaglioLinee"):
            lines.append({
                "numero_linea": _path_text(el, "NumeroLinea"),
                "descrizione": _path_text(el, "Descrizione"),
                "quantita": _decimal_or_none(_path_text(el, "Quantita")),
                "prezzo_unitario": _decimal_or_none(_path_text(el, "PrezzoUnitario")),
                "prezzo_totale": _decimal_or_none(_path_text(el, "PrezzoTotale")),
                "aliquota_iva": _decimal_or_none(_first_path_text(
                    el, ("AliquotaIVA",), ("DatiIVA", "AliquotaIVA"))),
                "natura": _first_path_text(el, ("Natura",), ("DatiIVA", "Natura")),
            })
        for el in _path_elements(body, "DatiBeniServizi", "DatiRiepilogo"):
            vat.append({
                "aliquota_iva": _decimal_or_none(_path_text(el, "AliquotaIVA")),
                "natura": _path_text(el, "Natura"),
                "imponibile": _decimal_or_none(_path_text(el, "ImponibileImporto")),
                "imposta": _decimal_or_none(_path_text(el, "Imposta")),
            })
        if simplified:
            # VFSM10 DatiBeniServizi is a single Descrizione/Importo/
            # DatiIVA{Imposta,Aliquota}/Natura per occurrence: map it
            # onto the same model (Importo->prezzo_totale,
            # DatiIVA/Aliquota->aliquota_iva, Imposta->imposta;
            # imponibile stays None, never invented from Importo).
            for el in _path_elements(body, "DatiBeniServizi"):
                lines.append({
                    "numero_linea": None,
                    "descrizione": _path_text(el, "Descrizione"),
                    "quantita": None,
                    "prezzo_unitario": None,
                    "prezzo_totale": _decimal_or_none(_path_text(el, "Importo")),
                    "aliquota_iva": _decimal_or_none(_path_text(el, "DatiIVA", "Aliquota")),
                    "natura": _path_text(el, "Natura"),
                })
                vat.append({
                    "aliquota_iva": _decimal_or_none(_path_text(el, "DatiIVA", "Aliquota")),
                    "natura": _path_text(el, "Natura"),
                    "imponibile": None,
                    "imposta": _decimal_or_none(_path_text(el, "DatiIVA", "Imposta")),
                })
        pay_els = (_path_elements(body, "DatiPagamento", "DettaglioPagamento")
                   or _path_elements(body, "DatiPagamento"))
        for el in pay_els:
            payments.append({
                "modalita": _path_text(el, "ModalitaPagamento"),
                "data_scadenza": _path_text(el, "DataScadenzaPagamento"),
                "importo_pagamento": _decimal_or_none(_path_text(el, "ImportoPagamento")),
            })
        linked_els = (_path_elements(body, "DatiGenerali", "DatiFattureCollegate")
                      or _path_elements(body, "DatiGenerali", "DocumentiCorrelati"))
        linked = [{
            "tipo_documento": _path_text(el, "TipoDocumento"),
            "riferimento_numero": _first_path_text(el, ("RiferimentoNumero",), ("IdDocumento",)),
            "riferimento_data": _first_path_text(el, ("RiferimentoData",), ("Data",)),
        } for el in linked_els]
        attachments = [{
            "nome_attachment": _path_text(el, "NomeAttachment"),
            "descrizione": _first_path_text(el, ("DescrizioneAttachment",), ("Descrizione",)),
        } for el in _path_elements(body, "Allegati")]
        record = {
            "index": index,
            "document": {
                "tipo_documento": _path_text(body, *(doc + ("TipoDocumento",))),
                "divisa": _path_text(body, *(doc + ("Divisa",))),
                "numero": _path_text(body, *(doc + ("Numero",))),
                "data": _path_text(body, *(doc + ("Data",))),
                "causale": _path_text(body, *(doc + ("Causale",))),
            },
            "lines": lines,
            "vat_summary": vat,
            "totale_documento": _decimal_or_none(_first_path_text(
                body, doc + ("ImportoTotaleDocumento",), doc + ("TotaleDocumento",))),
            "payments": payments,
            "stamp_duty": ({"importo_bollo": _decimal_or_none(bollo),
                            "bollo_virtuale": _path_text(body, *(doc + ("DatiBollo", "BolloVirtuale")))}
                           if bollo_el else
                           # Simplified: BolloVirtuale is a direct child
                           # of DatiGeneraliDocumento (no DatiBollo).
                           ({"importo_bollo": None,
                             "bollo_virtuale": _path_text(body, *(doc + ("BolloVirtuale",)))}
                            if simplified and _path_text(body, *(doc + ("BolloVirtuale",)))
                            else None)),
            "linked_documents": linked,
            "attachments": attachments,
        }
        truncated = False
        for key in ("lines", "vat_summary", "payments"):
            if len(record[key]) > INVOICE_MAX_PER_BODY:
                record[key] = record[key][:INVOICE_MAX_PER_BODY]
                truncated = True
        if truncated:
            record["truncated"] = True
        bodies.append(record)
    return {
        "schema_version": 1,
        "root": root_name,
        "parties": {
            "supplier": _party(ced, ced, True),
            "customer": _party(ces, ces_name, False),
        },
        "bodies": bodies,
    }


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


def _pdf_escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_pdf_derivative(text):
    """Deterministic minimal text PDF (no timestamps/IDs/metadata).

    Non-WinAnsi (cp1252) characters are replaced in the PDF text
    layer; the structured invoice JSON retains full Unicode.
    """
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


def _invoice_derivative_lines(invoice, xsd_record=None):
    """Structured invoice sections as plain deterministic lines (FIN-06).

    Pure, index-order, bodies never merged; None values omit their
    segment (never printed). xsd_record, when given, emits its lines
    first; xml_first_info emits xsd in place (after the flat block)
    and calls this without it to avoid duplicates. Long lines are
    left for render_pdf_derivative to wrap.
    """
    lines = []
    if xsd_record is not None:
        if xsd_record.get("xsd_status"):
            lines.append(f"xsd_status: {xsd_record['xsd_status']}")
        if xsd_record.get("schema_file"):
            lines.append(f"xsd_schema: {xsd_record['schema_file']}")
    parties = invoice.get("parties") or {}
    for role in ("supplier", "customer"):
        party = parties.get(role) or {}
        if party.get("name"):
            lines.append(f"{role}: {party['name']}")
        id_val = "".join(str(party[k]) for k in ("id_paese", "id_codice")
                         if party.get(k) is not None)
        if id_val:
            lines.append(f"{role}_id: {id_val}")
    for body in invoice.get("bodies") or []:
        doc = body.get("document") or {}
        parts = []
        if doc.get("tipo_documento"):
            parts.append(str(doc["tipo_documento"]))
        if doc.get("numero"):
            parts.append(str(doc["numero"]))
        if doc.get("data"):
            parts.append(f"del {doc['data']}")
        lines.append(f"body {body.get('index', 0)}:" + (" " + " ".join(parts) if parts else ""))
        if doc.get("divisa"):
            lines.append(f"divisa: {doc['divisa']}")
        if doc.get("causale"):
            lines.append(f"causale: {doc['causale']}")
        for ln in body.get("lines") or []:
            head = f"line {ln['numero_linea']}: " if ln.get("numero_linea") else "line: "
            segs = []
            for seg_key, field in (("qty", "quantita"), ("unit", "prezzo_unitario"),
                                   ("total", "prezzo_totale"), ("vat", "aliquota_iva")):
                if ln.get(field) is not None:
                    segs.append(f"{seg_key}={ln[field]}")
            if ln.get("natura"):
                segs.append(f"natura={ln['natura']}")
            lines.append(head + (ln.get("descrizione") or "")
                         + (" | " + " ".join(segs) if segs else ""))
        for row in body.get("vat_summary") or []:
            segs = []
            if row.get("imponibile") is not None:
                segs.append(f"taxable={row['imponibile']}")
            if row.get("imposta") is not None:
                segs.append(f"tax={row['imposta']}")
            head = f"vat {row['aliquota_iva'] if row.get('aliquota_iva') is not None else '-'}"
            if row.get("natura"):
                head += f" natura={row['natura']}"
            lines.append(head + ":" + (" " + " ".join(segs) if segs else ""))
        if body.get("totale_documento") is not None:
            lines.append(f"totale_documento: {body['totale_documento']}")
        for pay in body.get("payments") or []:
            segs = []
            if pay.get("modalita"):
                segs.append(str(pay["modalita"]))
            if pay.get("data_scadenza"):
                segs.append(f"due={pay['data_scadenza']}")
            if pay.get("importo_pagamento") is not None:
                segs.append(f"amount={pay['importo_pagamento']}")
            lines.append("payment" + (" " + " ".join(segs) if segs else ""))
        stamp = body.get("stamp_duty")
        if stamp is not None:
            segs = []
            if stamp.get("importo_bollo") is not None:
                segs.append(str(stamp["importo_bollo"]))
            if stamp.get("bollo_virtuale"):
                segs.append(f"bollo_virtuale={stamp['bollo_virtuale']}")
            lines.append("stamp_duty:" + (" " + " ".join(segs) if segs else ""))
        for link in body.get("linked_documents") or []:
            line = (f"linked {link.get('riferimento_numero') or '-'} "
                    f"{link.get('riferimento_data') or '-'}")
            if link.get("tipo_documento"):
                line += f" tipo={link['tipo_documento']}"
            lines.append(line)
        for att in body.get("attachments") or []:
            line = f"attachment: {att.get('nome_attachment') or ''}".rstrip()
            if att.get("descrizione"):
                line += f" ({att['descrizione']})"
            lines.append(line)
    return lines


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
    if size > XML_MAX_BYTES:
        info["sha256"] = hashlib.sha256(data).hexdigest()
        fields = {"error": f"xml_too_large: {size} > {XML_MAX_BYTES} bytes"}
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


_MANIFEST_LIB = None


def _manifest_lib():
    """Load the WF-04/WF-07 library (scripts/paperless/manifest.py)."""
    global _MANIFEST_LIB
    if _MANIFEST_LIB is None:
        path = Path(__file__).resolve().parent.parent / "paperless" / "manifest.py"
        spec = importlib.util.spec_from_file_location("wf04_manifest", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod  # dataclasses resolve via sys.modules
        spec.loader.exec_module(mod)
        _MANIFEST_LIB = mod
    return _MANIFEST_LIB


def _refuse_symlink_chain(store_dir, dest):
    """Refuse symlinked components below the store root.

    The store is one deployment's physical boundary: a symlink at
    originals/, originals/<ab>/, associations/ or the destination
    itself must never redirect reads/writes outside it.
    """
    store = Path(store_dir)
    rel = Path(dest).relative_to(store)
    cur = store
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError("store_path_symlink_refused")


def _store_original(store_dir, data):
    """Atomically persist exact bytes at originals/<sha[:2]>/<sha256>.

    The path derives from content only, never from an untrusted
    filename. Existing correct bytes are a no-op; existing corrupt
    bytes raise ValueError and are never overwritten.
    """
    sha = hashlib.sha256(data).hexdigest()
    rel = Path("originals") / sha[:2] / sha
    dest = Path(store_dir) / rel
    _refuse_symlink_chain(store_dir, dest)
    if dest.exists():
        existing = dest.read_bytes()
        if len(existing) != len(data) or hashlib.sha256(existing).hexdigest() != sha:
            raise ValueError("preserved_original_hash_mismatch")
        return rel.as_posix(), sha
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
        dfd = os.open(dest.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    check = dest.read_bytes()
    if len(check) != len(data) or hashlib.sha256(check).hexdigest() != sha:
        raise ValueError("preserved_original_hash_mismatch")
    return rel.as_posix(), sha


def _load_preserved(store_dir, sha256):
    """Load preserved bytes by content hash from ONE deployment store.

    Raises LookupError when absent and ValueError on digest
    mismatch. Cross-deployment reads fail by construction: the
    caller must point at the owning deployment's physical store.
    """
    if (not isinstance(sha256, str) or len(sha256) != 64
            or any(c not in "0123456789abcdef" for c in sha256)):
        raise ValueError("sha256 must be 64 lowercase hex characters")
    dest = Path(store_dir) / "originals" / sha256[:2] / sha256
    _refuse_symlink_chain(store_dir, dest)
    if not dest.is_file():
        raise LookupError("preserved original not found in this store")
    data = dest.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("preserved_original_hash_mismatch")
    return data


def _build_manifest(tenant_class, source):
    lib = _manifest_lib()
    data = source["data"]
    sha = hashlib.sha256(data).hexdigest()
    return {
        "contract_version": "1.0.0",
        "tenant_boundary_class": tenant_class,
        "source_kind": source["source_kind"],
        "source": {
            "system": source["system"],
            "external_id": source["external_id"],
            "original_filename": source["filename"],
            "mime_type": source["mime_type"],
            "size_bytes": len(data),
        },
        "content_hash": {"algorithm": "sha256", "value": sha,
                         "basis": "original_file"},
        "storage_roles": {"source_drop": "source-drop",
                          "archive_destination": "archive",
                          "export_destination": "export"},
        "idempotency": {
            "natural_key": lib.derive_natural_key(
                tenant_class, source["system"], source["external_id"]),
            "duplicate_policy": "no_op",
            "version_kind": "initial",
        },
        "provenance_ref": f"urn:di:sha256:{sha}",
        "failure_state": {"state": "accepted"},
    }


def _preserve_sources(store_dir, sources, tenant_class):
    """Persist originals + commit WF-04 manifests BEFORE upload (DI-02).

    Per source, in order: atomic byte persistence, digest verify,
    IngestLedger register. Returns one record per source; per-source
    failures are explicit records, never exceptions, so later sources
    still process. Configuration guards fail closed by raising before
    any preservation/upload: empty tenant identity (QA-04) and a
    symlinked ledger file. A malformed source (e.g. invalid XML) is preserved
    byte-identically; its processing verdict stays in the upload
    record's extraction_error, never a silent success.
    """
    if not str(tenant_class).strip():
        # Explicit deployment identity is mandatory (QA-04): an empty
        # tenant would silently merge deployments into one keyspace.
        raise ValueError("tenant_boundary_class_required")
    lib = _manifest_lib()
    store = Path(store_dir)
    ledger_path = store / "ingest-ledger.sqlite3"
    if ledger_path.is_symlink():
        raise ValueError("store_path_symlink_refused")
    try:
        store.mkdir(parents=True, exist_ok=True)
        ledger_ctx = lib.IngestLedger(ledger_path)
    except Exception as exc:
        return [{"external_id": s["external_id"],
                 "source_kind": s["source_kind"],
                 "sha256": hashlib.sha256(s["data"]).hexdigest(),
                 "outcome": "preservation_failed", "reason_codes": [],
                 "error": _clean(f"{type(exc).__name__}: {exc}", 200)}
                for s in sources]
    records = []
    with ledger_ctx as ledger:
        for source in sources:
            data = source["data"]
            sha = hashlib.sha256(data).hexdigest()
            base = {"external_id": source["external_id"],
                    "source_kind": source["source_kind"], "sha256": sha}
            try:
                ref, _ = _store_original(store, data)
            except Exception as exc:
                records.append({**base, "outcome": "preservation_failed",
                                "reason_codes": [],
                                "error": _clean(f"{type(exc).__name__}: {exc}", 200)})
                continue
            decision = ledger.register(_build_manifest(tenant_class, source))
            records.append({**base, "store_ref": ref,
                            "natural_key": decision.natural_key,
                            "outcome": decision.outcome.value,
                            "reason_codes": list(decision.reason_codes),
                            "manifest_digest": decision.manifest_digest})
    return records


def _association_path(store_dir, manifest_digest):
    return Path(store_dir) / "associations" / f"{manifest_digest}.json"


def _read_association(store_dir, manifest_digest):
    if not manifest_digest:
        return None
    try:
        dest = _association_path(store_dir, manifest_digest)
        _refuse_symlink_chain(store_dir, dest)
        payload = json.loads(dest.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else None
    except Exception:
        return None


def _write_association(store_dir, prec, task_id, document_id):
    """Atomically record the task->document association for a manifest."""
    dest = _association_path(store_dir, prec["manifest_digest"])
    _refuse_symlink_chain(store_dir, dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = {"natural_key": prec["natural_key"],
               "manifest_digest": prec["manifest_digest"],
               "sha256": prec["sha256"], "task_id": task_id,
               "document_id": document_id}
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, sort_keys=True))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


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
