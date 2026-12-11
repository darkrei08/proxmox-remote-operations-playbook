"""Tests for P7M/CAdES preservation (#98, P1-SIG-03).

Fixture approach reused from tests/signature/test_verdict_adapter.py:
the synthetic openssl CA/signer Fixture is loaded from that module by
file path, so both suites share exactly one fixture generator.
"""
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRESERVE = ROOT / "scripts" / "signature" / "preserve_p7m.py"
VERDICT_TESTS = ROOT / "tests" / "signature" / "test_verdict_adapter.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


preserve_mod = load_module("preserve_p7m", PRESERVE)
Fixture = load_module("verdict_adapter_test_fixtures", VERDICT_TESTS).Fixture

HAVE_OPENSSL = shutil.which("openssl") is not None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


@unittest.skipUnless(HAVE_OPENSSL, "openssl not on PATH")
class PreserveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.fix = Fixture(cls._td.name)
        cls.ca = cls.fix.dir / "ca.crt"
        cls.attached = cls.fix.dir / "attached.p7m"
        cls.detached = cls.fix.dir / "detached.p7s"
        cls.doc_path = cls.fix.dir / "doc.txt"
        cls.doc = cls.doc_path.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def setUp(self):
        self._out_td = tempfile.TemporaryDirectory()
        self.addCleanup(self._out_td.cleanup)
        self.out = Path(self._out_td.name) / "out"

    def tampered_attached(self):
        """Flip one byte of the embedded payload: ASN.1 stays parseable,
        the message digest no longer matches (openssl still emits the
        tampered content, which preservation must quarantine, not drop)."""
        data = bytearray(self.attached.read_bytes())
        idx = data.find(self.doc.strip())
        self.assertGreater(idx, 0, "embedded payload not found in .p7m")
        data[idx] ^= 0x01
        path = self.fix.dir / "tampered.p7m"
        path.write_bytes(bytes(data))
        return path, bytes(data)

    def test_attached_valid_anchor_preserves_extracts_and_leaves_source(self):
        before_bytes = self.attached.read_bytes()
        before_hash = sha256(before_bytes)
        before_mtime = self.attached.stat().st_mtime_ns

        rec = preserve_mod.preserve(self.attached, out_dir=self.out,
                                    anchors=[self.ca])

        self.assertEqual(rec.outcome, "valid")
        self.assertEqual(rec.wf04_state, "accepted")
        self.assertEqual(rec.reason_codes, [])
        self.assertEqual(rec.source_sha256, before_hash)
        self.assertFalse(rec.reused)
        # Preserved copy is byte-identical to the source.
        self.assertEqual(rec.preserved_path.read_bytes(), before_bytes)
        self.assertEqual(sha256(rec.preserved_path.read_bytes()), before_hash)
        # Payload is the signed content, under derived/ (accepted).
        self.assertEqual(rec.payload_sha256, sha256(self.doc))
        self.assertIsNotNone(rec.derived_path)
        self.assertEqual(rec.derived_path.read_bytes(), self.doc)
        self.assertTrue(str(rec.derived_path).startswith(str(self.out / "derived")))
        # Source untouched: same bytes, same mtime.
        self.assertEqual(self.attached.read_bytes(), before_bytes)
        self.assertEqual(self.attached.stat().st_mtime_ns, before_mtime)
        # Record links the valid verdict.
        record = json.loads(rec.record_path.read_text(encoding="utf-8"))
        self.assertEqual(record["verdict"]["outcome"], "valid")
        self.assertIsNotNone(record["verdict"]["signer_cert_sha256"])
        self.assertIsNotNone(record["verdict"]["signing_time"])

    def test_attached_tampered_quarantined_but_preserved(self):
        path, tampered_bytes = self.tampered_attached()
        rec = preserve_mod.preserve(path, out_dir=self.out, anchors=[self.ca])

        self.assertEqual(rec.outcome, "invalid", rec.record["verdict"])
        self.assertEqual(rec.wf04_state, "quarantined")
        self.assertEqual(rec.reason_codes, ["signature_invalid"])
        # Preservation != acceptance: the tampered source survives verbatim.
        self.assertEqual(rec.preserved_path.read_bytes(), tampered_bytes)
        # Recovered payload is quarantined, not dropped and not accepted.
        self.assertIsNotNone(rec.payload_sha256)
        self.assertIsNotNone(rec.derived_path)
        self.assertIn("derived-quarantined", rec.derived_path.parts)
        expected_payload = bytearray(self.doc)
        expected_payload[0] ^= 0x01
        self.assertEqual(rec.derived_path.read_bytes(), bytes(expected_payload))
        self.assertEqual(rec.payload_sha256, sha256(bytes(expected_payload)))

    def test_detached_correct_original_is_valid(self):
        rec = preserve_mod.preserve(self.detached,
                                    detached_original_path=self.doc_path,
                                    out_dir=self.out, anchors=[self.ca])
        self.assertEqual(rec.outcome, "valid", rec.record["verdict"])
        self.assertEqual(rec.wf04_state, "accepted")
        self.assertEqual(rec.payload_sha256, sha256(self.doc))
        self.assertEqual(rec.derived_path.read_bytes(), self.doc)
        det = rec.record["detached_original"]
        self.assertEqual(det, {"sha256": sha256(self.doc),
                               "size_bytes": len(self.doc)})

    def test_detached_wrong_original_is_invalid_quarantined(self):
        wrong = self.fix.dir / "wrong.txt"
        wrong.write_bytes(b"evil content\n")
        rec = preserve_mod.preserve(self.detached,
                                    detached_original_path=wrong,
                                    out_dir=self.out, anchors=[self.ca])
        self.assertEqual(rec.outcome, "invalid", rec.record["verdict"])
        self.assertEqual(rec.wf04_state, "quarantined")
        self.assertEqual(rec.reason_codes, ["signature_invalid"])
        self.assertEqual(rec.payload_sha256, sha256(b"evil content\n"))
        self.assertIn("derived-quarantined", rec.derived_path.parts)
        self.assertEqual(rec.derived_path.read_bytes(), b"evil content\n")

    def test_detached_without_original_unverifiable_offline_no_payload(self):
        rec = preserve_mod.preserve(self.detached, out_dir=self.out,
                                    anchors=[self.ca])
        self.assertEqual(rec.outcome, "unverifiable-offline",
                         rec.record["verdict"])
        self.assertEqual(rec.wf04_state, "quarantined")
        self.assertEqual(rec.reason_codes, ["signature_unverifiable_offline"])
        self.assertIsNone(rec.derived_path)
        self.assertIsNone(rec.payload_sha256)
        extract = rec.record["transforms"][1]
        self.assertEqual(extract["outputs"], [])
        self.assertEqual(extract["processing_status"], "failed")
        self.assertEqual(rec.preserved_path.read_bytes(),
                         self.detached.read_bytes())

    def test_expired_cert_state_mapping(self):
        if self.fix.expired_p7m is None:
            self.skipTest(f"expired fixture NOT RUN: {self.fix.expired_reason}")
        rec = preserve_mod.preserve(self.fix.expired_p7m, out_dir=self.out,
                                    anchors=[self.ca])
        self.assertEqual(rec.outcome, "expired", rec.record["verdict"])
        self.assertEqual(rec.wf04_state, "quarantined")
        self.assertEqual(rec.reason_codes, ["signature_expired"])
        self.assertTrue(rec.preserved_path.exists())
        if rec.derived_path is not None:
            self.assertIn("derived-quarantined", rec.derived_path.parts)

    def test_revoked_and_check_unavailable_mappings(self):
        rec = preserve_mod.preserve(
            self.attached, out_dir=self.out / "revoked",
            anchors=[self.ca], revoked_serials=[self.fix.signer_serial])
        self.assertEqual((rec.outcome, rec.wf04_state, rec.reason_codes),
                         ("revoked", "quarantined", ["signature_revoked"]))
        self.assertIn("derived-quarantined", rec.derived_path.parts)

        rec = preserve_mod.preserve(
            self.attached, out_dir=self.out / "unreachable",
            anchors=[self.ca], revocation_status="unreachable")
        self.assertEqual((rec.outcome, rec.wf04_state, rec.reason_codes),
                         ("check-unavailable", "quarantined",
                          ["signature_check_unavailable"]))
        self.assertIn("derived-quarantined", rec.derived_path.parts)

    def test_no_anchor_unverifiable_offline_payload_quarantined(self):
        rec = preserve_mod.preserve(self.attached, out_dir=self.out)
        self.assertEqual(rec.outcome, "unverifiable-offline")
        self.assertEqual(rec.reason_codes, ["signature_unverifiable_offline"])
        # Crypto extraction still yields the content, but it stays
        # quarantined: unverifiable is never accepted.
        self.assertEqual(rec.payload_sha256, sha256(self.doc))
        self.assertIn("derived-quarantined", rec.derived_path.parts)

    def test_unsigned_input_accepted_without_payload(self):
        plain = self.fix.dir / "plain.txt"
        plain.write_bytes(b"no signature here\n")
        rec = preserve_mod.preserve(plain, out_dir=self.out)
        self.assertEqual((rec.outcome, rec.wf04_state), ("unsigned", "accepted"))
        self.assertIsNone(rec.derived_path)
        self.assertEqual(rec.preserved_path.read_bytes(), b"no signature here\n")

    def test_idempotency_second_run_reuses_record_and_copy(self):
        first = preserve_mod.preserve(self.attached, out_dir=self.out,
                                      anchors=[self.ca])
        second = preserve_mod.preserve(self.attached, out_dir=self.out,
                                       anchors=[self.ca])
        self.assertFalse(first.reused)
        self.assertTrue(second.reused)
        self.assertTrue(second.preserved_reused)
        self.assertEqual(second.record_sha256, first.record_sha256)
        self.assertEqual(second.record_path, first.record_path)
        self.assertEqual(second.record, first.record)
        preserved = list((self.out / "preserved").glob("*"))
        prov = list((self.out / "provenance").glob("*.json"))
        derived = (list((self.out / "derived").glob("*"))
                   + list((self.out / "derived-quarantined").glob("*")))
        self.assertEqual(len(preserved), 1)
        self.assertEqual(len(prov), 1)
        self.assertEqual(len(derived), 1)

    def test_provenance_record_shape_and_hash_recomputation(self):
        rec = preserve_mod.preserve(self.attached, out_dir=self.out,
                                    anchors=[self.ca])
        raw = rec.record_path.read_bytes()
        record = json.loads(raw.decode("utf-8"))

        self.assertEqual(record["record_kind"], "signature-preservation")
        self.assertEqual(record["source"]["kind"], "original_file")
        self.assertEqual(record["source"]["sha256"],
                         sha256(self.attached.read_bytes()))
        self.assertEqual(record["source"]["size_bytes"],
                         len(self.attached.read_bytes()))
        self.assertEqual(record["source"]["filename"], "attached.p7m")
        self.assertIsNone(record["detached_original"])
        for key in ("outcome", "wf04_state", "reason_codes", "backend",
                    "signer_cert_sha256", "signing_time"):
            self.assertIn(key, record["verdict"])
        steps = [t["step_id"] for t in record["transforms"]]
        self.assertEqual(steps, ["preserve-copy", "extract-payload"])
        for t in record["transforms"]:
            self.assertEqual(t["tool"]["name"], "preserve_p7m")
            self.assertIn(t["processing_status"], ("complete", "failed"))
        self.assertIn(record["source"]["sha256"], record["parents"])
        self.assertEqual(record["preserved_path"],
                         f"preserved/{record['source']['sha256']}.p7m")
        self.assertTrue(record["created_at"])
        # Integrity: file bytes are the canonical JSON of the record and
        # their SHA-256 is both the filename and the returned record hash.
        self.assertEqual(raw, canonical_bytes(record))
        self.assertEqual(sha256(raw), rec.record_sha256)
        self.assertEqual(rec.record_path.name, f"{rec.record_sha256}.json")


@unittest.skipUnless(HAVE_OPENSSL, "openssl not on PATH")
class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.fix = Fixture(cls._td.name)
        cls.ca = cls.fix.dir / "ca.crt"
        cls.attached = cls.fix.dir / "attached.p7m"

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(PRESERVE), *[str(a) for a in args]],
                              capture_output=True, text=True, timeout=300)

    def test_cli_accepted_exit_0(self):
        with tempfile.TemporaryDirectory() as td:
            proc = self.run_cli(self.attached, "--out", Path(td) / "o",
                                "--anchors", self.ca)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["verdict"]["outcome"], "valid")
            self.assertIn("record_sha256", payload)

    def test_cli_quarantined_exit_3(self):
        with tempfile.TemporaryDirectory() as td:
            proc = self.run_cli(self.attached, "--out", Path(td) / "o")
            self.assertEqual(proc.returncode, 3, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["verdict"]["outcome"],
                             "unverifiable-offline")

    def test_cli_missing_input_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            proc = self.run_cli(Path(td) / "missing.p7m", "--out", Path(td) / "o")
            self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
