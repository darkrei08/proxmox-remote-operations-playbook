"""Tests for scripts/paperless/manifest.py (WF-04 + WF-07, issue #90).

Stdlib unittest only; runnable directly or via unittest discovery.
Golden digests are re-derived in-test with hashlib from the spec formula,
never copied from implementation output.
"""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "paperless"))

import manifest as m  # noqa: E402

EXAMPLES = REPO_ROOT / "docs/document-intelligence/schemas/examples"
SCRIPT = REPO_ROOT / "scripts/paperless/manifest.py"
HASH_A = "a" * 64
HASH_D = "d" * 64
HASH_E = "e" * 64


def load_example(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def variant(**idempotency_changes):
    """Deep copy of the valid scanned-bundle manifest, updated per kwarg."""
    obj = json.loads(json.dumps(load_example("valid-scanned-bundle.json")))
    obj["idempotency"].update(idempotency_changes)
    return obj


def with_hash(obj, value, **idempotency_changes):
    obj = json.loads(json.dumps(obj))
    obj["content_hash"]["value"] = value
    obj["idempotency"].update(idempotency_changes)
    return obj


class TestSchemaExamples(unittest.TestCase):
    def test_valid_examples_accepted(self):
        for name in ("valid-scanned-bundle.json", "valid-video-source.json"):
            with self.subTest(name=name):
                result = m.validate_manifest(load_example(name))
                self.assertTrue(result.ok, result.errors)
                self.assertEqual(result.reason_codes, ())

    def test_invalid_missing_hash_rejected(self):
        result = m.validate_manifest(load_example("invalid-missing-hash.json"))
        self.assertFalse(result.ok)
        self.assertIn("missing_content_hash", result.reason_codes)

    def test_invalid_unknown_major_rejected(self):
        result = m.validate_manifest(load_example("invalid-unknown-major.json"))
        self.assertFalse(result.ok)
        self.assertIn("unsupported_contract_major", result.reason_codes)

    def test_natural_key_delimiter_quarantines(self):
        # WF-07 section 2: a component containing '|' is natural_key_delimiter.
        obj = load_example("valid-scanned-bundle.json")
        obj["source"]["external_id"] = "bundle|0001"
        obj["idempotency"]["natural_key"] = "personal|scanner-drop|bundle|0001"
        result = m.validate_manifest(obj)
        self.assertFalse(result.ok)
        self.assertIn("natural_key_delimiter", result.reason_codes)

    def test_natural_key_mismatch_quarantines(self):
        obj = load_example("valid-scanned-bundle.json")
        obj["idempotency"]["natural_key"] = "personal|scanner-drop|other"
        result = m.validate_manifest(obj)
        self.assertFalse(result.ok)
        self.assertIn("natural_key_mismatch", result.reason_codes)

    def test_non_object_and_revision_without_supersedes_fail_closed(self):
        self.assertFalse(m.validate_manifest(["nope"]).ok)
        obj = variant(version_kind="revision")  # no supersedes_content_hash
        result = m.validate_manifest(obj)
        self.assertFalse(result.ok)
        self.assertIn("missing_supersedes_content_hash", result.reason_codes)

    def test_integral_float_rejected_invalid_type(self):
        # jsonschema accepts 1048576.0 as integer, but CJ-1 forbids every
        # float: validate must fail closed with invalid_type.
        obj = load_example("valid-scanned-bundle.json")
        obj["source"]["size_bytes"] = 1048576.0
        result = m.validate_manifest(obj)
        self.assertFalse(result.ok)
        self.assertIn("invalid_type", result.reason_codes)

    def test_received_at_invalid_quarantines_and_valid_rfc3339_accepted(self):
        bad = load_example("valid-scanned-bundle.json")
        bad["received_at"] = "not-a-date"
        result = m.validate_manifest(bad)
        self.assertFalse(result.ok)
        self.assertIn("invalid_format", result.reason_codes)
        for good_value in ("2026-12-10T09:00:00Z", "2026-12-10T09:00:00+02:00"):
            good = load_example("valid-scanned-bundle.json")
            good["received_at"] = good_value
            result = m.validate_manifest(good)
            self.assertTrue(result.ok, (good_value, result.errors))

    def test_load_schema_resolves_from_file(self):
        schema = m.load_schema()
        self.assertEqual(schema["$id"], "urn:document-ingestion-contract:1")


class TestNt1(unittest.TestCase):
    def test_leading_bom_dropped_once(self):
        self.assertEqual(m.nt1_normalize("\ufeffhello"), "hello")
        self.assertEqual(m.nt1_normalize("\ufeff\ufeffx")[:1], "\ufeff")

    def test_nfc_normalisation(self):
        self.assertEqual(m.nt1_normalize("cafe\u0301"), "caf\u00e9")

    def test_crlf_and_cr_become_lf(self):
        self.assertEqual(m.nt1_normalize("a\r\nb\rc"), "a\nb\nc")

    def test_nbsp_zs_and_tab_become_space(self):
        self.assertEqual(m.nt1_normalize("a\u00a0b\u2003c\td"), "a b c d")

    def test_c0_and_del_deleted_except_lf_ff(self):
        self.assertEqual(m.nt1_normalize("a\x00b\x07c\x1fd\x7fe"), "abcde")
        self.assertEqual(m.nt1_normalize("a\fb"), "a\fb")  # FF preserved

    def test_page_separator_survives(self):
        joined = "page1\n\n\f\n\npage2"
        self.assertEqual(m.nt1_normalize(joined), joined)

    def test_per_line_space_collapse_and_trim(self):
        self.assertEqual(m.nt1_normalize("  a   b  \n   c  d "), "a b\nc d")

    def test_three_or_more_lf_collapse_to_two_and_boundaries_stripped(self):
        self.assertEqual(m.nt1_normalize("\n\n\na\n\n\n\nb\n\n"), "a\n\nb")

    def test_idempotent(self):
        once = m.nt1_normalize("\ufeff  caf\u00e9 \r\n\r\n\f\r\n x\x00y ")
        self.assertEqual(m.nt1_normalize(once), once)


class TestCj1(unittest.TestCase):
    def test_key_order_invariance(self):
        self.assertEqual(
            m.cj1_encode({"b": 1, "a": 2}), m.cj1_encode({"a": 2, "b": 1})
        )
        self.assertEqual(m.cj1_encode({"b": 1, "a": 2}), b'{"a":2,"b":1}')

    def test_deterministic_nested_and_arrays(self):
        obj = {"z": [1, True, None, {"y": "x"}], "a": -3}
        self.assertEqual(
            m.cj1_encode(obj), b'{"a":-3,"z":[1,true,null,{"y":"x"}]}'
        )

    def test_unicode_raw_utf8_nfc_not_escaped(self):
        encoded = m.cj1_encode({"t": "cafe\u0301"})
        self.assertEqual(encoded, '{"t":"caf\u00e9"}'.encode("utf-8"))
        self.assertNotIn(b"\\u", encoded)

    def test_control_escapes(self):
        self.assertEqual(m.cj1_encode("a\nb\t\"c\\"), b'"a\\nb\\t\\"c\\\\"')

    def test_cj1_nfc_colliding_keys_raise_value_error(self):
        with self.assertRaises(ValueError):
            m.cj1_encode({"caf\u00e9": 1, "cafe\u0301": 2})

    def test_float_forbidden(self):
        with self.assertRaises(ValueError):
            m.cj1_encode({"x": 1.5})
        with self.assertRaises(ValueError):
            m.cj1_encode([0.0])


class TestFramedDigestAndCacheKey(unittest.TestCase):
    def test_framed_digest_golden(self):
        expected = hashlib.sha256(
            b"cache:v1\x00" + b"\x00".join([b"abc", b"123"])
        ).hexdigest()
        self.assertEqual(m.framed_digest("cache:v1", [b"abc", 123]), expected)
        self.assertEqual(m.framed_digest("cache:v1", ["abc", "123"]), expected)

    def test_framed_digest_rejects_bad_label_and_bool_part(self):
        with self.assertRaises(ValueError):
            m.framed_digest("café", [b"x"])
        with self.assertRaises(TypeError):
            m.framed_digest("cache:v1", [True])

    def test_cache_key_golden_rederived_from_spec(self):
        # Independent re-derivation: CJ-1 object (sorted keys, ','/':',
        # ensure_ascii=False) framed as SHA256('cache:v1' || 0x00 || cj1).
        obj = {
            "stage": "ocr",
            "input_value_hex": HASH_A,
            "input_basis": "original_file",
            "tool_name": "tesseract",
            "tool_version": "5.3.0",
            "model_file_sha256_or_null": None,
            "config_fingerprint": HASH_D,
            "contract_major": 1,
        }
        cj1 = json.dumps(
            obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        expected = hashlib.sha256(b"cache:v1\x00" + cj1).hexdigest()
        got = m.cache_key_v1(
            "ocr", HASH_A, "original_file", "tesseract", "5.3.0", None, HASH_D, 1
        )
        self.assertEqual(got, expected)

    def test_cache_key_changes_with_any_component_no_boundary(self):
        base = m.cache_key_v1("ocr", HASH_A, "original_file", "t", "1", None, HASH_D, 1)
        other = m.cache_key_v1("ocr", HASH_A, "original_file", "t", "2", None, HASH_D, 1)
        self.assertNotEqual(base, other)
        self.assertEqual(len(base), 64)


class TestIdentityAndLineage(unittest.TestCase):
    def test_document_identity_validates_hex(self):
        self.assertEqual(m.document_identity(HASH_A), HASH_A)
        with self.assertRaises(ValueError):
            m.document_identity("XYZ")
        with self.assertRaises(ValueError):
            m.document_identity("A" * 64)  # uppercase: stored form is lowercase

    def test_derive_natural_key(self):
        self.assertEqual(
            m.derive_natural_key("personal", "scanner-drop", "b/1"),
            "personal|scanner-drop|b/1",
        )

    def test_classify_relations(self):
        stored = load_example("valid-scanned-bundle.json")
        self.assertEqual(m.classify_relation(stored, None)[0], m.Relation.NEW)
        self.assertEqual(
            m.classify_relation(stored, stored)[0], m.Relation.DUPLICATE
        )
        revision = with_hash(
            stored, HASH_D,
            version_kind="revision", supersedes_content_hash=HASH_A,
        )
        self.assertEqual(
            m.classify_relation(revision, stored)[0], m.Relation.REVISION
        )
        rescan = with_hash(
            stored, HASH_E,
            version_kind="rescan", supersedes_content_hash=HASH_A,
        )
        self.assertEqual(m.classify_relation(rescan, stored)[0], m.Relation.RESCAN)
        ambiguous = with_hash(stored, HASH_D)  # differing hash, no version_kind
        relation, codes = m.classify_relation(ambiguous, stored)
        self.assertEqual(relation, m.Relation.QUARANTINE)
        self.assertIn("ambiguous_changed_version", codes)


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "ledger.sqlite3")
        self.ledger = m.IngestLedger(self.db)

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def test_new_accept_then_duplicate_noop_counts_unchanged(self):
        base = load_example("valid-scanned-bundle.json")
        first = self.ledger.register(base)
        self.assertEqual(first.outcome, m.Outcome.ACCEPT_NEW)
        self.assertEqual(first.document_version_seq, 1)
        self.assertEqual(self.ledger.count(), 1)
        again = self.ledger.register(base)
        self.assertEqual(again.outcome, m.Outcome.DUPLICATE_NOOP)
        self.assertEqual(self.ledger.count(), 1)

    def test_revision_recorded_with_supersedes_link(self):
        base = load_example("valid-scanned-bundle.json")
        self.ledger.register(base)
        revision = with_hash(
            base, HASH_D,
            version_kind="revision", supersedes_content_hash=HASH_A,
        )
        decision = self.ledger.register(revision)
        self.assertEqual(decision.outcome, m.Outcome.REVISION_RECORDED)
        self.assertEqual(decision.document_version_seq, 2)
        entries = self.ledger.entries(base["idempotency"]["natural_key"])
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[1]["supersedes_content_hash"], HASH_A)
        self.assertEqual(entries[1]["version_kind"], "revision")

    def test_rescan_recorded_distinctly(self):
        base = load_example("valid-scanned-bundle.json")
        self.ledger.register(base)
        rescan = with_hash(
            base, HASH_E,
            version_kind="rescan", supersedes_content_hash=HASH_A,
        )
        decision = self.ledger.register(rescan)
        self.assertEqual(decision.outcome, m.Outcome.RESCAN_RECORDED)
        entries = self.ledger.entries()
        self.assertEqual(entries[-1]["version_kind"], "rescan")
        self.assertEqual(entries[-1]["document_version_seq"], 2)

    def test_invalid_manifest_quarantines_with_zero_entries(self):
        decision = self.ledger.register(
            load_example("invalid-missing-hash.json")
        )
        self.assertEqual(decision.outcome, m.Outcome.QUARANTINE)
        self.assertIn("missing_content_hash", decision.reason_codes)
        self.assertEqual(self.ledger.count(), 0)

    def test_integral_float_register_quarantines_no_exception(self):
        obj = load_example("valid-scanned-bundle.json")
        obj["source"]["size_bytes"] = 1048576.0
        decision = self.ledger.register(obj)  # must not raise
        self.assertEqual(decision.outcome, m.Outcome.QUARANTINE)
        self.assertIn("invalid_type", decision.reason_codes)
        self.assertEqual(self.ledger.count(), 0)

    def test_changed_hash_without_version_kind_quarantines(self):
        base = load_example("valid-scanned-bundle.json")
        self.ledger.register(base)
        decision = self.ledger.register(with_hash(base, HASH_D))
        self.assertEqual(decision.outcome, m.Outcome.QUARANTINE)
        self.assertIn("ambiguous_changed_version", decision.reason_codes)
        self.assertEqual(self.ledger.count(), 1)

    def test_persistence_across_reopen(self):
        base = load_example("valid-scanned-bundle.json")
        self.ledger.register(base)
        self.ledger.close()
        reopened = m.IngestLedger(self.db)
        try:
            self.assertEqual(reopened.count(), 1)
            again = reopened.register(base)
            self.assertEqual(again.outcome, m.Outcome.DUPLICATE_NOOP)
            self.assertEqual(reopened.count(), 1)
        finally:
            reopened.close()
        self.ledger = m.IngestLedger(self.db)  # tearDown closes this one


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True, text=True, timeout=60,
        )

    def test_validate_exit_codes_on_all_examples(self):
        expected = {
            "valid-scanned-bundle.json": 0,
            "valid-video-source.json": 0,
            "invalid-missing-hash.json": 2,
            "invalid-unknown-major.json": 2,
        }
        for name, code in expected.items():
            with self.subTest(name=name):
                proc = self.run_cli("validate", str(EXAMPLES / name))
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)

    def test_register_cli_prints_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "ledger.sqlite3")
            good = str(EXAMPLES / "valid-scanned-bundle.json")
            first = self.run_cli("register", db, good)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("ACCEPT_NEW", first.stdout)
            second = self.run_cli("register", db, good)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("DUPLICATE_NOOP", second.stdout)
            bad = self.run_cli(
                "register", db, str(EXAMPLES / "invalid-missing-hash.json")
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("QUARANTINE", bad.stdout)
            self.assertIn("missing_content_hash", bad.stdout)

    def test_cli_integral_float_and_bad_date_quarantine_no_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "ledger.sqlite3")
            float_obj = load_example("valid-scanned-bundle.json")
            float_obj["source"]["size_bytes"] = 1048576.0
            float_file = Path(tmp) / "float.json"
            float_file.write_text(json.dumps(float_obj), encoding="utf-8")
            proc = self.run_cli("register", db, str(float_file))
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertIn("QUARANTINE", proc.stdout)
            self.assertIn("invalid_type", proc.stdout)

            date_obj = load_example("valid-scanned-bundle.json")
            date_obj["received_at"] = "not-a-date"
            date_file = Path(tmp) / "bad-date.json"
            date_file.write_text(json.dumps(date_obj), encoding="utf-8")
            proc = self.run_cli("register", db, str(date_file))
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertIn("QUARANTINE", proc.stdout)
            self.assertIn("invalid_format", proc.stdout)

    def test_help(self):
        proc = self.run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("validate", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
