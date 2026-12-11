"""Determinism/structure tests for the APT synthetic fixtures (#101)."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from email import policy
from email.parser import BytesParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "benchmarks" / "generate_apt_fixtures.py"
FIXTURES = ROOT / "benchmarks" / "apt-fixtures"
NS = {"d": "http://example.invalid/apt-synthetic/daticert/v1",
      "s": "http://example.invalid/apt-synthetic/suap-mda/v1"}


def run_cli(args):
    return subprocess.run([sys.executable, *[str(a) for a in args]],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)


def parse_eml(path: Path):
    return BytesParser(policy=policy.default).parsebytes(path.read_bytes())


def daticert_part(msg):
    for part in msg.walk():
        if part.get_content_type() == "application/xml" and part.get_filename() == "daticert.xml":
            return part
    return None


class AptFixturesTests(unittest.TestCase):
    def test_manifest_hashes_verify_and_check_mode(self):
        manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["fixture_count"], len(manifest["fixtures"]))
        self.assertEqual(len(manifest["fixtures"]), 6)
        self.assertTrue(manifest["synthetic"])
        for entry in manifest["fixtures"]:
            self.assertIs(entry["synthetic"], True)
            data = (FIXTURES / entry["path"]).read_bytes()
            self.assertEqual(len(data), entry["bytes"], entry["fixture_id"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"], entry["fixture_id"])
            self.assertTrue(b"example.invalid" in data or b"SYNTH" in data
                            or b'"synthetic": true' in data, entry["fixture_id"])
        proc = run_cli([GEN, "--check", FIXTURES / "manifest.json"])
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_double_generate_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            blobs = []
            for i in (1, 2):
                out = Path(td) / str(i) / "apt-fixtures"
                proc = run_cli([GEN, "--out", out])
                self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
                blobs.append((out / "manifest.json").read_bytes())
            self.assertEqual(blobs[0], blobs[1])

    def test_xml_well_formed_no_network(self):
        root = ET.parse(FIXTURES / "suap/mda-submission.xml").getroot()
        self.assertEqual(root.tag, f"{{{NS['s']}}}Submission")
        names = [el.text for el in root.iter(f"{{{NS['s']}}}NomeFile")]
        self.assertEqual(names, ["istanza-sintetica.txt", "planimetria-sintetica.txt"])
        for el in root.iter(f"{{{NS['s']}}}Sha256"):
            self.assertEqual(len(el.text), 64)

    def test_pec_correlation_and_daticert(self):
        original = parse_eml(FIXTURES / "pec/original.eml")
        original_id = str(original["Message-ID"]).strip("<>")
        self.assertIsNone(daticert_part(original))
        seen_ids = set()
        for name, tipo in (("accettazione", "accettazione"), ("consegna", "consegna")):
            msg = parse_eml(FIXTURES / f"pec/{name}.eml")
            receipt_id = str(msg["Message-ID"]).strip("<>")
            self.assertNotIn(receipt_id, seen_ids)
            seen_ids.add(receipt_id)
            self.assertNotEqual(receipt_id, original_id)
            self.assertEqual(str(msg["X-Riferimento-Message-ID"]).strip(), original_id)
            self.assertEqual(str(msg["In-Reply-To"]).strip("<>"), original_id)
            self.assertEqual(str(msg["X-TipoRicevuta"]).strip(), tipo)
            part = daticert_part(msg)
            self.assertIsNotNone(part, name)
            cert = ET.fromstring(part.get_payload(decode=True))
            self.assertEqual(cert.tag, f"{{{NS['d']}}}postacert")
            self.assertEqual(cert.get("tipo"), tipo)
            self.assertEqual(cert.findtext("d:intestazione/d:riferimentoMessageId", namespaces=NS),
                             original_id)
            self.assertEqual(cert.findtext("d:intestazione/d:tipoRicevuta", namespaces=NS), tipo)

    def test_scia_and_entities_structure(self):
        scia = json.loads((FIXTURES / "scia/classification-sample.json").read_text(encoding="utf-8"))
        self.assertTrue(scia["synthetic"])
        self.assertTrue(scia["classification_inputs"]["document_type_signals"])
        self.assertEqual(scia["classification_status"], "proposed")
        self.assertTrue(scia["human_verification_required"])
        self.assertEqual(scia["legal_effect"], "none-automatic")

        entities = json.loads((FIXTURES / "entities/sist-cin-cir.json").read_text(encoding="utf-8"))
        kinds = {r["kind"] for r in entities["records"]}
        self.assertEqual(kinds, {"sist_structure", "cin_host", "cir_operator"})
        pair = entities["expected_duplicate_pair"]
        self.assertEqual(pair["record_ids"], ["sist-001", "sist-002"])
        self.assertEqual(pair["relation"], "fuzzy_duplicate_candidate")
        self.assertTrue(pair["requires_human_confirmation"])
        self.assertLess(pair["confidence_synthetic"], pair["confidence_threshold_synthetic"])


if __name__ == "__main__":
    unittest.main()
