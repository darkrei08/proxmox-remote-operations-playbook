"""Paperless API client for the PEC organizer (Stage 4 extraction).

Extracted verbatim from pec_organizer.py: the _api transport,
_get_or_create provisioning, full-pagination _document_ids, the
strict task-API _task_outcome correlation, and apply_metadata.
The legacy _find_document filename matcher deliberately stays in
pec_organizer.py (tests patch org._api and expect it to intercept).
pec_organizer re-exports these names; call sites unchanged.
Patch seam note: internal calls here resolve _api in THIS module, so
patch paperless_api._api (not org._api) to intercept moved functions.
"""
from __future__ import annotations

import json
import urllib.request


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


def _clean(value, limit=200):
    """Collapse whitespace (no forged derivative lines) and truncate."""
    return " ".join(str(value).split())[:limit] or None
