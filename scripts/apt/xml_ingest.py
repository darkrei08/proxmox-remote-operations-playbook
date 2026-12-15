"""XML-first ingestion orchestration (Stage 4 slice 6a).

Extracted verbatim from pec_organizer.py: xml_first_info
(single-read snapshot -> hardened extraction -> deterministic
derivative) and build_xml_payload. Sibling concerns stay in
their modules: extraction in fatturapa_extract, rendering in
invoice_derivative, XSD validation in fatturapa_xsd, generic
payloads in pec_payload. Patch seams: patch
xml_ingest.render_pdf_derivative to fault
the derivative step; patch org.xml_first_info for callers in
pec_organizer (post_attachments resolves the pec global).
Patch org.xml_ingest.extract_fatturapa_invoice (not org.*) to fault
structured extraction. Instance note: this module loads its OWN
fatturapa_extract/invoice_derivative/fatturapa_xsd/pec_payload
instances (not pec_organizer's); patching org.<sibling> does not
intercept xml_ingest internals, and vice versa. build_xml_payload's
info=None fallback resolves xml_ingest.xml_first_info.
"""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parent / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fatturapa_extract = _load("fatturapa_extract", "fatturapa_extract.py")
invoice_derivative = _load("invoice_derivative", "invoice_derivative.py")
fatturapa_xsd = _load("fatturapa_xsd", "fatturapa_xsd.py")
pec_payload = _load("pec_payload", "pec_payload.py")

extract_p7m_payload = fatturapa_extract.extract_p7m_payload
extract_xml_fields = fatturapa_extract.extract_xml_fields
extract_fatturapa_invoice = fatturapa_extract.extract_fatturapa_invoice
_parse_xml = fatturapa_extract._parse_xml
_local = fatturapa_extract._local
_clean = fatturapa_extract._clean
SIGNATURE_UNVERIFIED = fatturapa_extract.SIGNATURE_UNVERIFIED
XML_MAX_BYTES = fatturapa_extract.XML_MAX_BYTES
_invoice_derivative_lines = invoice_derivative._invoice_derivative_lines
render_pdf_derivative = invoice_derivative.render_pdf_derivative
build_generic_payload = pec_payload.build_generic_payload
classify_document = pec_payload.classify_document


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
