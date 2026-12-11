#!/usr/bin/env python3
"""Recursive MIME processing beyond native Paperless (generic layer, #99).

Generic transport layer only (WF-01, docs/document-intelligence/
email-pec-signature-ingestion.md sections 1-2 and 5): this module owns
the MIME tree, per-part MIME type / size / SHA-256, charset and defect
outcomes. It never interprets field semantics: no header semantics
beyond transport metadata (content type, charset, filename,
content disposition, transfer encoding are recorded as transport
facts), and no application-specific envelope parsing of any kind.
Downstream layers own all field meaning.

Layout under out_dir (content-addressed, idempotent reuse):
  originals/<root_sha256>.eml   verbatim copy of the top-level source,
                                never modified, written once
  linked/<sha256>.eml           serialized form of each nested
                                message/rfc822 message (see honesty note)
  parts/<sha256>.bin            decoded bytes of non-text leaf parts
                                (deduplicated by content hash)
  records/<record_sha256>.json  canonical sorted JSON record (CJ-1 style:
                                sorted keys, compact separators, NFC,
                                ensure_ascii=False, no floats); the file
                                is exactly the hashed bytes and carries
                                no envelope/hash self-reference fields

Text parts: no parts file is written. Their recorded SHA-256 is over
the CTE-decoded payload bytes as-is, in the declared charset (raw
bytes hashed as-is; no transcoding is attempted). Non-text leaf parts
get a parts file keyed by the SHA-256 of their decoded bytes.
message/rfc822 payloads are linked files under linked/, never parts
files.

Nested-message honesty limit: a linked source is the nested message
re-serialized with ``as_bytes()``, not a raw byte slice of the outer
source. Its SHA-256 is over that serialized form, and re-running on
the same source reproduces the same serialized bytes and hashes.

Containers: multipart containers are recorded as parts with
size/SHA-256 over their serialized form; they get no parts file and
their size does not count toward max_total_bytes (their leaves do).

Limits fail into the quarantine record, never as exceptions:
  depth > max_depth        -> mime_depth_exceeded (branch not descended;
                                   each multipart container level and
                                   each message/rfc822 level adds 1)
  parts + linked > max_parts -> mime_too_many_parts (processing stops;
                                   each linked source consumes 1 unit)
  decoded part > max_part_bytes -> mime_part_too_large (metadata only,
                                   no payload file for that part)
  decoded total > max_total_bytes -> mime_total_too_large (no payload
                                   file for the exceeding part, further
                                   parts are not processed)
Malformed input (parser defects, invalid base64, undecodable payload)
quarantines the affected part with mime_malformed and records defect
names; a top-level message with no headers at all (or a parse
exception) quarantines the whole record with mime_malformed.

Record state is ``quarantined`` iff reason_codes is non-empty, else
``complete``. CLI exit codes: 0 complete, 3 quarantined, 2 IO/usage.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import os
import sys
import tempfile
import unicodedata
from pathlib import Path

from email import policy
from email.parser import BytesParser

__all__ = ["process_eml", "main"]

DEFAULT_MAX_DEPTH = 5
DEFAULT_MAX_PARTS = 100
DEFAULT_MAX_PART_BYTES = 10 * 1024 * 1024
DEFAULT_MAX_TOTAL_BYTES = 25 * 1024 * 1024

REASON_DEPTH = "mime_depth_exceeded"
REASON_TOO_MANY_PARTS = "mime_too_many_parts"
REASON_PART_TOO_LARGE = "mime_part_too_large"
REASON_TOTAL_TOO_LARGE = "mime_total_too_large"
REASON_MALFORMED = "mime_malformed"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(obj) -> bytes:
    """CJ-1 subset (as in scripts/signature/preserve_p7m.py, #98)."""
    def norm(value):
        if isinstance(value, float):
            raise ValueError("floats are forbidden in canonical records")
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


def _atomic_write(path: Path, data: bytes) -> bool:
    """Write data unless an identical file already exists. True if reused."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return True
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
    return False


def _defect_names(part) -> list:
    names = []
    for defect in getattr(part, "defects", []) or []:
        names.append(type(defect).__name__)
    return names


def _safe(callable_, default=None):
    try:
        return callable_()
    except Exception:
        return default


class _Processor:
    def __init__(self, out_dir, root_sha256, limits):
        self.out_dir = Path(out_dir)
        self.root_sha256 = root_sha256
        self.limits = limits
        self.parts = []
        self.linked_sources = []
        self.reason_codes = []
        self.total_decoded = 0
        self.stopped = False

    def _add_reason(self, code):
        if code not in self.reason_codes:
            self.reason_codes.append(code)

    # -- payload decoding -------------------------------------------------

    def _decoded_leaf_payload(self, part, defects):
        """CTE-decoded payload bytes for a leaf part, or None if malformed.

        Text and non-text alike: bytes as-is after transfer decoding,
        with no charset transcoding. Strict base64 validation is done
        here because the stdlib decoder silently tolerates invalid
        base64 (it only records a defect on some access paths).
        """
        cte = _safe(lambda: str(part.get("Content-Transfer-Encoding", "")), "")
        cte = cte.strip().lower()
        payload = part.get_payload()
        if isinstance(payload, bytes):
            return payload
        if not isinstance(payload, str):
            defects.append("UndecodablePayloadDefect")
            return None
        if cte == "base64":
            compact = "".join(payload.split())
            try:
                return base64.b64decode(compact, validate=True)
            except (binascii.Error, ValueError):
                defects.append("InvalidBase64Defect")
                return None
        decoded = _safe(lambda: part.get_payload(decode=True))
        if isinstance(decoded, bytes):
            return decoded
        if decoded is None:
            # 7bit/8bit/binary with no decoding needed: recover the raw
            # payload bytes (parser may hold them as surrogate-escaped str).
            try:
                return payload.encode("ascii", "surrogateescape")
            except (UnicodeEncodeError, UnicodeDecodeError):
                defects.append("UndecodablePayloadDefect")
                return None
        defects.append("UndecodablePayloadDefect")
        return None

    # -- tree walk --------------------------------------------------------

    def visit(self, part, path, depth, source_sha256):
        """Record one node. source_sha256 is the enclosing source:
        the root hash at top level, the parent linked hash inside a
        linked source."""
        if self.stopped:
            return
        if depth > self.limits["max_depth"]:
            self._add_reason(REASON_DEPTH)
            return
        if len(self.parts) + len(self.linked_sources) \
                >= self.limits["max_parts"]:
            self._add_reason(REASON_TOO_MANY_PARTS)
            self.stopped = True
            return

        mime_type = _safe(lambda: part.get_content_type(), "text/plain")
        if mime_type == "message/rfc822":
            self._visit_rfc822(part, path, depth, source_sha256)
            return

        defects = _defect_names(part)
        entry = {
            "path": path,
            "depth": depth,
            "mime_type": mime_type,
            "size_bytes": 0,
            "sha256": _sha256(b""),
            "charset": _safe(lambda: part.get_content_charset()),
            "filename": _safe(lambda: part.get_filename()),
            "defects": defects,
            "disposition": _safe(lambda: part.get_content_disposition()),
            "handling": "container",
        }

        if part.is_multipart():
            # Container: hash the serialized form, recurse into children.
            serialized = _safe(lambda: part.as_bytes(), b"")
            entry["size_bytes"] = len(serialized)
            entry["sha256"] = _sha256(serialized)
            self.parts.append(entry)
            if defects:
                entry["handling"] = "quarantined"
                self._add_reason(REASON_MALFORMED)
            for index, child in enumerate(part.get_payload(), start=1):
                if self.stopped:
                    break
                self.visit(child, f"{path}.{index}", depth + 1, source_sha256)
            return

        # Leaf part (including a defective multipart whose payload is a
        # plain string, e.g. missing boundary: is_multipart() is False).
        entry["handling"] = "leaf"
        decoded = self._decoded_leaf_payload(part, defects)
        # Defects recorded lazily by the parser during decoding count too.
        for name in _defect_names(part):
            if name not in defects:
                defects.append(name)
        if decoded is None:
            raw = part.get_payload()
            raw_bytes = raw.encode("ascii", "surrogateescape") \
                if isinstance(raw, str) else b""
            entry["size_bytes"] = len(raw_bytes)
            entry["sha256"] = _sha256(raw_bytes)
            entry["handling"] = "quarantined"
            self.parts.append(entry)
            self._add_reason(REASON_MALFORMED)
            return

        entry["size_bytes"] = len(decoded)
        entry["sha256"] = _sha256(decoded)
        self.total_decoded += len(decoded)

        is_text = (part.get_content_maintype() == "text")
        malformed = bool(defects)
        oversized = len(decoded) > self.limits["max_part_bytes"]
        over_total = self.total_decoded > self.limits["max_total_bytes"]

        if malformed:
            entry["handling"] = "quarantined"
            self._add_reason(REASON_MALFORMED)
        elif oversized:
            entry["handling"] = "metadata_only"
            self._add_reason(REASON_PART_TOO_LARGE)
        elif over_total:
            entry["handling"] = "quarantined"
            self._add_reason(REASON_TOTAL_TOO_LARGE)
        elif is_text:
            entry["handling"] = "text_no_file"
        else:
            entry["handling"] = "stored"
            _atomic_write(self.out_dir / "parts" / f"{entry['sha256']}.bin",
                          decoded)
        if oversized:
            self._add_reason(REASON_PART_TOO_LARGE)
        if over_total:
            self._add_reason(REASON_TOTAL_TOO_LARGE)
            self.stopped = True
        self.parts.append(entry)

    def _visit_rfc822(self, part, path, depth, source_sha256):
        # Bounds are checked before storing/descending: the inner
        # message would sit at depth+1, and the linked source consumes
        # one unit of the parts budget.
        if depth + 1 > self.limits["max_depth"]:
            self._add_reason(REASON_DEPTH)
            return
        if len(self.parts) + len(self.linked_sources) \
                >= self.limits["max_parts"]:
            self._add_reason(REASON_TOO_MANY_PARTS)
            self.stopped = True
            return
        payload = part.get_payload()
        if not isinstance(payload, list) or not payload:
            defects = _defect_names(part) + ["InvalidRFC822PayloadDefect"]
            self.parts.append({
                "path": path,
                "depth": depth,
                "mime_type": "message/rfc822",
                "size_bytes": 0,
                "sha256": _sha256(b""),
                "charset": _safe(lambda: part.get_content_charset()),
                "filename": _safe(lambda: part.get_filename()),
                "defects": defects,
                "disposition": _safe(lambda: part.get_content_disposition()),
                "handling": "quarantined",
            })
            self._add_reason(REASON_MALFORMED)
            return

        inner = payload[0]
        serialized = _safe(lambda: inner.as_bytes(), b"")
        linked_sha = _sha256(serialized)
        linked = {
            "kind": "linked_source",
            "sha256": linked_sha,
            "size_bytes": len(serialized),
            "parent_sha256": source_sha256,
            "root_sha256": self.root_sha256,
            "depth": depth + 1,
            "path": path,
        }
        self.linked_sources.append(linked)
        defects = _defect_names(part)
        if defects:
            self._add_reason(REASON_MALFORMED)
        if len(serialized) > self.limits["max_part_bytes"]:
            # Metadata only for the linked payload itself; recursion
            # into the in-memory tree still continues.
            self._add_reason(REASON_PART_TOO_LARGE)
        else:
            _atomic_write(self.out_dir / "linked" / f"{linked_sha}.eml",
                          serialized)
        # The nested message adopts this node's path at depth+1 (each
        # message/rfc822 level counts toward max_depth); its own
        # children are one further level. The checks above already
        # rejected depth+1 > max_depth before storing the linked file.
        self.visit(inner, path, depth + 1, linked_sha)


def process_eml(source, *, out_dir, max_depth=DEFAULT_MAX_DEPTH,
                max_parts=DEFAULT_MAX_PARTS,
                max_part_bytes=DEFAULT_MAX_PART_BYTES,
                max_total_bytes=DEFAULT_MAX_TOTAL_BYTES) -> dict:
    """Process one .eml source (path or bytes) into out_dir.

    Returns the record dict plus envelope fields ``record_sha256`` and
    ``record_path`` (outside the hashed record bytes). Never raises on
    malformed message content; raises OSError/ValueError only for an
    unreadable source path or invalid limits.
    """
    limits = {
        "max_depth": int(max_depth),
        "max_parts": int(max_parts),
        "max_part_bytes": int(max_part_bytes),
        "max_total_bytes": int(max_total_bytes),
    }
    if limits["max_depth"] < 0 or limits["max_parts"] < 1 \
            or limits["max_part_bytes"] < 0 or limits["max_total_bytes"] < 0:
        raise ValueError(f"invalid limits: {limits}")

    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
        filename = None
    else:
        path = Path(source)
        data = path.read_bytes()
        filename = path.name

    out = Path(out_dir)
    root_sha = _sha256(data)
    _atomic_write(out / "originals" / f"{root_sha}.eml", data)

    processor = _Processor(out, root_sha, limits)
    parse_failed = False
    try:
        message = BytesParser(policy=policy.default).parsebytes(data)
    except Exception:
        parse_failed = True
        message = None

    if parse_failed or message is None or len(list(message.keys())) == 0:
        # Top-level unparseable: no headers at all, or parser exception.
        processor._add_reason(REASON_MALFORMED)
    else:
        processor.visit(message, "0", 0, root_sha)

    quarantined = sum(
        1 for p in processor.parts
        if p["handling"] in ("quarantined", "metadata_only") or p["defects"]
    )
    record = {
        "record_kind": "mime-tree",
        "root": {
            "sha256": root_sha,
            "size_bytes": len(data),
            "filename": filename,
        },
        "state": "quarantined" if processor.reason_codes else "complete",
        "reason_codes": list(processor.reason_codes),
        "limits": limits,
        "parts": processor.parts,
        "linked_sources": processor.linked_sources,
        "counts": {
            "parts": len(processor.parts),
            "linked": len(processor.linked_sources),
            "quarantined_parts": quarantined,
        },
    }
    record_bytes = _canonical_json_bytes(record)
    record_sha = _sha256(record_bytes)
    record_path = out / "records" / f"{record_sha}.json"
    _atomic_write(record_path, record_bytes)

    result = dict(record)
    result["record_sha256"] = record_sha
    result["record_path"] = str(record_path)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="recursive_mime.py",
        description="Recursive generic MIME processing (exit 0 complete, "
                    "3 quarantined, 2 IO/usage).",
    )
    parser.add_argument("source", help="path to the top-level .eml source")
    parser.add_argument("--out-dir", required=True, help="output directory")
    parser.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH)
    parser.add_argument("--max-parts", type=int, default=DEFAULT_MAX_PARTS)
    parser.add_argument("--max-part-bytes", type=int,
                        default=DEFAULT_MAX_PART_BYTES)
    parser.add_argument("--max-total-bytes", type=int,
                        default=DEFAULT_MAX_TOTAL_BYTES)
    args = parser.parse_args(argv)

    try:
        record = process_eml(
            args.source,
            out_dir=args.out_dir,
            max_depth=args.max_depth,
            max_parts=args.max_parts,
            max_part_bytes=args.max_part_bytes,
            max_total_bytes=args.max_total_bytes,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(
        f"record_sha256={record['record_sha256']} state={record['state']} "
        f"reasons={','.join(record['reason_codes']) or '-'} "
        f"parts={record['counts']['parts']} linked={record['counts']['linked']} "
        f"record_path={record['record_path']}"
    )
    return 3 if record["state"] == "quarantined" else 0


if __name__ == "__main__":
    raise SystemExit(main())
