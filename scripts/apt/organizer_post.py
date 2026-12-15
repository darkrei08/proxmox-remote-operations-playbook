"""Upload orchestration for the organizer (Stage 4 slice 6b).

Extracted verbatim from pec_organizer.py: post_attachments —
the single authoritative lifecycle (preserve -> derivative ->
intent/checkpoint -> upload -> strict task correlation ->
metadata PATCH -> association commit), plus its helpers
_wait_timeout_s, _source_kind_for and _eml_external_id.
Sibling concerns live in organizer_store (preservation),
paperless_api (transport/task correlation), pec_payload
(PEC/generic payloads) and xml_ingest (derivatives); this
module loads its own instances of them by spec.

Patch seams: patch THIS module's globals (org.organizer_post
._task_outcome / ._write_association / .apply_metadata /
.xml_ingest.render_pdf_derivative) to fault post_attachments
internals; patching org.* no longer intercepts here.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import urllib.request
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parent / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


organizer_store = _load("organizer_store", "organizer_store.py")
paperless_api = _load("paperless_api", "paperless_api.py")
pec_payload = _load("pec_payload", "pec_payload.py")
xml_ingest = _load("xml_ingest", "xml_ingest.py")

_preserve_sources = organizer_store._preserve_sources
_read_association = organizer_store._read_association
_write_association = organizer_store._write_association
_association_path = organizer_store._association_path
_clean = organizer_store._clean
_get_or_create = paperless_api._get_or_create
_document_ids = paperless_api._document_ids
_task_outcome = paperless_api._task_outcome
apply_metadata = paperless_api.apply_metadata
_api = paperless_api._api
classify_document = pec_payload.classify_document
_attachments = pec_payload._attachments
xml_first_info = xml_ingest.xml_first_info


def _wait_timeout_s():
    try:
        return float(os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S", "120"))
    except ValueError:
        return 120.0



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

