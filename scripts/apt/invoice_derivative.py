"""Deterministic derivative rendering (Stage 4 slice 4).

Extracted verbatim from pec_organizer.py: the minimal text-PDF
renderer (no timestamps/IDs; cp1252 text layer, full Unicode only
in derivative_text/JSON) and the FIN-06 structured-invoice
derivative lines. Pure functions of their inputs.
pec_organizer re-exports these names; xml_first_info lives in
xml_ingest.py and resolves render_pdf_derivative there (patch
org.xml_ingest.render_pdf_derivative to fault the derivative).
"""
from __future__ import annotations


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

