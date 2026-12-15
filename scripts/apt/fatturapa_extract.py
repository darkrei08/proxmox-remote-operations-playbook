"""XML hardening and FatturaPA extraction (Stage 4 slice 3).

Extracted verbatim from pec_organizer.py: hardened XML parsing
(daticert bounds/patterns), flat compat field extraction
(FIN-02), the structured per-body invoice model (FIN-04/05),
literal-decimal handling, and openssl P7M payload unwrapping
(content extraction only, no trust claim). XSD validation stays
in fatturapa_xsd.py and SdI receipt correlation in
sdi_receipts.py; xml_first_info orchestration stays in
pec_organizer.py for now. pec_organizer re-exports these names.
Patch seam note: constants (XML_MAX_*, INVOICE_MAX_PER_BODY) are read
from THIS module's globals; patch fatturapa_extract.XML_MAX_ELEMENTS
(not org.XML_MAX_ELEMENTS) to raise caps in tests.
"""
from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "daticert_parser", HERE / "daticert_parser.py")
daticert = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(daticert)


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

