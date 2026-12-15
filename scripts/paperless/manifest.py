"""WF-04 ingestion manifests + WF-07 provenance/idempotency library (v1).

Implements, exactly as specified in
``docs/document-intelligence/ingestion-contract.md`` (WF-04) and
``docs/document-intelligence/provenance-standard.md`` (WF-07):

- schema validation of ``document-ingestion-manifest.v1`` manifests with
  fail-closed quarantine reason codes,
- NT-1 canonical text (provenance-standard section 1.1),
- CJ-1 canonical JSON and the framed digest grammar (section 1.2),
- the ``cache:v1`` cache key (section 1.2 / 4.2; the key deliberately has
  no boundary/deployment component - cache isolation is separate stores),
- document identity / lineage classification (NEW / DUPLICATE / REVISION /
  RESCAN) and a persistent sqlite-backed :class:`IngestLedger`.

Reason-code mapping (validate_manifest): the docs name exactly one schema
quarantine code, ``natural_key_delimiter`` (WF-07 section 2), plus the
WF-04 rules it must enforce (unknown contract major, missing content hash
= no byte identity, missing ``supersedes_content_hash``).  Failures that
map to one of those get a specific code (``unsupported_contract_major``,
``missing_content_hash``, ``missing_supersedes_content_hash``,
``missing_reason_code``, ``natural_key_mismatch``); every other schema
failure maps by validator keyword (``invalid_type``, ``invalid_enum_value``,
``invalid_format``, ``additional_property``, ``missing_required_field``)
and anything unmapped gets the documented generic code
``schema_violation``.  Any doubt is quarantine: ``ok`` is False unless the
manifest passes the schema and every semantic check.

Complete emitted reason-code taxonomy (one line per code):

- ``additional_property`` -> schema ``additionalProperties: false`` violation.
- ``ambiguous_changed_version`` -> same natural key, differing content hash,
  but ``version_kind`` is neither ``revision`` nor ``rescan``.
- ``basis_mismatch`` -> incoming and stored ``content_hash.basis`` differ
  (different bases are never compared).
- ``invalid_content_hash_algorithm`` -> ``content_hash.algorithm`` is not
  the schema const ``sha256``.
- ``invalid_enum_value`` -> value outside a schema ``enum``.
- ``invalid_format`` -> ``pattern`` / ``format`` (incl. invalid RFC 3339
  ``date-time``) / ``minLength`` / ``maxLength`` / ``minimum`` violation.
- ``invalid_json`` -> CLI only: manifest file unreadable or not JSON.
- ``invalid_type`` -> wrong JSON type, incl. ANY float anywhere in the
  manifest (CJ-1 forbids floats, integral-valued ones included).
- ``manifest_quarantined`` -> ``failure_state.state`` is ``quarantined``.
- ``manifest_rejected`` -> ``failure_state.state`` is ``rejected``.
- ``missing_content_hash`` -> required ``content_hash`` absent.
- ``missing_reason_code`` -> ``quarantined``/``rejected`` state without a
  ``failure_state.reason_code``.
- ``missing_required_field`` -> any other required property absent.
- ``missing_supersedes_content_hash`` -> ``revision``/``rescan`` without
  ``supersedes_content_hash``.
- ``natural_key_delimiter`` -> a natural-key component contains ``|``.
- ``natural_key_mismatch`` -> ``idempotency.natural_key`` differs from the
  derived ``tenant_boundary_class|system|external_id``.
- ``schema_violation`` -> generic code: unmapped schema failure, validator
  unavailable, or a CJ-1 encoding failure while registering.
- ``supersedes_mismatch`` -> ``supersedes_content_hash`` differs from the
  stored original-file hash for the natural key.
- ``supersedes_unknown`` -> ``revision``/``rescan`` claim with no stored
  version under the same natural key to supersede.
- ``unsupported_contract_major`` -> ``contract_version`` is not ``1.x.y``.

Future Paperless integration point (NOT wired here, future ticket): a
Paperless pre-consume / consumer hook would call ``validate_manifest`` on
the beside-Paperless manifest before consumption and ``IngestLedger``
.``register`` to record the idempotency decision; a QUARANTINE outcome
maps to the WF-04 ``failure_state: quarantined`` beside-Paperless state
(tag ``state:quarantined``).  This module never talks to Paperless.

Dependency: ``jsonschema`` (plus the Python standard library only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

__all__ = [
    "GENERIC_REASON_CODE",
    "IngestLedger",
    "LedgerDecision",
    "Outcome",
    "Relation",
    "ValidationResult",
    "cache_key_v1",
    "cj1_encode",
    "classify_relation",
    "derive_natural_key",
    "document_identity",
    "framed_digest",
    "load_schema",
    "manifest_digest",
    "nt1_normalize",
    "validate_manifest",
]

GENERIC_REASON_CODE = "schema_violation"
_SCHEMA_RELATIVE = Path(
    "docs/document-intelligence/schemas/document-ingestion-manifest.v1.schema.json"
)
_HEX64 = re.compile(r"^[a-f0-9]{64}$")
_RFC3339_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}(:\d{2}(\.\d+)?)?"
    r"([Zz]|[+-]\d{2}:\d{2})$"
)


def load_schema() -> dict:
    """Load the WF-04 v1 schema, resolved from this file's location."""
    repo_root = Path(__file__).resolve().parents[2]
    return json.loads((repo_root / _SCHEMA_RELATIVE).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- validation


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    reason_codes: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()

    def __bool__(self) -> bool:  # fail-closed convenience
        return self.ok


def _reason_for_error(error) -> str:
    path = tuple(error.path)
    if error.validator == "required":
        match = re.search(r"'([^']+)' is a required property", error.message)
        missing = match.group(1) if match else ""
        if missing == "content_hash":
            return "missing_content_hash"
        if missing == "reason_code":
            return "missing_reason_code"
        if missing == "supersedes_content_hash":
            return "missing_supersedes_content_hash"
        return "missing_required_field"
    if path == ("contract_version",) and error.validator == "pattern":
        return "unsupported_contract_major"
    if error.validator == "const" and path == ("content_hash", "algorithm"):
        return "invalid_content_hash_algorithm"
    return {
        "type": "invalid_type",
        "enum": "invalid_enum_value",
        "pattern": "invalid_format",
        "format": "invalid_format",
        "additionalProperties": "additional_property",
        "minLength": "invalid_format",
        "maxLength": "invalid_format",
        "minimum": "invalid_format",
    }.get(error.validator, GENERIC_REASON_CODE)


def _float_location(obj):
    """Dotted location of the first float anywhere in ``obj``, else None.

    Fail-closed pre-walk: jsonschema accepts integral floats (1048576.0)
    as ``integer``, but CJ-1 forbids every float, so any float - key or
    value, nested in dicts/lists/tuples - must quarantine up front.
    """
    seen: set[int] = set()
    stack = [(obj, "<root>")]
    while stack:
        value, location = stack.pop()
        if isinstance(value, float):
            return location
        if isinstance(value, dict):
            if id(value) in seen:
                continue
            seen.add(id(value))
            for key, item in reversed(list(value.items())):
                child = f"{location}.{key}" if location != "<root>" else str(key)
                if isinstance(key, float):
                    return child
                stack.append((item, child))
        elif isinstance(value, (list, tuple)):
            if id(value) in seen:
                continue
            seen.add(id(value))
            for index, item in enumerate(reversed(value)):
                stack.append((item, f"{location}[{len(value) - 1 - index}]"))
    return None


def _is_rfc3339_datetime(value) -> bool:
    """True iff ``value`` is a valid RFC 3339 date-time with an offset."""
    if not isinstance(value, str) or not _RFC3339_RE.match(value):
        return False
    normalized = value[:10] + "T" + value[11:] if value[10] == "t" else value
    if normalized[-1] in "Zz":
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _make_format_checker():
    """FormatChecker with a real stdlib RFC 3339 ``date-time`` check.

    This jsonschema build ships without a date-time checker (silent
    no-op), so ``received_at: "not-a-date"`` would otherwise pass.
    """
    from jsonschema import FormatChecker

    checker = FormatChecker()

    @checker.checks("date-time")
    def _check_date_time(value):
        return not isinstance(value, str) or _is_rfc3339_datetime(value)

    return checker


def validate_manifest(obj) -> ValidationResult:
    """Validate a manifest dict against the v1 schema + WF-04/WF-07 rules.

    Fail-closed: any schema error or semantic violation returns
    ``ok=False`` with reason codes; it never raises on bad input.
    """
    float_at = _float_location(obj)
    if float_at is not None:
        return ValidationResult(
            False,
            ("invalid_type",),
            (f"{float_at}: float values are forbidden (CJ-1); "
             "use integer or string units",),
        )
    from jsonschema import Draft202012Validator

    if not isinstance(obj, dict):
        return ValidationResult(
            False, ("invalid_type",), ("manifest must be a JSON object",)
        )
    try:
        validator = Draft202012Validator(
            load_schema(), format_checker=_make_format_checker()
        )
        errors = sorted(
            validator.iter_errors(obj),
            key=lambda e: (tuple(str(p) for p in e.absolute_path), e.message),
        )
    except Exception as exc:  # schema unreadable / checker unavailable: quarantine
        return ValidationResult(
            False, (GENERIC_REASON_CODE,), (f"validator unavailable: {exc}",)
        )

    reason_codes: list[str] = []
    messages: list[str] = []
    for error in errors:
        code = _reason_for_error(error)
        if code not in reason_codes:
            reason_codes.append(code)
        location = ".".join(str(p) for p in error.absolute_path) or "<root>"
        messages.append(f"{location}: {error.message}")

    if not errors:
        # Semantic rules the schema deliberately does not pattern-enforce
        # (WF-04 idempotency row, WF-07 section 2).
        source = obj.get("source") or {}
        idempotency = obj.get("idempotency") or {}
        parts = (
            obj.get("tenant_boundary_class"),
            source.get("system"),
            source.get("external_id"),
        )
        if any(isinstance(p, str) and "|" in p for p in parts):
            reason_codes.append("natural_key_delimiter")
            messages.append("natural-key component contains '|'")
        elif all(isinstance(p, str) for p in parts):
            expected = derive_natural_key(*parts)
            if idempotency.get("natural_key") != expected:
                reason_codes.append("natural_key_mismatch")
                messages.append(
                    f"natural_key must be {expected!r} "
                    f"(got {idempotency.get('natural_key')!r})"
                )

    return ValidationResult(not reason_codes, tuple(reason_codes), tuple(messages))


# ------------------------------------------------------------------- NT-1


def nt1_normalize(text: str) -> str:
    """Canonicalise text per NT-1 (provenance-standard section 1.1).

    Order matters and follows the numbered steps: drop one leading U+FEFF,
    NFC, CRLF/CR->LF + Zs/NBSP->space + tab->space, delete C0 controls
    except LF and FF (U+000C, the page separator, is preserved) and U+007F,
    per-line collapse/trim of spaces, collapse 3+ LF to exactly 2 LF and
    strip LF/spaces at the boundaries.  The result encodes as UTF-8 with
    no BOM when hashed.  NOTE: NFC uses the runtime Unicode version
    (``unicodedata.unidata_version``); NT-1 normatively pins Unicode 16.0,
    so a different runtime version must be recorded in the processing
    fingerprint rather than claiming conformance (section 1.1 step 2).
    """
    if not isinstance(text, str):
        raise TypeError(f"nt1_normalize expects str, got {type(text).__name__}")
    if text.startswith("\ufeff"):
        text = text[1:]
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(
        " " if (ch == "\t" or unicodedata.category(ch) == "Zs") else ch
        for ch in text
    )
    text = "".join(
        ch
        for ch in text
        if ch in ("\n", "\f") or not (ord(ch) < 0x20 or ord(ch) == 0x7F)
    )
    lines = [re.sub(r" +", " ", line).strip(" ") for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(" \n")


# ------------------------------------------------------------------- CJ-1


def cj1_encode(obj) -> bytes:
    """Canonically encode ``obj`` per CJ-1 (provenance-standard 1.2).

    Keys sorted by Unicode codepoint, separators ``,``/``,`` ``:``, strings
    NFC-normalised and JSON-escaped with ensure_ascii=False semantics,
    integers decimal, floats forbidden (ValueError), arrays in order.
    """
    return _cj1(obj).encode("utf-8")


def _cj1(obj) -> str:
    if obj is None:
        return "null"
    if isinstance(obj, bool):  # before int: bool is an int subclass
        return "true" if obj else "false"
    if isinstance(obj, int):
        return str(obj)
    if isinstance(obj, float):
        raise ValueError("CJ-1 forbids floats; use integer or string units")
    if isinstance(obj, str):
        return json.dumps(unicodedata.normalize("NFC", obj), ensure_ascii=False)
    if isinstance(obj, dict):
        items = []
        seen_keys: set[str] = set()
        for key in obj:
            if not isinstance(key, str):
                raise TypeError("CJ-1 object keys must be strings")
            normalized_key = unicodedata.normalize("NFC", key)
            if normalized_key in seen_keys:
                raise ValueError(
                    f"CJ-1 keys collide after NFC normalisation: {normalized_key!r}"
                )
            seen_keys.add(normalized_key)
            items.append((normalized_key, obj[key]))
        items.sort(key=lambda kv: kv[0])
        body = ",".join(f"{json.dumps(k, ensure_ascii=False)}:{_cj1(v)}" for k, v in items)
        return "{" + body + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_cj1(v) for v in obj) + "]"
    raise TypeError(f"CJ-1 cannot encode {type(obj).__name__}")


# ------------------------------------------------------------- framed digest


def framed_digest(domain: str, parts) -> str:
    """SHA-256 hex of ``label || 0x00 || payload`` (WF-07 1.2 grammar).

    ``parts`` is an iterable of bytes, str (UTF-8) or int (decimal ASCII),
    joined by single 0x00 bytes.  The label must be non-empty ASCII.
    """
    if not isinstance(domain, str) or not domain or not domain.isascii():
        raise ValueError("framing label must be a non-empty ASCII string")
    encoded_parts: list[bytes] = []
    for part in parts:
        if isinstance(part, bool):
            raise TypeError("framed digest parts cannot be bool")
        if isinstance(part, bytes):
            encoded_parts.append(part)
        elif isinstance(part, str):
            encoded_parts.append(part.encode("utf-8"))
        elif isinstance(part, int):
            encoded_parts.append(str(part).encode("ascii"))
        else:
            raise TypeError(f"framed digest part type: {type(part).__name__}")
    payload = domain.encode("ascii") + b"\x00" + b"\x00".join(encoded_parts)
    return hashlib.sha256(payload).hexdigest()


def cache_key_v1(
    stage,
    input_value_hex,
    input_basis,
    tool_name,
    tool_version,
    model_file_sha256_or_null,
    config_fingerprint,
    contract_major,
) -> str:
    """``cache:v1`` framed digest over the CJ-1 encoding (WF-07 1.2/4.2).

    The object uses the input hash as hex *text* inside CJ-1 (no raw-bytes
    rule here) and deliberately contains no boundary/deployment component:
    cache isolation is separate stores per deployment, never the key.
    """
    obj = {
        "stage": stage,
        "input_value_hex": input_value_hex,
        "input_basis": input_basis,
        "tool_name": tool_name,
        "tool_version": tool_version,
        "model_file_sha256_or_null": model_file_sha256_or_null,
        "config_fingerprint": config_fingerprint,
        "contract_major": contract_major,
    }
    return framed_digest("cache:v1", [cj1_encode(obj)])


def manifest_digest(manifest: dict) -> str:
    """Framed digest over the CJ-1 encoding of a whole manifest."""
    return framed_digest("manifest:v1", [cj1_encode(manifest)])


# ------------------------------------------------------- identity / lineage


class Relation(Enum):
    NEW = "NEW"
    DUPLICATE = "DUPLICATE"
    REVISION = "REVISION"
    RESCAN = "RESCAN"
    QUARANTINE = "QUARANTINE"


def derive_natural_key(tenant_boundary_class: str, system: str, external_id: str) -> str:
    """``tenant|system|external_id`` - the single WF-04/WF-07 derivation."""
    return f"{tenant_boundary_class}|{system}|{external_id}"


def document_identity(content_sha256_hex: str) -> str:
    """Source identity for a content hash: the 64-hex SHA-256 itself.

    Per WF-07 section 1, the ``original_file`` hash is the primary byte
    identity; values of different bases are never compared, so callers
    must group/compare only within one basis (the ledger does).  Document
    identity proper is ``natural_key + document_version_seq`` (section 3),
    which the ledger owns; this helper only validates the hash form.
    """
    if not isinstance(content_sha256_hex, str) or not _HEX64.match(content_sha256_hex):
        raise ValueError("content hash must be 64 lowercase hex characters")
    return content_sha256_hex


def _natural_key_of(manifest) -> str | None:
    """Best-effort natural key from a (possibly malformed) manifest."""
    if not isinstance(manifest, dict):
        return None
    idempotency = manifest.get("idempotency")
    if not isinstance(idempotency, dict):
        return None
    natural_key = idempotency.get("natural_key")
    return natural_key if isinstance(natural_key, str) else None


def _content_hash(manifest: dict):
    ch = manifest.get("content_hash") or {}
    return ch.get("value"), ch.get("basis")


def classify_relation(incoming: dict, stored: dict | None):
    """Classify ``incoming`` against the latest stored manifest for its key.

    Returns ``(Relation, reason_codes)`` using only WF-04-defined fields:
    same natural key + same original-file hash is always DUPLICATE (the
    no-op invariant, both duplicate policies); a differing hash needs
    ``version_kind`` revision/rescan plus a ``supersedes_content_hash``
    equal to the stored original-file hash, else QUARANTINE.  Different
    bases are never compared (QUARANTINE ``basis_mismatch``).  No stored
    manifest is NEW - including a differing hash under a new natural key
    (supersedes governs versions within one key only) - except a
    revision/rescan claim with nothing to supersede (QUARANTINE).
    """
    version_kind = (incoming.get("idempotency") or {}).get("version_kind", "initial")
    in_value, in_basis = _content_hash(incoming)
    if stored is None:
        if version_kind in ("revision", "rescan"):
            return Relation.QUARANTINE, ("supersedes_unknown",)
        return Relation.NEW, ()

    st_value, st_basis = _content_hash(stored)
    if (incoming.get("idempotency") or {}).get("natural_key") != (
        stored.get("idempotency") or {}
    ).get("natural_key"):
        if version_kind in ("revision", "rescan"):
            return Relation.QUARANTINE, ("supersedes_unknown",)
        return Relation.NEW, ()
    if in_basis != st_basis:
        return Relation.QUARANTINE, ("basis_mismatch",)
    if in_value == st_value:
        return Relation.DUPLICATE, ()
    if version_kind not in ("revision", "rescan"):
        return Relation.QUARANTINE, ("ambiguous_changed_version",)
    supersedes = (incoming.get("idempotency") or {}).get("supersedes_content_hash")
    if supersedes != st_value:
        return Relation.QUARANTINE, ("supersedes_mismatch",)
    return (Relation.REVISION if version_kind == "revision" else Relation.RESCAN), ()


# ------------------------------------------------------------------- ledger


class Outcome(Enum):
    ACCEPT_NEW = "ACCEPT_NEW"
    DUPLICATE_NOOP = "DUPLICATE_NOOP"
    REVISION_RECORDED = "REVISION_RECORDED"
    RESCAN_RECORDED = "RESCAN_RECORDED"
    QUARANTINE = "QUARANTINE"


@dataclass(frozen=True)
class LedgerDecision:
    outcome: Outcome
    reason_codes: tuple[str, ...] = ()
    natural_key: str | None = None
    document_version_seq: int | None = None
    manifest_digest: str | None = None


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    natural_key TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    basis TEXT NOT NULL,
    version_kind TEXT NOT NULL,
    supersedes_content_hash TEXT,
    document_version_seq INTEGER NOT NULL,
    manifest_digest TEXT NOT NULL,
    manifest_cj1 TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entries_key ON entries(natural_key, document_version_seq);
"""


class IngestLedger:
    """Persistent append-only lineage ledger (sqlite3, stdlib).

    ``register`` is atomic: classification and insert happen in one
    sqlite transaction.  Invalid or quarantined manifests never create
    entries; a duplicate (same identity and same manifest digest, or the
    WF-04 same-key + same-original-file-hash invariant) creates no row.
    """

    def __init__(self, db_path):
        self.db_path = str(db_path)
        # QA-03: concurrent posts/processes on one store contend on the
        # ledger lock; wait patiently instead of failing with locked DB.
        self._conn = sqlite3.connect(self.db_path, timeout=30.0,
                                     isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        with self._conn:
            self._conn.executescript(_SCHEMA_SQL)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "IngestLedger":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]

    def entries(self, natural_key: str | None = None) -> list[dict]:
        query = "SELECT * FROM entries"
        params: tuple = ()
        if natural_key is not None:
            query += " WHERE natural_key = ?"
            params = (natural_key,)
        query += " ORDER BY id"
        return [dict(row) for row in self._conn.execute(query, params)]

    def register(self, manifest: dict) -> LedgerDecision:
        """Register ``manifest``; never raises on bad input.

        Validation or CJ-1 encoding failures become a QUARANTINE
        decision (``schema_violation`` for encoding failures) and
        create no entries.
        """
        natural_key = _natural_key_of(manifest)
        try:
            result = validate_manifest(manifest)
        except Exception:
            return LedgerDecision(
                Outcome.QUARANTINE, (GENERIC_REASON_CODE,), natural_key
            )
        if not result.ok:
            return LedgerDecision(Outcome.QUARANTINE, result.reason_codes, natural_key)
        state = (manifest.get("failure_state") or {}).get("state")
        if state in ("quarantined", "rejected"):
            return LedgerDecision(
                Outcome.QUARANTINE, (f"manifest_{state}",), natural_key
            )

        try:
            digest = manifest_digest(manifest)
            value, basis = _content_hash(manifest)
            version_kind = (manifest.get("idempotency") or {}).get(
                "version_kind", "initial"
            )
            supersedes = (manifest.get("idempotency") or {}).get(
                "supersedes_content_hash"
            )

            # BEGIN IMMEDIATE takes the write lock BEFORE the classify
            # read (QA-03): a deferred tx lets concurrent posters both
            # read "no row" and both insert seq=1 for the same source.
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT * FROM entries WHERE natural_key = ? "
                    "ORDER BY document_version_seq DESC LIMIT 1",
                    (natural_key,),
                ).fetchone()
                stored = json.loads(row["manifest_cj1"]) if row else None
                relation, codes = classify_relation(manifest, stored)
                if relation is Relation.QUARANTINE:
                    self._conn.execute("COMMIT")
                    return LedgerDecision(Outcome.QUARANTINE, codes, natural_key, None, digest)
                if relation is Relation.DUPLICATE:
                    self._conn.execute("COMMIT")
                    return LedgerDecision(
                        Outcome.DUPLICATE_NOOP, (), natural_key,
                        row["document_version_seq"], digest,
                    )
                seq = (row["document_version_seq"] + 1) if row else 1
                self._conn.execute(
                    "INSERT INTO entries (natural_key, content_hash, basis, "
                    "version_kind, supersedes_content_hash, document_version_seq, "
                    "manifest_digest, manifest_cj1) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        natural_key, value, basis, version_kind, supersedes, seq,
                        digest, cj1_encode(manifest).decode("utf-8"),
                    ),
                )
                self._conn.execute("COMMIT")
            except BaseException:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise
        except Exception:
            return LedgerDecision(
                Outcome.QUARANTINE, (GENERIC_REASON_CODE,), natural_key
            )
        outcome = {
            Relation.NEW: Outcome.ACCEPT_NEW,
            Relation.REVISION: Outcome.REVISION_RECORDED,
            Relation.RESCAN: Outcome.RESCAN_RECORDED,
        }[relation]
        return LedgerDecision(outcome, (), natural_key, seq, digest)


# ---------------------------------------------------------------------- CLI


def _load_json_file(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="manifest.py",
        description=(
            "WF-04/WF-07 ingestion-manifest library CLI: validate manifests "
            "against the v1 schema (exit 0 valid / 2 quarantined) and record "
            "idempotency decisions in a persistent sqlite ledger."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_validate = sub.add_parser(
        "validate", help="validate a manifest JSON file (exit 0 valid, 2 quarantined)"
    )
    p_validate.add_argument("file", help="path to a manifest .json file")
    p_register = sub.add_parser(
        "register", help="register a manifest in the ledger and print the decision"
    )
    p_register.add_argument("ledger_db", help="path to the sqlite ledger file")
    p_register.add_argument("manifest", help="path to a manifest .json file")
    args = parser.parse_args(argv)

    if args.command == "validate":
        try:
            obj = _load_json_file(args.file)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"QUARANTINE invalid_json: {exc}")
            return 2
        try:
            result = validate_manifest(obj)
        except Exception as exc:  # never traceback on bad input
            print(f"QUARANTINE {GENERIC_REASON_CODE}: {exc}")
            return 2
        if result.ok:
            print("VALID")
            return 0
        print("QUARANTINED " + ",".join(result.reason_codes))
        for error in result.errors:
            print(f"  {error}", file=sys.stderr)
        return 2

    try:
        obj = _load_json_file(args.manifest)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"QUARANTINE invalid_json: {exc}")
        return 2
    try:
        with IngestLedger(args.ledger_db) as ledger:
            decision = ledger.register(obj if isinstance(obj, dict) else {})
    except Exception as exc:  # never traceback on bad input
        print(f"QUARANTINE reasons={GENERIC_REASON_CODE}: {exc}")
        return 2
    print(
        f"{decision.outcome.value} natural_key={decision.natural_key} "
        f"seq={decision.document_version_seq} "
        f"reasons={','.join(decision.reason_codes) or '-'}"
    )
    return 2 if decision.outcome is Outcome.QUARANTINE else 0


if __name__ == "__main__":
    raise SystemExit(main())
