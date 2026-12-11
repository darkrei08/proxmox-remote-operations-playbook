#!/usr/bin/env python3
"""P7M/CAdES preservation + signed-document provenance (beside-Paperless).

Preservation is not acceptance: the received .p7m bytes are copied
verbatim, content-addressed, and never modified, whatever the
signature verdict. The verdict itself is computed by the clean-room
adapter in verdict_adapter.py (#96, advisory only); this module
imports and reuses its WF-08 outcome -> WF-04 state mapping and does
not duplicate any cryptographic validation.

Layout under out_dir:
  preserved/<source_sha256>.p7m          verbatim copy, always
  derived/<payload_sha256>.bin           payload when state=accepted
  derived-quarantined/<payload_sha256>.bin  payload when quarantined
  provenance/<record_sha256>.json        WF-07-shaped record, canonical JSON

Payload extraction (honest limits):
- Attached CMS: payload bytes are the output of
  `openssl cms -verify -binary -noverify`. The chain is judged by the
  adapter verdict, not by this extraction. When openssl fails the
  content check but still emits non-empty content (tampered embedded
  payload), those bytes are kept as unverified recovered payload under
  derived-quarantined/ and the record says so; the verdict governs.
- Detached CMS: payload bytes are the caller-supplied detached
  original, verbatim. Without it there is no payload and the verdict
  is unverifiable-offline (adapter rule).
- No extractable payload: derived_path is null, never fabricated.

Record integrity: the record file is exactly the CJ-1 canonical JSON
(sorted keys, no insignificant whitespace, ensure_ascii=false, no
floats) of the record dict without record_sha256/reused envelope
fields; <record_sha256> is the SHA-256 of those bytes. Re-running
with identical source, detached original, verdict inputs and verdict
finds the existing record and reuses it (same record_sha256, no
duplicate files).

CLI exit codes: 0 accepted, 3 quarantined, 2 usage/IO error.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

# verdict_adapter.py sits beside this file; make the sibling import
# work both as a script and when loaded by file path (tests).
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import verdict_adapter as _adapter  # noqa: E402
from verdict_adapter import verdict  # noqa: E402  (reused, not duplicated)

TOOL_VERSION = "1"


@dataclass
class PreservationRecord:
    record: dict
    record_sha256: str
    record_path: Path
    preserved_path: Path
    derived_path: Path | None
    payload_sha256: str | None
    source_sha256: str
    outcome: str
    wf04_state: str
    reason_codes: list = field(default_factory=list)
    reused: bool = False
    preserved_reused: bool = False

    def as_dict(self):
        """Record JSON plus envelope fields (outside the hashed record)."""
        out = dict(self.record)
        out["record_sha256"] = self.record_sha256
        out["reused"] = self.reused
        out["preserved_reused"] = self.preserved_reused
        return out


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(obj) -> bytes:
    """CJ-1 subset needed here: sorted keys, compact, NFC, no floats."""
    def norm(value):
        if isinstance(value, float):
            raise ValueError("floats are forbidden in CJ-1 records")
        if isinstance(value, str):
            return unicodedata.normalize("NFC", value)
        if isinstance(value, dict):
            return {unicodedata.normalize("NFC", str(k)): norm(v)
                    for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [norm(v) for v in value]
        return value

    text = json.dumps(norm(obj), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)
    return text.encode("utf-8")


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _anchor_fingerprints(anchors) -> list:
    """Canonical per-anchor fingerprints (SHA-256 of DER) for record reuse."""
    items = _adapter._anchor_items(anchors)
    fingerprints = []
    for item in items:
        if isinstance(item, Path) and not item.exists():
            raise FileNotFoundError(f"trust anchor not found: {item}")
        try:
            der = _adapter._anchor_der(item)
        except Exception:
            raw = item.read_bytes() if isinstance(item, Path) else bytes(item)
            der = raw
        fingerprints.append(_sha256(der))
    return sorted(fingerprints)


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


def _inform(data: bytes) -> str:
    return "PEM" if data.lstrip().startswith(b"-----BEGIN") else "DER"


def _is_detached(path: Path, data: bytes) -> bool:
    """Same eContent-absent heuristic the adapter uses."""
    pr = _run(["openssl", "cms", "-in", str(path), "-inform", _inform(data),
               "-cmsout", "-print"])
    if pr.returncode != 0:
        return False
    return "eContent: <ABSENT>" in pr.stdout


def _extract_attached(path: Path, data: bytes, workdir: Path):
    """Return (payload_bytes|None, openssl_exit|None). See module docstring."""
    out = workdir / "cms-verify-out.bin"
    vr = _run(["openssl", "cms", "-verify", "-inform", _inform(data),
               "-in", str(path), "-binary", "-noverify", "-out", str(out)])
    if not out.exists():
        return None, vr.returncode
    payload = out.read_bytes()
    if vr.returncode == 0:
        return payload, vr.returncode
    # Verification failed but openssl emitted content (tampered embedded
    # payload): keep it as unverified recovered bytes, quarantined by
    # verdict. Empty output on failure means nothing extractable.
    return (payload or None), vr.returncode


def preserve(input_p7m_path, *, detached_original_path=None, out_dir,
             anchors=None, revoked_serials=None, revocation_status=None):
    """Preserve one .p7m and return a PreservationRecord.

    Never modifies the source (read once, read-only). Raises OSError
    on missing input/detached/anchor paths; callers (CLI) map that to
    exit 2. Signature outcomes never raise: they are recorded.
    """
    source_path = Path(input_p7m_path)
    out = Path(out_dir)
    source_bytes = source_path.read_bytes()
    source_sha = _sha256(source_bytes)
    source_size = len(source_bytes)

    detached_bytes = None
    detached_info = None
    detached_sha = None
    if detached_original_path is not None:
        detached_bytes = Path(detached_original_path).read_bytes()
        detached_sha = _sha256(detached_bytes)
        detached_info = {"sha256": detached_sha, "size_bytes": len(detached_bytes)}

    anchor_fps = _anchor_fingerprints(anchors)

    # 1. PRESERVE: verbatim content-addressed copy, idempotent.
    preserved_rel = f"preserved/{source_sha}.p7m"
    preserved_path = out / preserved_rel
    preserved_reused = False
    if preserved_path.exists() and _sha256(preserved_path.read_bytes()) == source_sha:
        preserved_reused = True
    else:
        _atomic_write(preserved_path, source_bytes)

    # 2. VERIFY (adapter) + EXTRACT payload bytes.
    v = verdict(source_bytes, trust_anchors=anchors,
                revoked_serials=revoked_serials,
                revocation_status=revocation_status,
                detached_content=detached_bytes)
    verdict_block = {
        "outcome": v.outcome,
        "wf04_state": v.wf04_state,
        "reason_codes": list(v.reason_codes),
        "backend": v.backend,
        "signer_cert_sha256": v.signer_cert_sha256,
        "signing_time": v.signing_time,
    }

    payload = None
    extraction = {"method": "none", "openssl_exit_code": None, "verified": False}
    with tempfile.TemporaryDirectory(prefix="preserve-p7m-") as td:
        workdir = Path(td)
        if detached_bytes is not None and _is_detached(preserved_path, source_bytes):
            payload = detached_bytes
            extraction = {"method": "detached-original-bytes",
                          "openssl_exit_code": None,
                          "verified": v.outcome == "valid"}
        else:
            extracted, exit_code = _extract_attached(
                preserved_path, source_bytes, workdir)
            if extracted is not None:
                payload = extracted
                extraction = {"method": "openssl-cms-verify-noverify-attached",
                              "openssl_exit_code": exit_code,
                              "verified": exit_code == 0}

    payload_sha = None
    derived_rel = None
    derived_path = None
    if payload is not None:
        payload_sha = _sha256(payload)
        # Accepted (and extraction-verified) payloads live in derived/;
        # every quarantined, non-accepted or unverified-extraction
        # payload in derived-quarantined/ (review 4d0a783f).
        extraction_verified = bool(extraction and extraction.get("verified"))
        subdir = ("derived" if v.wf04_state == "accepted" and extraction_verified
                  else "derived-quarantined")
        derived_rel = f"{subdir}/{payload_sha}.bin"
        derived_path = out / derived_rel
        if not (derived_path.exists()
                and _sha256(derived_path.read_bytes()) == payload_sha):
            _atomic_write(derived_path, payload)

    extract_inputs = [{"kind": "original_file", "hash": source_sha}]
    if detached_sha is not None:
        extract_inputs.append({"kind": "detached_original", "hash": detached_sha})
    extract_outputs = ([{"kind": "extracted_payload", "hash": payload_sha}]
                       if payload_sha is not None else [])

    validation_context = {
        "anchors_sha256": anchor_fps,
        "revoked_serials": sorted({str(s) for s in (revoked_serials or ())}),
        "revocation_status": revocation_status,
    }

    candidate = {
        "record_kind": "signature-preservation",
        "source": {"kind": "original_file", "sha256": source_sha,
                   "size_bytes": source_size, "filename": source_path.name},
        "detached_original": detached_info,
        "verdict": verdict_block,
        "validation_context": validation_context,
        "transforms": [
            {"step_id": "preserve-copy",
             "tool": {"name": "preserve_p7m", "version": TOOL_VERSION},
             "inputs": [{"kind": "original_file", "hash": source_sha}],
             "outputs": [{"kind": "preserved_copy", "hash": source_sha}],
             "processing_status": "complete"},
            {"step_id": "extract-payload",
             "tool": {"name": "preserve_p7m", "version": TOOL_VERSION},
             "inputs": extract_inputs,
             "outputs": extract_outputs,
             "extraction": extraction,
             "processing_status": "complete" if payload_sha else "failed"},
        ],
        "parents": [source_sha] + ([detached_sha] if detached_sha else []),
        "preserved_path": preserved_rel,
        "derived_path": derived_rel,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    # 3. RECORD: reuse an identical existing record (idempotency), else
    # write the new canonical-JSON record. created_at differs per real
    # first run, so reuse is matched on everything except created_at.
    prov_dir = out / "provenance"
    prov_dir.mkdir(parents=True, exist_ok=True)
    match_keys = ("source", "detached_original", "verdict",
                  "validation_context", "transforms", "parents",
                  "preserved_path", "derived_path")
    for existing_path in sorted(prov_dir.glob("*.json")):
        try:
            existing = json.loads(existing_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if existing.get("record_kind") != "signature-preservation":
            continue
        if all(existing.get(k) == candidate[k] for k in match_keys):
            # Re-ensure artifacts still exist (record reuse != data loss).
            if not preserved_path.exists():
                _atomic_write(preserved_path, source_bytes)
                preserved_reused = False
            if derived_path is not None and payload is not None \
                    and not derived_path.exists():
                _atomic_write(derived_path, payload)
            record_sha = _sha256(_canonical_json_bytes(existing))
            return PreservationRecord(
                record=existing, record_sha256=record_sha,
                record_path=existing_path, preserved_path=preserved_path,
                derived_path=(out / existing["derived_path"])
                if existing.get("derived_path") else None,
                payload_sha256=payload_sha, source_sha256=source_sha,
                outcome=v.outcome, wf04_state=v.wf04_state,
                reason_codes=list(v.reason_codes), reused=True,
                preserved_reused=preserved_reused)

    canonical = _canonical_json_bytes(candidate)
    record_sha = _sha256(canonical)
    record_path = prov_dir / f"{record_sha}.json"
    if not record_path.exists():
        _atomic_write(record_path, canonical)
    return PreservationRecord(
        record=candidate, record_sha256=record_sha, record_path=record_path,
        preserved_path=preserved_path, derived_path=derived_path,
        payload_sha256=payload_sha, source_sha256=source_sha,
        outcome=v.outcome, wf04_state=v.wf04_state,
        reason_codes=list(v.reason_codes), reused=preserved_reused,
        preserved_reused=preserved_reused)


def _cli(argv=None):
    ap = argparse.ArgumentParser(
        description="Preserve a .p7m beside Paperless with WF-07 provenance "
                    "(exit 0 accepted, 3 quarantined, 2 usage/IO error)")
    ap.add_argument("input_p7m")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--original", default=None,
                    help="detached original content file")
    ap.add_argument("--anchors", nargs="+", action="append", default=None,
                    metavar="PEM", help="trust anchor cert(s); repeatable")
    ap.add_argument("--revoked-serial", action="append", default=[],
                    help="revoked signer serial (hex); repeatable")
    ap.add_argument("--revocation-status", default=None,
                    help='e.g. "unreachable" for check-unavailable')
    args = ap.parse_args(argv)

    anchors = None
    if args.anchors:
        anchors = [a for group in args.anchors for a in group]
    try:
        rec = preserve(args.input_p7m, detached_original_path=args.original,
                       out_dir=args.out, anchors=anchors,
                       revoked_serials=args.revoked_serial or None,
                       revocation_status=args.revocation_status)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(rec.as_dict(), indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if rec.wf04_state == "accepted" else 3


if __name__ == "__main__":
    raise SystemExit(_cli())
