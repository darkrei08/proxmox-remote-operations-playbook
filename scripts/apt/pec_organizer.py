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
_PAYLOAD_SPEC = importlib.util.spec_from_file_location(
    "pec_payload", HERE / "pec_payload.py")
pec_payload = importlib.util.module_from_spec(_PAYLOAD_SPEC)
_PAYLOAD_SPEC.loader.exec_module(pec_payload)
_XMLINGEST_SPEC = importlib.util.spec_from_file_location(
    "xml_ingest", HERE / "xml_ingest.py")
xml_ingest = importlib.util.module_from_spec(_XMLINGEST_SPEC)
_XMLINGEST_SPEC.loader.exec_module(xml_ingest)
_POST_SPEC = importlib.util.spec_from_file_location(
    "organizer_post", HERE / "organizer_post.py")
organizer_post = importlib.util.module_from_spec(_POST_SPEC)
_POST_SPEC.loader.exec_module(organizer_post)


# --- generic document classification (operator direction 2026-12-12):
# the organizer must accept EML (raw), XML, PDF, TXT/Markdown/README,
# DOCX, XLSX/CSV and images, categorizing each -- not only PEC receipts.
# Stage 4 slice 5: PEC/payload construction in pec_payload.py
KIND_BY_EXT = pec_payload.KIND_BY_EXT
classify_document = pec_payload.classify_document
build_generic_payload = pec_payload.build_generic_payload
_original_headers = pec_payload._original_headers
_llm_summary = pec_payload._llm_summary
build_payload = pec_payload.build_payload
_attachments = pec_payload._attachments
# Stage 4: API transport in paperless_api.py (loaded above with
# the other sibling modules); names re-exported here.
_api = paperless_api._api
_get_or_create = paperless_api._get_or_create


# Stage 4 slice 6b: upload orchestration in organizer_post.py
_wait_timeout_s = organizer_post._wait_timeout_s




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


# Stage 4 slice 6a: XML-first orchestration in xml_ingest.py
xml_first_info = xml_ingest.xml_first_info
build_xml_payload = xml_ingest.build_xml_payload
# Stage 4: preservation/store cluster lives in organizer_store.py;
# re-exported here so existing call sites are unchanged;
# post_attachments internals now patch via org.organizer_post.*.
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


_source_kind_for = organizer_post._source_kind_for
_eml_external_id = organizer_post._eml_external_id
post_attachments = organizer_post.post_attachments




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
