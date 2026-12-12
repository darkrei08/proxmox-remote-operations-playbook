"""Tests for the PEC organizer (#63 APT pipeline) and local LLM stub.

Synthetic fixtures only (benchmarks/apt-fixtures/pec/). The LLM stub
runs in-process via its handler factory on an ephemeral port; no
weights, no network beyond loopback, no Paperless instance.
"""
import importlib.util
import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PEC = ROOT / "benchmarks" / "apt-fixtures" / "pec"
ORIGINAL = PEC / "original.eml"
ACCETTAZIONE = PEC / "accettazione.eml"
CONSEGNA = PEC / "consegna.eml"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


org = load("pec_organizer", ROOT / "scripts" / "apt" / "pec_organizer.py")
llm = load("local_llm_generate", ROOT / "services" / "local-llm" / "generate.py")


class OrganizerPayloadTest(unittest.TestCase):
    def test_matched_receipts_tags_and_title(self):
        p = org.build_payload(ORIGINAL, [ACCETTAZIONE, CONSEGNA], synthetic=True)
        self.assertTrue(p["title"])
        self.assertEqual(p["document_type"], "PEC")
        self.assertIn("pec", p["tags"])
        self.assertIn("apt-synthetic", p["tags"])
        self.assertIn("accettazione", p["tags"])
        self.assertIn("consegna", p["tags"])
        self.assertIn("pec-correlated", p["tags"])
        self.assertTrue(p["all_matched"])
        self.assertTrue(all(r["state"] == "matched" for r in p["receipts"]))

    def test_no_receipt_no_correlated_tag(self):
        p = org.build_payload(ORIGINAL, [], synthetic=True)
        self.assertNotIn("pec-correlated", p["tags"])
        self.assertFalse(p["all_matched"])
        self.assertEqual(p["receipts"], [])


class LlmStubTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), llm.make_handler("test-key"))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()

    def test_health_and_auth_and_completion(self):
        base = f"http://127.0.0.1:{self.port}"
        with urllib.request.urlopen(base + "/healthz", timeout=10) as r:
            self.assertEqual(r.status, 200)
            self.assertTrue(json.loads(r.read())["stub"])
        req = urllib.request.Request(
            base + "/v1/chat/completions",
            data=json.dumps({"messages": [{"role": "user", "content": "Protocollo sintesi. Seconda frase qui."}]}).encode(),
            headers={"Authorization": "Bearer wrong"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req, timeout=10)
        self.assertEqual(cm.exception.code, 401)
        req = urllib.request.Request(
            base + "/v1/chat/completions",
            data=json.dumps({"messages": [{"role": "user", "content": "Protocollo sintesi. Seconda frase qui."}]}).encode(),
            headers={"Authorization": "Bearer test-key", "Content-Type": "application/json"},
            method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            body = json.loads(r.read())
        self.assertIn("Protocollo sintesi.", body["choices"][0]["message"]["content"])
        self.assertEqual(body["model"], "local-stub-extractive-v1")

    def test_organizer_llm_summary_path(self):
        url = f"http://127.0.0.1:{self.port}"
        p = org.build_payload(ORIGINAL, [ACCETTAZIONE], synthetic=True,
                              llm_url=url, llm_key="test-key")
        self.assertIn("llm_summary", p)
        self.assertTrue(p["llm_summary"])



class ClassifyDocumentTest(unittest.TestCase):
    def test_kinds(self):
        cases = {
            "a.eml": "email", "b.xml": "xml", "c.pdf": "pdf", "d.txt": "text",
            "README.md": "markdown", "e.docx": "word", "f.xlsx": "excel",
            "g.csv": "excel", "h.png": "image", "i.jpg": "image",
        }
        for name, kind in cases.items():
            self.assertEqual(org.classify_document(name)[0], kind, name)

    def test_generic_payload_tags(self):
        p = org.build_generic_payload("pratica.pdf", synthetic=True)
        self.assertEqual(p["kind"], "pdf")
        self.assertIn("apt-synthetic", p["tags"])
        self.assertEqual(p["document_type"], "PDF")


if __name__ == "__main__":
    unittest.main()
