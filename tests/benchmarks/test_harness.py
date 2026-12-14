"""Tests for the scanned-fixture generator and OCR harness (#88).

Clean-variant CER threshold: measured 2026-12-10 with tesseract 5.5.0
direct CLI on the generated clean PNGs (mean CER it=0.03003, en=0.02077,
one document per language). CLEAN_CER_MAX = 0.20 is a deliberately lenient
bound (~6x the measured values) so legit tesseract/font-version drift
does not flake the smoke test while a broken renderer still fails it.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "benchmarks" / "generate_scanned.py"
HARNESS = ROOT / "benchmarks" / "run_benchmark.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run_benchmark = load_module("run_benchmark", HARNESS)
generate_scanned = load_module("generate_scanned", GEN)

CLEAN_CER_MAX = 0.20  # measured: it 0.03003, en 0.02077 (tesseract 5.5.0)


def run_cli(args):
    return subprocess.run([sys.executable, *[str(a) for a in args]],
                          cwd=ROOT, capture_output=True, text=True, timeout=300)


def generate_into(tmp: Path) -> Path:
    out = tmp / "scanned"
    manifest = tmp / "scanned.manifest.json"
    proc = run_cli([GEN, "--out", out, "--manifest", manifest])
    assert proc.returncode == 0, proc.stderr
    return manifest


class GeneratorTests(unittest.TestCase):
    def test_determinism_manifests_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            manifests = []
            fixtures = []
            for i in (1, 2):
                tmp = Path(td) / str(i)
                tmp.mkdir()
                manifest = generate_into(tmp)
                manifests.append(manifest.read_bytes())
                docs = json.loads(manifest.read_text(encoding="utf-8"))["documents"]
                fixtures.append({d["path"]: (tmp / "scanned" / d["path"]).read_bytes()
                                 for d in docs})
            self.assertEqual(manifests[0], manifests[1])
            self.assertEqual(fixtures[0], fixtures[1])

    def test_pdf_sanity_no_text_leak(self):
        with tempfile.TemporaryDirectory() as td:
            manifest = generate_into(Path(td))
            docs = json.loads(manifest.read_text(encoding="utf-8"))["documents"]
            pdfs = [d for d in docs if d["format"] == "pdf"]
            self.assertEqual(len(pdfs), 6)
            for doc in pdfs:
                data = (Path(td) / "scanned" / doc["path"]).read_bytes()
                self.assertTrue(data.startswith(b"%PDF"), doc["id"])
                self.assertIn(b"/Subtype /Image", data, doc["id"])
                for line in doc["expected_text"].splitlines():
                    self.assertNotIn(line.encode("utf-8"), data, doc["id"])
                for word in doc["expected_text"].split():
                    if len(word) >= 5:
                        self.assertNotIn(word.encode("utf-8"), data,
                                         f"{doc['id']}: {word}")

    def test_rotated90_swaps_dimensions(self):
        raster = generate_scanned.render("ab")
        rotated = generate_scanned.rotate90(raster)
        self.assertEqual(len(rotated), len(raster[0]))
        self.assertEqual(len(rotated[0]), len(raster))


class MetricTests(unittest.TestCase):
    def test_cer_known_pairs(self):
        self.assertEqual(run_benchmark.cer("abc def", "abc def"), 0.0)
        self.assertAlmostEqual(run_benchmark.cer("abc", "adc"), 1 / 3)
        self.assertEqual(run_benchmark.cer("", ""), 0.0)
        self.assertEqual(run_benchmark.cer("", "x"), 1.0)

    def test_wer_known_pairs(self):
        self.assertEqual(run_benchmark.wer("a b c", "a b c"), 0.0)
        self.assertAlmostEqual(run_benchmark.wer("a b c", "a x c"), 1 / 3)
        self.assertEqual(run_benchmark.wer("", ""), 0.0)
        self.assertEqual(run_benchmark.wer("", "x"), 1.0)

    def test_whitespace_normalization(self):
        self.assertEqual(run_benchmark.cer("a  b\n", " a b "), 0.0)


class SplitTests(unittest.TestCase):
    ENTRIES = [{"id": "d1", "split": "dev"}, {"id": "d2", "split": "dev"},
               {"id": "h1", "split": "heldout"}]

    def test_default_refused_on_split_manifest(self):
        with self.assertRaises(ValueError):
            run_benchmark.select_split(self.ENTRIES, None)

    def test_dev_never_includes_heldout(self):
        got = run_benchmark.select_split(self.ENTRIES, "dev")
        self.assertEqual([e["id"] for e in got], ["d1", "d2"])
        got = run_benchmark.select_split(self.ENTRIES, "heldout")
        self.assertEqual([e["id"] for e in got], ["h1"])
        self.assertEqual(len(run_benchmark.select_split(self.ENTRIES, "all")), 3)

    def test_unsplit_manifest_default_ok_explicit_rejected(self):
        entries = [{"id": "s1"}]
        self.assertEqual(run_benchmark.select_split(entries, None), entries)
        with self.assertRaises(ValueError):
            run_benchmark.select_split(entries, "dev")

    def test_percentile_nearest_rank(self):
        self.assertEqual(run_benchmark.percentile([1, 2, 3, 4], 50), 2)
        self.assertEqual(run_benchmark.percentile([1, 2, 3, 4], 95), 4)
        self.assertIsNone(run_benchmark.percentile([], 50))

    def test_cli_default_refusal_and_dev_filter(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            root = tmp / "corpus"
            root.mkdir()
            docs = []
            for doc_id, split in (("d1", "dev"), ("h1", "heldout")):
                (root / f"{doc_id}.txt").write_text("x\n", encoding="utf-8")
                docs.append({"id": doc_id, "path": f"{doc_id}.txt",
                             "class": "text_txt", "language": "it",
                             "format": "txt", "split": split, "sha256": "0",
                             "bytes": 2, "expected_text": "x"})
            manifest = tmp / "m.manifest.json"
            manifest.write_text(json.dumps({"documents": docs}), encoding="utf-8")
            report = tmp / "r.json"
            refused = run_cli([HARNESS, "--manifest", manifest,
                               "--corpus-root", root, "--out", report])
            self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
            self.assertIn("--split", refused.stderr)
            dev = run_cli([HARNESS, "--manifest", manifest, "--corpus-root", root,
                           "--split", "dev", "--out", report])
            self.assertEqual(dev.returncode, 0, dev.stderr + dev.stdout)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual([r["id"] for r in data["documents"]], ["d1"])
            self.assertEqual(data["split"], "dev")


class ConfidenceParserTests(unittest.TestCase):
    def test_parse_tsv_confidence(self):
        header = "\t".join(["level", "page_num", "block_num", "par_num",
                             "line_num", "word_num", "left", "top", "width",
                             "height", "conf", "text"])
        def w(page, conf, text):
            return "\t".join(["5", str(page), "1", "1", "1", "1",
                                "0", "0", "10", "10", str(conf), text])
        rows = [w(1, 90.0, "alpha"), w(1, 50.0, "beta"),
                w(1, -1, "gamma"), w(2, 80.0, "delta")]
        conf = run_benchmark.parse_tsv_confidence(chr(10).join([header, *rows]))
        self.assertEqual(conf["words"], 3)
        self.assertAlmostEqual(conf["mean_confidence"], 220.0 / 3, places=3)
        self.assertEqual(conf["min_confidence"], 50.0)
        self.assertEqual(conf["pages"], [
            {"page": 1, "words": 2, "mean_confidence": 70.0},
            {"page": 2, "words": 1, "mean_confidence": 80.0},
        ])
        self.assertIsNone(run_benchmark.parse_tsv_confidence(header))
        self.assertIsNone(run_benchmark.parse_tsv_confidence(""))


@unittest.skipUnless(shutil.which("tesseract"), "tesseract not on PATH")
class HarnessSmokeTests(unittest.TestCase):
    def test_harness_on_generated_png_fixtures(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = generate_into(tmp)
            report = tmp / "report.json"
            proc = run_cli([HARNESS, "--manifest", manifest,
                            "--corpus-root", tmp / "scanned", "--out", report])
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["figure_class"], "measured-direct-cli")
            self.assertEqual(len(data["documents"]), 8)
            png_rows = [r for r in data["documents"] if r["format"] == "png"]
            self.assertEqual(len(png_rows), 2)
            for row in png_rows:
                self.assertEqual(row["status"], "measured", row["id"])
                self.assertLess(row["cer"], CLEAN_CER_MAX,
                                f"{row['id']} CER={row['cer']}")
                conf = row.get("confidence") or {}
                self.assertGreater(conf.get("words", 0), 0, row["id"])
                self.assertTrue(0 <= conf["mean_confidence"] <= 100,
                                f"{row['id']} conf={conf}")
                self.assertEqual(len(conf["pages"]), 1, row["id"])


if __name__ == "__main__":
    unittest.main()
