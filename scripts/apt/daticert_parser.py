#!/usr/bin/env python3
"""DOWNSTREAM prototype: daticert.xml extraction + PEC receipt correlation.

Issue #100 (P1-PEC-02). This is a DOWNSTREAM prototype for the APT/paperless
second-brain media work, NOT part of the generic stack: it lives under
scripts/apt/ and is the only place that interprets daticert.xml semantics
(receipt kind, correlation target, envelope correspondence). The generic
layer (scripts/email/recursive_mime.py, #99) is imported read-only to locate
the daticert.xml part as an opaque application/xml leaf; it records no
daticert fields and is not modified here.

Field vocabulary, correlation model, natural-key derivation and the
duplicate-conflict rule follow docs/document-intelligence/
apt-downstream-specification.md section 3 exactly. The element/attribute
names are the synthetic-v1 fixture vocabulary (benchmarks/apt-fixtures/pec/);
they are NOT VERIFIED against real gestore specifications. Matching is
namespace-agnostic by local name (the part of the tag after any ``{ns}``
prefix), so a namespaced or unnamespaced variant of the same shape parses
identically; that is a deliberate prototype simplification, not a claim that
real variants share this shape.

Security limits (all fail into the record, never exceptions, never leaked
values): an encoding-aware raw byte scan rejects DOCTYPE/ENTITY before
parsing, searching the patterns in ASCII/UTF-8, UTF-16LE/BE and
UTF-32LE/BE byte encodings (XXE); ElementTree is constructed with
resolve_entities=False when the stdlib parser accepts it, and
ElementTree/expat does not resolve external entities. Internal entities
cannot be expanded once DOCTYPE-bearing input is refused in all of
those encodings first. len(xml) > max_bytes (default 1 MiB) is refused
before parsing, and more than max_elements (default 500) elements is
refused as daticert_too_large.
Quarantined records carry only reason codes, the daticert SHA-256 and the
missing-field list - never raw XML text or expanded entities.

CLI: daticert_parser.py RECEIPTS... --original ORIG.eml
prints the correlation JSON; exit 0 all matched, 3 any quarantined /
unmatched / duplicate_conflict, 2 usage/IO.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from email import policy
from email.parser import BytesParser
from pathlib import Path

__all__ = [
    "DaticertRecord",
    "extract_daticert",
    "parse_daticert",
    "correlate",
    "build_correlation",
    "natural_key_for",
    "main",
    "DEFAULT_MAX_BYTES",
    "DEFAULT_MAX_ELEMENTS",
]

DEFAULT_MAX_BYTES = 1024 * 1024
DEFAULT_MAX_ELEMENTS = 500

REASON_XXE = "daticert_xxe"
REASON_MALFORMED = "daticert_malformed"
REASON_TOO_LARGE = "daticert_too_large"
REASON_UNEXPECTED_ROOT = "daticert_unexpected_root"
REASON_MISSING_FIELD = "daticert_missing_field"
REASON_UNKNOWN_TIPO = "daticert_unknown_tipo"
REASON_NOT_FOUND = "daticert_not_found"
REASON_UNMATCHED = "daticert_unmatched_reference"
REASON_DUPLICATE_CONFLICT = "duplicate_conflict"

# A DaticertRecord is a plain JSON-ready dict (see parse_daticert).
DaticertRecord = dict

_KIND_BY_TIPO = {
    "accettazione": "acceptance",
    "consegna": "delivery",
}
_ERROR_TIPO_PREFIX = "errore"

# DOCTYPE/ENTITY patterns in every byte encoding the parser may be fed:
# ASCII/UTF-8, UTF-16LE/BE and UTF-32LE/BE (searched as raw bytes).
_DOCTYPE_ENTITY_PATTERNS = tuple(
    pattern.encode(encoding)
    for pattern in ("<!DOCTYPE", "<!ENTITY")
    for encoding in ("utf-8", "utf-16-le", "utf-16-be",
                     "utf-32-le", "utf-32-be")
)

def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _local_name(tag) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _normalized_message_id(value):
    """Strip whitespace and one pair of surrounding <>; '|' removed downstream."""
    if value is None:
        return None
    text = str(value).strip()
    if text.startswith("<") and text.endswith(">"):
        text = text[1:-1].strip()
    return text or None


def _quarantined(reason, *, daticert_sha256=None, extra=None):
    record = {
        "state": "quarantined",
        "reason_codes": [reason],
        "kind": None,
        "tipo": None,
        "tipoRicevuta": None,
        "riferimentoMessageId": None,
        "identificativoRicevuta": None,
        "errore": None,
        "mittente": None,
        "destinatario": None,
        "gestore": None,
        "dataOra": None,
        "daticert_sha256": daticert_sha256,
    }
    if extra:
        record.update(extra)
    return record


def _parse_with_stdlib(xml_bytes: bytes):
    try:
        parser = ET.XMLParser(resolve_entities=False)  # type: ignore[call-arg]
    except TypeError:
        parser = ET.XMLParser()
    return ET.fromstring(xml_bytes, parser=parser)


def _element_text(root, local_name):
    for elem in root.iter():
        if _local_name(elem.tag) == local_name:
            text = (elem.text or "").strip()
            return text or None, elem
    return None, None


def parse_daticert(xml_bytes, *, max_bytes=DEFAULT_MAX_BYTES,
                   max_elements=DEFAULT_MAX_ELEMENTS) -> DaticertRecord:
    """Parse one daticert.xml payload into a DaticertRecord (dict).

    Success: state 'parsed', reason_codes [], plus extracted fields.
    Security/well-formedness/field failures: state 'quarantined' with one
    of daticert_xxe, daticert_malformed, daticert_too_large,
    daticert_unexpected_root, daticert_missing_field (+ missing_fields),
    daticert_unknown_tipo. Never raises on bad XML content.
    """
    data = bytes(xml_bytes)
    digest = _sha256(data)

    if len(data) > max_bytes:
        return _quarantined(REASON_TOO_LARGE, daticert_sha256=digest)

    upper = data.upper()
    if any(pattern in upper for pattern in _DOCTYPE_ENTITY_PATTERNS):
        return _quarantined(REASON_XXE, daticert_sha256=digest)

    try:
        root = _parse_with_stdlib(data)
    except (ET.ParseError, ValueError):
        return _quarantined(REASON_MALFORMED, daticert_sha256=digest)

    if sum(1 for _ in root.iter()) > max_elements:
        return _quarantined(REASON_TOO_LARGE, daticert_sha256=digest)

    if _local_name(root.tag) != "postacert":
        return _quarantined(REASON_UNEXPECTED_ROOT, daticert_sha256=digest)

    tipo = None
    for key, value in root.attrib.items():
        if _local_name(key) == "tipo":
            tipo = (value or "").strip() or None
            break
    tipo_ricevuta, _ = _element_text(root, "tipoRicevuta")
    riferimento, _ = _element_text(root, "riferimentoMessageId")
    identificativo, _ = _element_text(root, "identificativoRicevuta")
    mittente, _ = _element_text(root, "mittente")
    destinatario, _ = _element_text(root, "destinatario")
    gestore, _ = _element_text(root, "gestore")
    data_ora, _ = _element_text(root, "dataOra")

    errore = None
    _, errore_elem = _element_text(root, "erroreSintetico")
    if errore_elem is not None:
        codice = None
        for key, value in errore_elem.attrib.items():
            if _local_name(key) == "codice":
                codice = (value or "").strip() or None
                break
        errore = {"codice": codice,
                  "text": (errore_elem.text or "").strip() or None}

    effective_tipo = tipo or tipo_ricevuta
    missing = []
    if effective_tipo is None:
        missing.append("tipo")
    if riferimento is None:
        missing.append("riferimentoMessageId")
    if missing:
        return _quarantined(
            REASON_MISSING_FIELD, daticert_sha256=digest,
            extra={"missing_fields": missing})

    lowered = effective_tipo.lower()
    if lowered in _KIND_BY_TIPO:
        kind = _KIND_BY_TIPO[lowered]
    elif lowered.startswith(_ERROR_TIPO_PREFIX):
        kind = "error"
    else:
        return _quarantined(REASON_UNKNOWN_TIPO, daticert_sha256=digest)

    return {
        "state": "parsed",
        "reason_codes": [],
        "kind": kind,
        "tipo": tipo,
        "tipoRicevuta": tipo_ricevuta,
        "riferimentoMessageId": riferimento,
        "identificativoRicevuta": identificativo,
        "errore": errore,
        "mittente": mittente,
        "destinatario": destinatario,
        "gestore": gestore,
        "dataOra": data_ora,
        "daticert_sha256": digest,
    }


def _load_recursive_mime():
    path = Path(__file__).resolve().parent.parent / "email" / "recursive_mime.py"
    spec = importlib.util.spec_from_file_location("recursive_mime", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stdlib_message_id(data: bytes):
    try:
        message = BytesParser(policy=policy.default).parsebytes(data)
    except Exception:
        return None
    return _normalized_message_id(message.get("Message-ID"))


def _stdlib_daticert_bytes(data: bytes):
    """Fallback walk: bytes of the application/xml part named daticert.xml."""
    try:
        message = BytesParser(policy=policy.default).parsebytes(data)
    except Exception:
        return None
    for part in message.walk():
        if part.get_content_type() != "application/xml":
            continue
        filename = part.get_filename()
        if filename and filename.lower() == "daticert.xml":
            payload = part.get_payload(decode=True)
            if isinstance(payload, bytes):
                return payload
    return None


def extract_daticert(eml_path, *, max_bytes=DEFAULT_MAX_BYTES,
                     max_elements=DEFAULT_MAX_ELEMENTS) -> DaticertRecord:
    """Locate daticert.xml in an .eml receipt and parse it.

    The part is found via the generic recursive_mime tree (an
    application/xml leaf named daticert.xml, stored content-addressed);
    its recorded SHA-256 is cross-checked against both the stored part
    bytes and a stdlib re-read of the source. The returned record adds
    source provenance: source_eml_sha256, receipt_message_id (envelope
    Message-ID, normalised) and part {path, sha256, mime_type, filename}.
    A missing part quarantines as daticert_not_found. Raises OSError only
    for an unreadable eml_path.
    """
    path = Path(eml_path)
    data = path.read_bytes()
    record = _quarantined(REASON_NOT_FOUND, extra={
        "source_eml_sha256": _sha256(data),
        "receipt_message_id": _stdlib_message_id(data),
        "part": None,
    })

    xml_bytes = None
    part_info = None
    try:
        mime_mod = _load_recursive_mime()
    except Exception:
        mime_mod = None
    if mime_mod is not None:
        with tempfile.TemporaryDirectory(prefix="daticert-") as tmp:
            mime_record = mime_mod.process_eml(path, out_dir=tmp)
            for part in mime_record.get("parts", []):
                filename = part.get("filename") or ""
                if part.get("mime_type") == "application/xml" \
                        and filename.lower() == "daticert.xml":
                    part_info = {
                        "path": part.get("path"),
                        "sha256": part.get("sha256"),
                        "mime_type": part.get("mime_type"),
                        "filename": filename,
                    }
                    stored = Path(tmp) / "parts" / f"{part.get('sha256')}.bin"
                    if stored.exists():
                        candidate = stored.read_bytes()
                        if _sha256(candidate) == part.get("sha256"):
                            xml_bytes = candidate
                    break

    stdlib_bytes = _stdlib_daticert_bytes(data)
    if xml_bytes is None and stdlib_bytes is not None:
        # Generic tree unavailable or part not stored: stdlib re-read,
        # still must agree with the generic record when one was found.
        if part_info is None or _sha256(stdlib_bytes) == part_info["sha256"]:
            xml_bytes = stdlib_bytes
    if xml_bytes is not None and stdlib_bytes is not None \
            and _sha256(xml_bytes) != _sha256(stdlib_bytes):
        bad = _quarantined(REASON_MALFORMED, daticert_sha256=_sha256(xml_bytes),
                           extra={"part_sha_mismatch": True})
        bad.update({"source_eml_sha256": record["source_eml_sha256"],
                    "receipt_message_id": record["receipt_message_id"],
                    "part": part_info})
        return bad
    if xml_bytes is None:
        return record

    parsed = parse_daticert(xml_bytes, max_bytes=max_bytes,
                            max_elements=max_elements)
    if part_info is not None and parsed.get("daticert_sha256") \
            and parsed["daticert_sha256"] != part_info["sha256"]:
        parsed = _quarantined(REASON_MALFORMED,
                              daticert_sha256=parsed["daticert_sha256"],
                              extra={"part_sha_mismatch": True})
    parsed["source_eml_sha256"] = record["source_eml_sha256"]
    parsed["receipt_message_id"] = record["receipt_message_id"]
    parsed["part"] = part_info
    return parsed


def natural_key_for(receipt_record):
    """Spec section 3 derivation: institutional|pec|<receipt Message-ID>.

    The receipt's own Message-ID is envelope header; the synthetic
    identificativoRicevuta carries the same value in the fixtures, so it
    is the fallback for XML-only records. '|' is stripped from the final
    component (no component may contain it, spec section 2).
    """
    external = _normalized_message_id(receipt_record.get("receipt_message_id")) \
        or _normalized_message_id(receipt_record.get("identificativoRicevuta"))
    if external is None:
        return None
    return "institutional|pec|" + external.replace("|", "-")


def correlate(receipt_record, original_message_id) -> DaticertRecord:
    """Link one parsed receipt to the original by riferimentoMessageId.

    Returns a copy: state 'matched' when the normalised
    riferimentoMessageId equals the normalised original Message-ID,
    otherwise 'unmatched' with reason daticert_unmatched_reference (not a
    malformed quarantine). Already-quarantined records pass through
    unchanged except for the recorded correlation target.
    """
    target = _normalized_message_id(original_message_id)
    result = dict(receipt_record)
    result["correlation_target_message_id"] = target
    if result.get("state") == "quarantined":
        return result
    riferimento = _normalized_message_id(result.get("riferimentoMessageId"))
    if target is not None and riferimento == target:
        result["state"] = "matched"
        result["reason_codes"] = []
    else:
        result["state"] = "unmatched"
        result["reason_codes"] = [REASON_UNMATCHED]
    return result


def build_correlation(original_eml, receipt_emls) -> dict:
    """Build the pec-correlation record for one original and its receipts.

    Duplicate rule (spec section 3): same identificativoRicevuta + same
    daticert SHA-256 processed twice is an idempotent no-op (one entry);
    same identificativoRicevuta with a different daticert SHA-256 is a
    conflict - the first entry wins, the conflicting bytes are flagged
    under duplicates with state duplicate_conflict, and the first entry
    is marked duplicate_conflict True. Receipts without an
    identificativoRicevuta are never deduplicated.
    """
    original_path = Path(original_eml)
    original_data = original_path.read_bytes()
    original_message_id = _stdlib_message_id(original_data)

    receipts = []
    duplicates = []
    seen = {}
    for receipt_eml in receipt_emls:
        correlated = correlate(extract_daticert(receipt_eml), original_message_id)
        entry = {
            "kind": correlated.get("kind"),
            "identificativoRicevuta": correlated.get("identificativoRicevuta"),
            "daticert_sha256": correlated.get("daticert_sha256"),
            "natural_key": natural_key_for(correlated),
            "state": correlated.get("state"),
            "reason_codes": list(correlated.get("reason_codes") or []),
            "riferimentoMessageId": correlated.get("riferimentoMessageId"),
            "receipt_message_id": correlated.get("receipt_message_id"),
        }
        identificativo = entry["identificativoRicevuta"]
        if identificativo is not None and identificativo in seen:
            first = seen[identificativo]
            if first["daticert_sha256"] == entry["daticert_sha256"]:
                continue  # idempotent duplicate: same record, no new entry
            first["duplicate_conflict"] = True
            duplicates.append({
                "kind": entry["kind"],
                "identificativoRicevuta": identificativo,
                "daticert_sha256": entry["daticert_sha256"],
                "natural_key": entry["natural_key"],
                "state": REASON_DUPLICATE_CONFLICT,
                "reason_codes": [REASON_DUPLICATE_CONFLICT],
                "conflicts_with_sha256": first["daticert_sha256"],
            })
            continue
        if identificativo is not None:
            seen[identificativo] = entry
        receipts.append(entry)

    return {
        "kind": "pec-correlation",
        "original": {
            "message_id": original_message_id,
            "sha256": _sha256(original_data),
        },
        "receipts": receipts,
        "duplicates": duplicates,
    }


def _all_matched(correlation: dict) -> bool:
    if correlation["duplicates"]:
        return False
    return all(r.get("state") == "matched" for r in correlation["receipts"])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="daticert_parser.py",
        description="DOWNSTREAM prototype: daticert.xml extraction and PEC "
                    "receipt correlation (exit 0 matched, 3 quarantined/"
                    "unmatched/conflict, 2 usage/IO).",
    )
    parser.add_argument("receipts", nargs="+", help="receipt .eml paths")
    parser.add_argument("--original", required=True,
                        help="original .eml path to correlate against")
    args = parser.parse_args(argv)

    try:
        correlation = build_correlation(args.original, args.receipts)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(correlation, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if _all_matched(correlation) else 3


if __name__ == "__main__":
    raise SystemExit(main())
