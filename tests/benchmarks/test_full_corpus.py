"""Determinism/structure tests for the full 240-document corpus generator (#95)."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "benchmarks" / "generate_full_corpus.py"
CLASSES = ["born_digital_pdf", "scanned_pdf", "scanned_png", "text_txt",
           "form_txt", "table_txt", "email_eml", "multilingual_txt"]


def run_cli(args):
    return subprocess.run([sys.executable, *[str(a) for a in args]],
                          cwd=ROOT, capture_output=True, text=True, timeout=600)


def generate_into(tmp: Path) -> Path:
    proc = run_cli([GEN, "--out", tmp / "full", "--manifest", tmp / "full.manifest.json"])
    assert proc.returncode == 0, proc.stderr + proc.stdout
    return tmp / "full.manifest.json"


class FullCorpusTests(unittest.TestCase):
    def test_structure_language_split_variants(self):
        with tempfile.TemporaryDirectory() as td:
            docs = json.loads(generate_into(Path(td)).read_text(encoding="utf-8"))["documents"]
            self.assertEqual(len(docs), 240)
            for cls in CLASSES:
                rows = [d for d in docs if d["class"] == cls]
                self.assertEqual(len(rows), 30, cls)
                langs = [d["language"] for d in rows]
                self.assertEqual(langs.count("it"), 15, cls)
                self.assertEqual(langs.count("en"), 15, cls)
                # language alternates deterministically per index
                self.assertEqual(langs[0], "it", cls)
                self.assertEqual(langs[1], "en", cls)
            self.assertEqual([d["split"] for d in docs],
                             ["dev"] * 180 + ["heldout"] * 60)
            for cls in ("scanned_pdf", "scanned_png"):
                got = [d["variant"] for d in docs if d["class"] == cls]
                self.assertEqual(got, ["clean", "rotated180", "low_contrast"] * 10, cls)

    def test_determinism_manifests_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            blobs = []
            for i in (1, 2):
                tmp = Path(td) / str(i)
                tmp.mkdir()
                blobs.append(generate_into(tmp).read_bytes())
            self.assertEqual(blobs[0], blobs[1])

    def test_born_digital_pdf_has_text_layer_and_valid_xref(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            docs = json.loads(generate_into(tmp).read_text(encoding="utf-8"))["documents"]
            pdfs = [d for d in docs if d["class"] == "born_digital_pdf"]
            self.assertEqual(len(pdfs), 30)
            for doc in pdfs:
                data = (tmp / "full" / doc["path"]).read_bytes()
                self.assertTrue(data.startswith(b"%PDF"), doc["id"])
                self.assertIn(b"/BaseFont /Helvetica", data, doc["id"])
                self.assertIn(b" Tj", data, doc["id"])
                first = doc["expected_text"].splitlines()[0].encode()
                self.assertIn(first, data, doc["id"])
                m = re.search(rb"startxref\n(\d+)\n", data)
                self.assertIsNotNone(m, doc["id"])
                self.assertTrue(data[int(m.group(1)):].startswith(b"xref"), doc["id"])

    def test_email_expected_includes_attachment(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            docs = json.loads(generate_into(tmp).read_text(encoding="utf-8"))["documents"]
            for doc in [d for d in docs if d["class"] == "email_eml"]:
                data = (tmp / "full" / doc["path"]).read_text(encoding="utf-8")
                self.assertIn("attachment.txt", data, doc["id"])
                self.assertIn("attachment fixture", doc["expected_text"], doc["id"])


if __name__ == "__main__":
    unittest.main()
