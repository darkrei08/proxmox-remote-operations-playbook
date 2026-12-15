"""Domain-pack structured exports (Stage 6, #248).

Pure builders turning already-extracted core models into the
deterministic export documents declared by the two domain packs:
Personal Finance (structured invoice + SdI correlation + human
verification pending) and APT (PEC provenance + administrative
identifiers + synthetic entity resolution). No I/O, no fiscal
decisions: exports record extracted/linked facts and the pack's
declared workflow state only.
"""
from __future__ import annotations

import re

_ID_RE = re.compile(r"(?:SUAP|SCIA)-[A-Za-z0-9][A-Za-z0-9-]*")
_ENTITY_RE = re.compile(r"(CIN|CIR|SIST):([A-Za-z0-9]+)")


def build_finance_export(invoice_body, sdi_corr, *, pack_id, tenant,
                         foreign_pdf_sha256=None):
    """Deterministic Personal Finance export from one structured body."""
    doc = invoice_body.get("document") or {}
    payments = invoice_body.get("payments") or []
    return {
        "pack": pack_id,
        "tenant": tenant,
        "invoice_number": doc.get("numero"),
        "tipo_documento": doc.get("tipo_documento"),
        "totale_documento": invoice_body.get("totale_documento"),
        "payment_reference": payments[0].get("modalita") if payments else None,
        "linked_documents": invoice_body.get("linked_documents") or [],
        "sdi_state": (sdi_corr or {}).get("state"),
        "verification_status": "pending_human",
        "foreign_pdf_sha256": foreign_pdf_sha256,
    }


def build_apt_dossier(*, pack_id, tenant, parent_external_id, records,
                      texts_by_filename, entity_registry):
    """Deterministic APT dossier from preserved PEC records + texts.

    Entity resolution is against the caller-supplied registry
    (deployment data); unresolved codes are reported, never invented.
    """
    text = "\n".join(texts_by_filename.get(fn, "")
                     for fn in sorted(texts_by_filename))
    codes = sorted({code for _kind, code in _ENTITY_RE.findall(text)})
    return {
        "pack": pack_id,
        "tenant": tenant,
        "administrative_ids": sorted(set(_ID_RE.findall(text))),
        "entities": {c: entity_registry[c] for c in codes
                     if c in entity_registry},
        "unresolved_entities": [c for c in codes if c not in entity_registry],
        "provenance": [
            {"external_id": r.get("external_id"),
             "store_ref": r.get("store_ref"),
             "sha256": r.get("sha256")}
            for r in records
        ],
        "parent_external_id": parent_external_id,
    }
