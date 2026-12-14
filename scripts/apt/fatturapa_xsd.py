"""Offline XSD validation for FatturaPA XML (FIN-03, #274).

Advisory only: the caller (pec_organizer, FIN-02 hardened stdlib
parse) already parsed the bytes; this records an XSD verdict next
to the extracted fields. XSD-invalid well-formed XML still yields
fields and preservation. Statuses stay distinct:

- xsd_status: "valid" | "invalid" | "not_checked" | "unsupported_root"
- reason (only when not_checked): "lxml_unavailable" |
  "schema_unavailable" | "schema_hash_mismatch" | "malformed_xml" |
  "xml_too_large" | "schema_compile_error"
- wellformed: False only for malformed/oversize input, never for
  XSD-invalid documents.

Schemas are fetched, never vendored (licence UNCLEAR; see
fatturapa_schemas.json + docs/document-intelligence/
fatturapa-xsd-validation.md). Dispatch by (root localname,
namespace); pins sharing a namespace try the in-force pin first,
then the next pin when its file is present locally.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
# NOTE: mirrors daticert.DEFAULT_MAX_BYTES / pec_organizer.XML_MAX_BYTES.
MAX_BYTES = 1024 * 1024
MAX_ERRORS = 10
ENV_DIR = "FATTURAPA_SCHEMAS_DIR"
DEFAULT_DIR_NAME = ".fatturapa-schemas"
_SCHEMA_CACHE = {}


def schemas_dir_default():
    return Path(os.environ.get(ENV_DIR) or (HERE / DEFAULT_DIR_NAME))


def load_manifest():
    return json.loads((HERE / "fatturapa_schemas.json").read_text(encoding="utf-8"))["schemas"]


def _result(status, *, reason=None, wellformed=True, schema_file=None,
            schema_sha256=None, errors=()):
    return {"xsd_status": status, "reason": reason, "wellformed": wellformed,
            "schema_file": schema_file, "schema_sha256": schema_sha256,
            "errors": list(errors)[:MAX_ERRORS]}


def _dedup_errors(error_log):
    seen, out = set(), []
    for err in error_log:
        item = {"line": int(getattr(err, "line", 0) or 0),
                "message": " ".join(str(getattr(err, "message", err)).split())}
        key = (item["line"], item["message"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return sorted(out, key=lambda e: (e["line"], e["message"]))[:MAX_ERRORS]


def _compile(etree, path, xmldsig_path, xmldsig_sha256):
    """Compile one pinned schema offline; W3C import resolved locally.

    The xmldsig bytes are hash-verified against the manifest pin before
    use and included in the cache key: an unverified schema file must
    never produce a verdict (caller maps failures to not_checked).
    """
    key = (str(path), hashlib.sha256(path.read_bytes()).hexdigest(),
           xmldsig_sha256)
    if key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[key]
    xmldsig_bytes = xmldsig_path.read_bytes()
    if hashlib.sha256(xmldsig_bytes).hexdigest() != xmldsig_sha256:
        raise ValueError("xmldsig_hash_mismatch")

    class _Resolver(etree.Resolver):
        def resolve(self, url, pubid, context):
            if "xmldsig" in url and xmldsig_path is not None and xmldsig_path.exists():
                return self.resolve_filename(str(xmldsig_path), context)
            return None

    parser = etree.XMLParser(no_network=True, resolve_entities=False,
                             load_dtd=False, dtd_validation=False, huge_tree=False)
    parser.resolvers.add(_Resolver())
    compiled = etree.XMLSchema(etree.parse(str(path), parser))
    _SCHEMA_CACHE[key] = compiled
    return compiled


def validate_fatturapa_xsd(data, root_localname, root_namespace, *, schemas_dir=None):
    """Validate bytes against the pin for (root_localname, root_namespace)."""
    base = Path(schemas_dir) if schemas_dir is not None else schemas_dir_default()
    pins = [s for s in load_manifest()
            if s.get("root") == root_localname and s.get("namespace") == root_namespace]
    if not pins:
        return _result("unsupported_root")
    if len(data) > MAX_BYTES:
        return _result("not_checked", reason="xml_too_large", wellformed=False)
    try:
        from lxml import etree
    except Exception:
        return _result("not_checked", reason="lxml_unavailable")

    xmldsig_pin = next((s for s in load_manifest()
                        if s.get("kind") == "xmldsig"), None)
    xmldsig = base / xmldsig_pin["file"] if xmldsig_pin else None
    parser = etree.XMLParser(no_network=True, resolve_entities=False,
                             load_dtd=False, dtd_validation=False, huge_tree=False)
    try:
        doc = etree.fromstring(data, parser)
        if isinstance(doc, etree._ElementTree):
            doc = doc.getroot()
        tree = etree.ElementTree(doc)
    except Exception as exc:  # malformed XML: caller error path, not XSD-invalid
        line = int(getattr(exc, "position", (0,))[0] or 0) if hasattr(exc, "position") else 0
        return _result("not_checked", reason="malformed_xml", wellformed=False,
                       errors=[{"line": line,
                                "message": " ".join(str(exc).split())[:300]}])
    first_invalid = None
    first_reason = None
    for pin in pins:
        path = base / pin["file"]
        if not path.exists():
            first_reason = first_reason or "schema_unavailable"
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
            first_reason = first_reason or "schema_hash_mismatch"
            continue
        # xmldsig pin verified before any compile uses it (review PR #275):
        # unverified schema bytes must never produce a verdict.
        if xmldsig_pin is None or not xmldsig.exists():
            first_reason = first_reason or "schema_unavailable"
            continue
        if hashlib.sha256(xmldsig.read_bytes()).hexdigest() != xmldsig_pin["sha256"]:
            first_reason = first_reason or "schema_hash_mismatch"
            continue
        try:
            schema = _compile(etree, path, xmldsig, xmldsig_pin["sha256"])
        except Exception:
            first_reason = first_reason or "schema_compile_error"
            continue
        if schema.validate(tree):
            return _result("valid", schema_file=pin["file"],
                           schema_sha256=pin["sha256"])
        if first_invalid is None:
            first_invalid = _result("invalid", schema_file=pin["file"],
                                    schema_sha256=pin["sha256"],
                                    errors=_dedup_errors(schema.error_log))
    if first_invalid is not None:
        return first_invalid
    return _result("not_checked", reason=first_reason or "schema_unavailable")
