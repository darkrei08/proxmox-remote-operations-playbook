"""SdI (Sistema di Interscambio) outcome receipts: parse + correlate (FIN-07, #282).

Standalone module (no pec_organizer integration; ingestion routing is
a follow-up). PA-regime outcomes only: one public XSD
(MessaggiTypes_v1.1.xsd, fatturapa_schemas.json pin kind
"sdi_messaggi", fetched never vendored - AdE licence UNCLEAR as in
FIN-03) defines six roots in http://www.fatturapa.gov.it/sdi/
messaggi/v1.0. The B2B/B2C regime (different namespace/roots such as
RicevutaScarto) is out of scope: unsupported_root.

Contract: parse_sdi_outcome NEVER raises on content problems.
Malformed/oversize/DOCTYPE input (the hardened _parse_xml caps,
reused from pec_organizer) yields the error record
{"schema_version": 1, "error": <token...>, "sha256": ..., "size": ...}
and no outcome fields. Well-formed input always yields the full
record; unsupported roots yield outcome_type/status
"unsupported_root" with correlation fields left None.

Correlation key is IdentificativoSdI (assigned by SdI at
transmission, present in every outcome); NomeFile is secondary.
IdTrasmittente/ProgressivoInvio are NOT in receipts and are never
used. None of the statuses implies payment: "paid" is never
inferred from any SdI outcome.

signature_present records only that a ds:Signature element exists in
the xmldsig namespace. No trust claim is made or implied.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Reuse the hardened parse/extract helpers from pec_organizer (FIN-02):
# pec_organizer loads its siblings by file location and never imports
# this module, so there is no import cycle. Loaded lazily-by-file to
# match that pattern (no sys.path assumptions).
_SPEC = importlib.util.spec_from_file_location(
    "pec_organizer_sdi", HERE / "pec_organizer.py")
_org = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_org)
_local, _clean = _org._local, _org._clean
_parse_xml, _path_text, _path_elements = (
    _org._parse_xml, _org._path_text, _org._path_elements)

SDI_NS = "http://www.fatturapa.gov.it/sdi/messaggi/v1.0"
DS_NS = "http://www.w3.org/2000/09/xmldsig#"
SUPPORTED_ROOTS = ("RicevutaConsegna", "NotificaScarto",
                   "NotificaMancataConsegna", "NotificaEsito",
                   "AttestazioneTrasmissioneFattura",
                   "NotificaDecorrenzaTermini")
_STATUS_BY_ROOT = {
    "RicevutaConsegna": "delivered",
    "NotificaScarto": "rejected_by_sdi",
    "NotificaMancataConsegna": "delivery_impossible_temporary",
    "AttestazioneTrasmissioneFattura": "transmission_attested",
    "NotificaDecorrenzaTermini": "deadline_expired_no_outcome",
}
_STATUS_BY_ESITO = {"EC01": "accepted_by_pa_customer",
                    "EC02": "rejected_by_pa_customer"}
MAX_BYTES = 1024 * 1024
MAX_ERRORS = 10
ENV_DIR = "FATTURAPA_SCHEMAS_DIR"
DEFAULT_DIR_NAME = ".fatturapa-schemas"
_SCHEMA_CACHE = {}


def parse_sdi_outcome(data):
    """Parse one SdI outcome XML blob into the FIN-07 record (see module docstring)."""
    digest = hashlib.sha256(data).hexdigest()
    try:
        root = _parse_xml(data)
    except Exception as exc:  # recorded, never raised (error contract above)
        message = " ".join(str(exc).split())
        if message.startswith(("xml_too_large", "xml_doctype_or_entity_forbidden",
                               "xml_too_many_elements")):
            error = message[:300]
        else:
            error = f"malformed_xml: {message}"[:300]
        return {"schema_version": 1, "error": error,
                "sha256": digest, "size": len(data)}

    tag = root.tag if isinstance(root.tag, str) else ""
    namespace = tag[1:].split("}", 1)[0] if tag.startswith("{") else ""
    root_name = _local(tag)
    supported = root_name in SUPPORTED_ROOTS and namespace == SDI_NS
    outcome_type = root_name if supported else "unsupported_root"

    errors = []
    if supported and root_name == "NotificaScarto":
        for err in _path_elements(root, "ListaErrori", "Errore"):
            errors.append({"codice": _path_text(err, "Codice"),
                           "descrizione": _path_text(err, "Descrizione")})

    esito_committente = None
    if supported and root_name == "NotificaEsito" and _path_elements(root, "EsitoCommittente"):
        esito_committente = {
            "identificativo_sdi": _path_text(root, "EsitoCommittente", "IdentificativoSdI"),
            "esito": _path_text(root, "EsitoCommittente", "Esito"),
            "descrizione": _path_text(root, "EsitoCommittente", "Descrizione"),
        }

    if not supported:
        status = "unsupported_root"
    elif root_name == "NotificaEsito":
        esito = (esito_committente or {}).get("esito")
        status = _STATUS_BY_ESITO.get(esito, "pa_customer_outcome_unknown")
    else:
        status = _STATUS_BY_ROOT[root_name]

    def _text(*path):
        return _path_text(root, *path) if supported else None

    riferimento = None
    if supported and _path_elements(root, "RiferimentoArchivio"):
        riferimento = {
            "identificativo_sdi": _text("RiferimentoArchivio", "IdentificativoSdI"),
            "nome_file": _text("RiferimentoArchivio", "NomeFile"),
        }

    return {
        "schema_version": 1,
        "root": root_name,
        "namespace": namespace,
        "outcome_type": outcome_type,
        "status": status,
        # Kept as the cleaned literal text (integer per XSD; leading
        # zeros preserved, never converted to int).
        "identificativo_sdi": _text("IdentificativoSdI"),
        "nome_file": _text("NomeFile"),
        "data_ora_ricezione": _text("DataOraRicezione"),
        "data_ora_consegna": _text("DataOraConsegna"),
        "destinatario_codice": _text("Destinatario", "Codice"),
        "destinatario_descrizione": _text("Destinatario", "Descrizione"),
        "message_id": _text("MessageId"),
        "errors": errors,
        "esito_committente": esito_committente,
        "hash_file_originale": _text("HashFileOriginale"),
        "riferimento_file": riferimento,
        # Presence only (ds:Signature in the xmldsig namespace anywhere
        # in the tree); never a trust/verification claim.
        "signature_present": any(
            isinstance(el.tag, str) and el.tag == f"{{{DS_NS}}}Signature"
            for el in root.iter()),
        "sha256": digest,
        "size": len(data),
    }


def _key(value):
    """Normalised correlation key: non-empty string form, else None (never matches)."""
    if value is None:
        return None
    text = (value if isinstance(value, str) else str(value)).strip()
    return text or None


def correlate_outcome(record, transmissions):
    """Correlate one outcome record against transmission dicts. Pure, no I/O.

    Strict rule: IdentificativoSdI decides when present in the record
    (1 hit matched, >1 ambiguous, 0 unmatched - nome_file never
    rescues an id miss). NomeFile is tried only when the record has
    no identificativo_sdi; unique hit matches, multiple hits are
    ambiguous. Empty/None keys never match. Returns
    {"state": "matched"|"ambiguous"|"unmatched",
     "basis": "identificativo_sdi"|"nome_file"|None, "matches": [indices]}.
    """
    record = record or {}
    transmissions = list(transmissions or [])
    id_key = _key(record.get("identificativo_sdi"))
    if id_key is not None:
        basis, wanted = "identificativo_sdi", id_key
    else:
        basis, wanted = "nome_file", _key(record.get("nome_file"))
        if wanted is None:
            return {"state": "unmatched", "basis": None, "matches": []}
    matches = [i for i, tx in enumerate(transmissions)
               if isinstance(tx, dict) and _key(tx.get(basis)) == wanted]
    state = "matched" if len(matches) == 1 else "ambiguous" if matches else "unmatched"
    return {"state": state, "basis": basis, "matches": matches}


# --- offline XSD validation (mirrors fatturapa_xsd FIN-03 discipline) ---

def _schemas_dir_default():
    return Path(os.environ.get(ENV_DIR) or (HERE / DEFAULT_DIR_NAME))


def _load_manifest():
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
    """Compile the pinned SdI schema offline; W3C import resolved locally."""
    key = (str(path), hashlib.sha256(path.read_bytes()).hexdigest(), xmldsig_sha256)
    if key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[key]
    if hashlib.sha256(xmldsig_path.read_bytes()).hexdigest() != xmldsig_sha256:
        raise ValueError("xmldsig_hash_mismatch")

    class _Resolver(etree.Resolver):
        def resolve(self, url, pubid, context):
            if "xmldsig" in url and xmldsig_path.exists():
                return self.resolve_filename(str(xmldsig_path), context)
            return None

    parser = etree.XMLParser(no_network=True, resolve_entities=False,
                             load_dtd=False, dtd_validation=False, huge_tree=False)
    parser.resolvers.add(_Resolver())
    compiled = etree.XMLSchema(etree.parse(str(path), parser))
    _SCHEMA_CACHE[key] = compiled
    return compiled


def validate_sdi_outcome_xsd(data, root_localname, root_namespace, *, schemas_dir=None):
    """Validate bytes against the pinned MessaggiTypes XSD (FIN-03 discipline).

    Same result shape/reason vocabulary as fatturapa_xsd: both pins are
    hash-verified before any compile, no network, entities unresolved.
    """
    if root_localname not in SUPPORTED_ROOTS or root_namespace != SDI_NS:
        return _result("unsupported_root")
    if len(data) > MAX_BYTES:
        return _result("not_checked", reason="xml_too_large", wellformed=False)
    try:
        from lxml import etree
    except Exception:
        return _result("not_checked", reason="lxml_unavailable")

    base = Path(schemas_dir) if schemas_dir is not None else _schemas_dir_default()
    manifest = _load_manifest()
    pin = next((s for s in manifest if s.get("kind") == "sdi_messaggi"), None)
    xmldsig_pin = next((s for s in manifest if s.get("kind") == "xmldsig"), None)
    parser = etree.XMLParser(no_network=True, resolve_entities=False,
                             load_dtd=False, dtd_validation=False, huge_tree=False)
    try:
        doc = etree.fromstring(data, parser)
        if isinstance(doc, etree._ElementTree):
            doc = doc.getroot()
        tree = etree.ElementTree(doc)
    except Exception as exc:  # malformed: caller error path, not XSD-invalid
        line = int(getattr(exc, "position", (0,))[0] or 0) if hasattr(exc, "position") else 0
        return _result("not_checked", reason="malformed_xml", wellformed=False,
                       errors=[{"line": line,
                                "message": " ".join(str(exc).split())[:300]}])
    path = base / pin["file"] if pin else None
    if pin is None or not path.exists():
        return _result("not_checked", reason="schema_unavailable")
    if hashlib.sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        return _result("not_checked", reason="schema_hash_mismatch")
    xmldsig = base / xmldsig_pin["file"] if xmldsig_pin else None
    if xmldsig_pin is None or not xmldsig.exists():
        return _result("not_checked", reason="schema_unavailable")
    if hashlib.sha256(xmldsig.read_bytes()).hexdigest() != xmldsig_pin["sha256"]:
        return _result("not_checked", reason="schema_hash_mismatch")
    try:
        schema = _compile(etree, path, xmldsig, xmldsig_pin["sha256"])
    except Exception:
        return _result("not_checked", reason="schema_compile_error")
    if schema.validate(tree):
        return _result("valid", schema_file=pin["file"], schema_sha256=pin["sha256"])
    return _result("invalid", schema_file=pin["file"], schema_sha256=pin["sha256"],
                   errors=_dedup_errors(schema.error_log))
