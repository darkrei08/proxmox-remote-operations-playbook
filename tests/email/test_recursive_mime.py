"""Tests for recursive generic MIME processing (#99, P1-PEC-01).

All fixtures are synthetic and generated in-test (EmailMessage plus
manual raw strings). example.test / example.invalid names only.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from email.message import EmailMessage, Message
from email.mime.message import MIMEMessage
from email.mime.text import MIMEText
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "email" / "recursive_mime.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mime_mod = load_module("recursive_mime", SCRIPT)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_simple() -> bytes:
    msg = EmailMessage()
    msg["From"] = "sender@example.test"
    msg["To"] = "rcpt@example.test"
    msg["Subject"] = "synthetic simple"
    msg.set_content("hello body\n")
    msg.add_attachment(b"attach-data", maintype="text", subtype="plain",
                       filename="note.txt")
    return msg.as_bytes()


def make_mixed(subject, body):
    msg = EmailMessage()
    msg["From"] = "sender@example.test"
    msg["To"] = "rcpt@example.test"
    msg["Subject"] = subject
    msg.set_content(body)
    msg.make_mixed()
    return msg


def make_nested() -> bytes:
    """outer -> rfc822 level1 -> rfc822 level2 -> leaf attachment."""
    level2 = make_mixed("level2", "level2 body\n")
    level2.add_attachment(b"leaf-bytes", maintype="application",
                          subtype="octet-stream", filename="leaf.bin")

    level1 = make_mixed("level1", "level1 body\n")
    level1.attach(MIMEMessage(level2))

    outer = make_mixed("outer", "outer body\n")
    outer.attach(MIMEMessage(level1))
    return outer.as_bytes()


def make_deep(depth):
    """Programmatically nest `depth` rfc822 wrappers around a leaf msg."""
    current = make_mixed("leaf", "leaf body\n")
    current.add_attachment(b"deepest-leaf", maintype="text", subtype="plain",
                           filename="deepest.txt")
    for i in range(depth):
        wrapper = make_mixed(f"wrap{i}", f"wrap{i} body\n")
        wrapper.attach(MIMEMessage(current))
        current = wrapper
    return current.as_bytes()


def make_pure_rfc822_chain(depth):
    """Pure message/rfc822 chain: no multipart wrappers at any level."""
    current = Message()
    current["From"] = "sender@example.test"
    current["To"] = "rcpt@example.test"
    current["Subject"] = "leaf"
    current["Content-Type"] = 'text/plain; charset="utf-8"'
    current.set_payload("deepest leaf body\n")
    for i in range(depth):
        wrapper = Message()
        wrapper["From"] = "sender@example.test"
        wrapper["To"] = "rcpt@example.test"
        wrapper["Subject"] = f"wrap{i}"
        wrapper["Content-Type"] = "message/rfc822"
        wrapper.set_payload([current])
        current = wrapper
    return current.as_bytes()


class RecursiveMimeTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.out = Path(self._td.name) / "out"

    def part_by_filename(self, record, filename):
        for part in record["parts"]:
            if part["filename"] == filename:
                return part
        return None

    # 1. simple ---------------------------------------------------------
    def test_simple_complete_hashes_and_original_copy(self):
        data = make_simple()
        record = mime_mod.process_eml(data, out_dir=self.out)
        self.assertEqual(record["state"], "complete", record["reason_codes"])
        self.assertEqual(record["reason_codes"], [])

        text_part = next(p for p in record["parts"]
                         if p["mime_type"] == "text/plain"
                         and p["filename"] is None)
        self.assertEqual(text_part["sha256"], sha256(b"hello body\n"))
        self.assertEqual(text_part["size_bytes"], len(b"hello body\n"))
        self.assertEqual(text_part["handling"], "text_no_file")

        attach = self.part_by_filename(record, "note.txt")
        self.assertIsNotNone(attach)
        self.assertEqual(attach["sha256"], sha256(b"attach-data"))
        self.assertEqual(attach["size_bytes"], len(b"attach-data"))
        self.assertEqual(attach["disposition"], "attachment")
        # text/plain attachment: hashed over decoded bytes, no parts file
        # (text-part rule; non-text storage is proven by leaf.bin in test 2).
        self.assertEqual(attach["handling"], "text_no_file")
        self.assertFalse(
            (self.out / "parts" / f"{attach['sha256']}.bin").exists())

        root_sha = sha256(data)
        self.assertEqual(record["root"]["sha256"], root_sha)
        self.assertEqual(record["root"]["size_bytes"], len(data))
        original = self.out / "originals" / f"{root_sha}.eml"
        self.assertEqual(original.read_bytes(), data)

        # Record file: canonical bytes hash to the record name.
        record_file = self.out / "records" / f"{record['record_sha256']}.json"
        raw = record_file.read_bytes()
        self.assertEqual(sha256(raw), record["record_sha256"])
        self.assertEqual(json.loads(raw)["record_kind"], "mime-tree")

    # 2. nested rfc822 --------------------------------------------------
    def test_nested_linked_sources_chained(self):
        data = make_nested()
        record = mime_mod.process_eml(data, out_dir=self.out)
        self.assertEqual(record["state"], "complete", record["reason_codes"])

        linked = record["linked_sources"]
        self.assertEqual(len(linked), 2)
        root_sha = sha256(data)
        self.assertEqual(linked[0]["kind"], "linked_source")
        self.assertEqual(linked[0]["parent_sha256"], root_sha)
        self.assertEqual(linked[0]["root_sha256"], root_sha)
        self.assertEqual(linked[1]["parent_sha256"], linked[0]["sha256"])
        self.assertEqual(linked[1]["root_sha256"], root_sha)
        self.assertLess(linked[0]["depth"], linked[1]["depth"])

        for entry in linked:
            path = self.out / "linked" / f"{entry['sha256']}.eml"
            self.assertTrue(path.is_file())
            self.assertEqual(sha256(path.read_bytes()), entry["sha256"])
            self.assertEqual(path.stat().st_size, entry["size_bytes"])

        leaf = self.part_by_filename(record, "leaf.bin")
        self.assertIsNotNone(leaf, record["parts"])
        self.assertEqual(leaf["sha256"], sha256(b"leaf-bytes"))
        self.assertEqual(
            (self.out / "parts" / f"{leaf['sha256']}.bin").read_bytes(),
            b"leaf-bytes")
        self.assertGreaterEqual(leaf["depth"], 3)
        # Parts from every level are present, with extended paths.
        depths = {p["depth"] for p in record["parts"]}
        self.assertGreaterEqual(max(depths), 3)
        self.assertTrue(any(p["path"].count(".") >= 2 for p in record["parts"]))

    # 3. depth limit ----------------------------------------------------
    def test_depth_limit_quarantines_shallow_still_recorded(self):
        data = make_deep(8)
        record = mime_mod.process_eml(data, out_dir=self.out, max_depth=3)
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_depth_exceeded", record["reason_codes"])
        self.assertTrue(record["parts"])
        self.assertTrue(all(p["depth"] <= 3 for p in record["parts"]))
        # The deepest leaf was never reached.
        self.assertIsNone(self.part_by_filename(record, "deepest.txt"))

    # 3b. pure rfc822 chain depth/parts bounds (regression) ------------
    def test_pure_rfc822_chain_depth_limit(self):
        data = make_pure_rfc822_chain(12)
        record = mime_mod.process_eml(data, out_dir=self.out, max_depth=3)
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_depth_exceeded", record["reason_codes"])
        # Only within-budget linked sources are stored.
        self.assertEqual(len(record["linked_sources"]), 3)
        self.assertEqual(
            [entry["depth"] for entry in record["linked_sources"]],
            [1, 2, 3])
        # The leaf was never reached.
        self.assertNotIn(sha256(b"deepest leaf body\n"),
                         {p["sha256"] for p in record["parts"]})
        self.assertFalse(any(p["mime_type"] == "text/plain"
                             for p in record["parts"]))

    def test_pure_rfc822_chain_parts_budget(self):
        data = make_pure_rfc822_chain(12)
        record = mime_mod.process_eml(data, out_dir=self.out / "pure-parts",
                                      max_depth=20, max_parts=2)
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_too_many_parts", record["reason_codes"])
        self.assertEqual(len(record["linked_sources"]), 2)
        self.assertNotIn(sha256(b"deepest leaf body\n"),
                         {p["sha256"] for p in record["parts"]})

    # 4. malformed ------------------------------------------------------
    def test_malformed_broken_base64_and_missing_boundary(self):
        broken_b64 = (
            b"From: a@example.test\r\n"
            b"To: b@example.test\r\n"
            b"Subject: broken\r\n"
            b"MIME-Version: 1.0\r\n"
            b"Content-Type: multipart/mixed; boundary=BB\r\n"
            b"\r\n"
            b"--BB\r\n"
            b"Content-Type: text/plain\r\n"
            b"\r\n"
            b"body\r\n"
            b"--BB\r\n"
            b"Content-Type: application/octet-stream\r\n"
            b"Content-Transfer-Encoding: base64\r\n"
            b"Content-Disposition: attachment; filename=bad.bin\r\n"
            b"\r\n"
            b"!!!not-base64!!!\r\n"
            b"--BB--\r\n"
        )
        record = mime_mod.process_eml(broken_b64, out_dir=self.out / "b64")
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_malformed", record["reason_codes"])
        bad = self.part_by_filename(record, "bad.bin")
        self.assertIsNotNone(bad)
        self.assertTrue(bad["defects"], bad)
        self.assertEqual(bad["handling"], "quarantined")
        self.assertFalse((self.out / "b64" / "parts" / f"{bad['sha256']}.bin").exists())

        wrong_boundary = (
            b"From: a@example.test\r\n"
            b"To: b@example.test\r\n"
            b"Subject: noboundary\r\n"
            b"MIME-Version: 1.0\r\n"
            b"Content-Type: multipart/mixed; boundary=BB\r\n"
            b"\r\n"
            b"--CC\r\n"
            b"Content-Type: text/plain\r\n"
            b"\r\n"
            b"body\r\n"
        )
        record2 = mime_mod.process_eml(wrong_boundary, out_dir=self.out / "nb")
        self.assertEqual(record2["state"], "quarantined")
        self.assertIn("mime_malformed", record2["reason_codes"])
        self.assertTrue(record2["parts"])
        self.assertTrue(any(p["defects"] for p in record2["parts"]))

    # 5. oversized part -------------------------------------------------
    def test_oversized_part_metadata_only(self):
        msg = EmailMessage()
        msg["From"] = "a@example.test"
        msg["Subject"] = "big"
        msg.set_content("small body\n")
        payload = b"x" * 200
        msg.add_attachment(payload, maintype="application",
                           subtype="octet-stream", filename="big.bin")
        record = mime_mod.process_eml(msg.as_bytes(), out_dir=self.out,
                                      max_part_bytes=64)
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_part_too_large", record["reason_codes"])
        big = self.part_by_filename(record, "big.bin")
        self.assertIsNotNone(big)
        self.assertEqual(big["size_bytes"], 200)
        self.assertEqual(big["sha256"], sha256(payload))
        self.assertEqual(big["handling"], "metadata_only")
        self.assertFalse((self.out / "parts" / f"{big['sha256']}.bin").exists())
        self.assertGreaterEqual(record["counts"]["quarantined_parts"], 1)

    # 6. too many parts -------------------------------------------------
    def test_too_many_parts(self):
        msg = make_mixed("many", "many body\n")
        for i in range(12):
            msg.add_attachment(f"part-{i}".encode(), maintype="text",
                               subtype="plain", filename=f"p{i}.txt")
        record = mime_mod.process_eml(msg.as_bytes(), out_dir=self.out,
                                      max_parts=5)
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_too_many_parts", record["reason_codes"])
        self.assertLessEqual(len(record["parts"]), 5)

    # 7. idempotency ----------------------------------------------------
    def test_idempotent_second_run(self):
        data = make_simple()
        first = mime_mod.process_eml(data, out_dir=self.out)
        snapshot1 = {str(p.relative_to(self.out)): p.read_bytes()
                     for p in sorted(self.out.rglob("*")) if p.is_file()}
        second = mime_mod.process_eml(data, out_dir=self.out)
        snapshot2 = {str(p.relative_to(self.out)): p.read_bytes()
                     for p in sorted(self.out.rglob("*")) if p.is_file()}
        self.assertEqual(first["record_sha256"], second["record_sha256"])
        self.assertEqual(snapshot1, snapshot2)

    # 8. no-semantics guard ---------------------------------------------
    def test_no_pec_semantics_in_record(self):
        raw = (
            b"From: gestore@example.invalid\r\n"
            b"To: rcpt@example.invalid\r\n"
            b"Subject: synthetic envelope\r\n"
            b"X-Trasporto: posta-certificata\r\n"
            b"X-Ricevuta: accettazione\r\n"
            b"X-TipoRicevuta: consegna\r\n"
            b"X-DataRicezione: 2026-01-01T00:00:00Z\r\n"
            b"MIME-Version: 1.0\r\n"
            b"Content-Type: multipart/mixed; boundary=BB\r\n"
            b"\r\n"
            b"--BB\r\n"
            b"Content-Type: text/plain; charset=utf-8\r\n"
            b"\r\n"
            b"body\r\n"
            b"--BB\r\n"
            b"Content-Type: application/xml\r\n"
            b"Content-Disposition: attachment; filename=dati.xml\r\n"
            b"\r\n"
            b"<root><tipo>consegna</tipo></root>\r\n"
            b"--BB--\r\n"
        )
        record = mime_mod.process_eml(raw, out_dir=self.out)
        blob = json.dumps(record, sort_keys=True).lower()
        self.assertNotIn("daticert", blob)
        self.assertNotIn("x-trasporto", blob)
        self.assertNotIn("x-ricevuta", blob)

        def all_keys(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    yield key
                    yield from all_keys(value)
            elif isinstance(obj, list):
                for value in obj:
                    yield from all_keys(value)

        banned = {"daticert", "tipo", "intestazione", "trasporto",
                  "ricevuta", "pec", "gestore"}
        self.assertTrue(banned.isdisjoint(
            {k.lower() for k in all_keys(record)}))
        # The XML part is transported opaquely: hashed, never interpreted.
        xml_part = self.part_by_filename(record, "dati.xml")
        self.assertIsNotNone(xml_part)
        self.assertEqual(xml_part["mime_type"], "application/xml")

    # total limit -------------------------------------------------------
    def test_total_limit_stops_and_quarantines(self):
        msg = EmailMessage()
        msg["From"] = "a@example.test"
        msg.set_content("body\n")
        msg.add_attachment(b"y" * 200, maintype="application",
                           subtype="octet-stream", filename="tot.bin")
        record = mime_mod.process_eml(msg.as_bytes(), out_dir=self.out,
                                      max_total_bytes=64)
        self.assertEqual(record["state"], "quarantined")
        self.assertIn("mime_total_too_large", record["reason_codes"])
        part = self.part_by_filename(record, "tot.bin")
        self.assertIsNotNone(part)
        self.assertFalse((self.out / "parts" / f"{part['sha256']}.bin").exists())

    # CLI exit codes ------------------------------------------------------
    def test_cli_exit_codes(self):
        src = Path(self._td.name) / "simple.eml"
        payload = make_simple()
        src.write_bytes(payload)
        ok = subprocess.run(
            [sys.executable, str(SCRIPT), str(src), "--out-dir", str(self.out)],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)

        bad_src = Path(self._td.name) / "big.eml"
        msg = EmailMessage()
        msg["From"] = "a@example.test"
        msg.set_content("body\n")
        msg.add_attachment(b"x" * 200, maintype="application",
                           subtype="octet-stream", filename="big.bin")
        bad_src.write_bytes(msg.as_bytes())
        quar = subprocess.run(
            [sys.executable, str(SCRIPT), str(bad_src),
             "--out-dir", str(self.out / "cli2"), "--max-part-bytes", "64"],
            capture_output=True, text=True)
        self.assertEqual(quar.returncode, 3, quar.stderr)

        missing = subprocess.run(
            [sys.executable, str(SCRIPT), str(Path(self._td.name) / "nope.eml"),
             "--out-dir", str(self.out / "cli3")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stderr)


if __name__ == "__main__":
    unittest.main()
