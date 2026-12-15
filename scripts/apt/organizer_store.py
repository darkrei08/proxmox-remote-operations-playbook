"""Deployment store for the PEC organizer (DI-02/QA-01/QA-04).

Extracted verbatim from pec_organizer.py (Stage 4 decomposition):
original preservation, WF-04 manifest registration, and the
task->document association checkpoint/intent files. One physical
store directory per deployment; content-addressed originals, never
filename-derived paths. pec_organizer re-exports these names so the
public-in-module surface are unchanged (post_attachments
patch seams moved to organizer_post in slice 6b).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import threading
from pathlib import Path


def _clean(value, limit=200):
    """Collapse whitespace (no forged derivative lines) and truncate."""
    return " ".join(str(value).split())[:limit] or None


_MANIFEST_LIB = None


def _manifest_lib():
    """Load the WF-04/WF-07 library (scripts/paperless/manifest.py).

    Process-wide singleton: Stage 4 split loads this module more
    than once, so the lock itself lives in sys.modules (shared by
    every instance) and adoption requires a fully-exec'd module.
    """
    global _MANIFEST_LIB
    if _MANIFEST_LIB is None:
        lock = sys.modules.setdefault(
            "_organizer_store_manifest_lock", threading.Lock())
        with lock:
            if _MANIFEST_LIB is None:
                mod = sys.modules.get("wf04_manifest")
                if mod is None or not hasattr(mod, "IngestLedger"):
                    path = (Path(__file__).resolve().parent.parent
                            / "paperless" / "manifest.py")
                    spec = importlib.util.spec_from_file_location(
                        "wf04_manifest", path)
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules[spec.name] = mod  # dataclasses resolve via sys.modules
                    try:
                        spec.loader.exec_module(mod)
                    except BaseException:
                        sys.modules.pop(spec.name, None)
                        raise
                _MANIFEST_LIB = mod
    return _MANIFEST_LIB


def _refuse_symlink_chain(store_dir, dest):
    """Refuse symlinked components below the store root.

    The store is one deployment's physical boundary: a symlink at
    originals/, originals/<ab>/, associations/ or the destination
    itself must never redirect reads/writes outside it.
    """
    store = Path(store_dir)
    rel = Path(dest).relative_to(store)
    cur = store
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError("store_path_symlink_refused")


def _store_original(store_dir, data):
    """Atomically persist exact bytes at originals/<sha[:2]>/<sha256>.

    The path derives from content only, never from an untrusted
    filename. Existing correct bytes are a no-op; existing corrupt
    bytes raise ValueError and are never overwritten.
    """
    sha = hashlib.sha256(data).hexdigest()
    rel = Path("originals") / sha[:2] / sha
    dest = Path(store_dir) / rel
    _refuse_symlink_chain(store_dir, dest)
    if dest.exists():
        existing = dest.read_bytes()
        if len(existing) != len(data) or hashlib.sha256(existing).hexdigest() != sha:
            raise ValueError("preserved_original_hash_mismatch")
        return rel.as_posix(), sha
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
        dfd = os.open(dest.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    check = dest.read_bytes()
    if len(check) != len(data) or hashlib.sha256(check).hexdigest() != sha:
        raise ValueError("preserved_original_hash_mismatch")
    return rel.as_posix(), sha


def _load_preserved(store_dir, sha256):
    """Load preserved bytes by content hash from ONE deployment store.

    Raises LookupError when absent and ValueError on digest
    mismatch. Cross-deployment reads fail by construction: the
    caller must point at the owning deployment's physical store.
    """
    if (not isinstance(sha256, str) or len(sha256) != 64
            or any(c not in "0123456789abcdef" for c in sha256)):
        raise ValueError("sha256 must be 64 lowercase hex characters")
    dest = Path(store_dir) / "originals" / sha256[:2] / sha256
    _refuse_symlink_chain(store_dir, dest)
    if not dest.is_file():
        raise LookupError("preserved original not found in this store")
    data = dest.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("preserved_original_hash_mismatch")
    return data


def _build_manifest(tenant_class, source):
    lib = _manifest_lib()
    data = source["data"]
    sha = hashlib.sha256(data).hexdigest()
    return {
        "contract_version": "1.0.0",
        "tenant_boundary_class": tenant_class,
        "source_kind": source["source_kind"],
        "source": {
            "system": source["system"],
            "external_id": source["external_id"],
            "original_filename": source["filename"],
            "mime_type": source["mime_type"],
            "size_bytes": len(data),
        },
        "content_hash": {"algorithm": "sha256", "value": sha,
                         "basis": "original_file"},
        "storage_roles": {"source_drop": "source-drop",
                          "archive_destination": "archive",
                          "export_destination": "export"},
        "idempotency": {
            "natural_key": lib.derive_natural_key(
                tenant_class, source["system"], source["external_id"]),
            "duplicate_policy": "no_op",
            "version_kind": "initial",
        },
        "provenance_ref": f"urn:di:sha256:{sha}",
        "failure_state": {"state": "accepted"},
    }


def _preserve_sources(store_dir, sources, tenant_class):
    """Persist originals + commit WF-04 manifests BEFORE upload (DI-02).

    Per source, in order: atomic byte persistence, digest verify,
    IngestLedger register. Returns one record per source; per-source
    failures are explicit records, never exceptions, so later sources
    still process. Configuration guards fail closed by raising before
    any preservation/upload: empty tenant identity (QA-04) and a
    symlinked ledger file. A malformed source (e.g. invalid XML) is preserved
    byte-identically; its processing verdict stays in the upload
    record's extraction_error, never a silent success.
    """
    if not str(tenant_class).strip():
        # Explicit deployment identity is mandatory (QA-04): an empty
        # tenant would silently merge deployments into one keyspace.
        raise ValueError("tenant_boundary_class_required")
    lib = _manifest_lib()
    store = Path(store_dir)
    ledger_path = store / "ingest-ledger.sqlite3"
    if ledger_path.is_symlink():
        raise ValueError("store_path_symlink_refused")
    try:
        store.mkdir(parents=True, exist_ok=True)
        ledger_ctx = lib.IngestLedger(ledger_path)
    except Exception as exc:
        return [{"external_id": s["external_id"],
                 "source_kind": s["source_kind"],
                 "sha256": hashlib.sha256(s["data"]).hexdigest(),
                 "outcome": "preservation_failed", "reason_codes": [],
                 "error": _clean(f"{type(exc).__name__}: {exc}", 200)}
                for s in sources]
    records = []
    with ledger_ctx as ledger:
        for source in sources:
            data = source["data"]
            sha = hashlib.sha256(data).hexdigest()
            base = {"external_id": source["external_id"],
                    "source_kind": source["source_kind"], "sha256": sha}
            try:
                ref, _ = _store_original(store, data)
            except Exception as exc:
                records.append({**base, "outcome": "preservation_failed",
                                "reason_codes": [],
                                "error": _clean(f"{type(exc).__name__}: {exc}", 200)})
                continue
            decision = ledger.register(_build_manifest(tenant_class, source))
            records.append({**base, "store_ref": ref,
                            "natural_key": decision.natural_key,
                            "outcome": decision.outcome.value,
                            "reason_codes": list(decision.reason_codes),
                            "manifest_digest": decision.manifest_digest})
    return records


def _association_path(store_dir, manifest_digest):
    return Path(store_dir) / "associations" / f"{manifest_digest}.json"


def _read_association(store_dir, manifest_digest):
    if not manifest_digest:
        return None
    try:
        dest = _association_path(store_dir, manifest_digest)
        _refuse_symlink_chain(store_dir, dest)
        payload = json.loads(dest.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else None
    except Exception:
        return None


def _write_association(store_dir, prec, task_id, document_id):
    """Atomically record the task->document association for a manifest."""
    dest = _association_path(store_dir, prec["manifest_digest"])
    _refuse_symlink_chain(store_dir, dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = {"natural_key": prec["natural_key"],
               "manifest_digest": prec["manifest_digest"],
               "sha256": prec["sha256"], "task_id": task_id,
               "document_id": document_id}
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, sort_keys=True))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

