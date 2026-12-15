"""Tests for the PEC organizer (#63 APT pipeline) and local LLM stub.

Synthetic fixtures only (benchmarks/apt-fixtures/pec/). The LLM stub
runs in-process via its handler factory on an ephemeral port; no
weights, no network beyond loopback, no Paperless instance.
"""
import importlib.util
import json
import pathlib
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



class AutoPatchStubTest(unittest.TestCase):
    """post_attachments against an in-process Paperless stub API.

    Proves the autopatch wiring without a live stack: tags/corr/dt
    get-or-create, upload, poll-find, PATCH by IDs. The stub records
    calls; no network beyond loopback.
    """

    def _make_stub(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        calls = {"patch": [], "post_doc": 0, "created": {}, "uploads": []}
        state = {"docs": [], "task_docs": {}}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, payload, status=200):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _read(self):
                n = int(self.headers.get("Content-Length", "0") or 0)
                return self.rfile.read(n) if n else b""

            def do_GET(self):
                if self.path.startswith("/api/tasks/"):
                    from urllib.parse import parse_qs, urlparse
                    tid = parse_qs(urlparse(self.path).query).get("task_id", [""])[0]
                    doc_id = state["task_docs"].get(tid)
                    if doc_id is None:
                        self._send({"count": 0, "results": []})
                    else:
                        self._send({"count": 1, "results": [{
                            "task_id": tid, "status": "success",
                            "result_data": {"document_id": doc_id},
                            "related_document_ids": [doc_id]}]})
                elif self.path.startswith("/api/documents/"):
                    self._send({"count": len(state["docs"]), "results": state["docs"]})
                elif self.path.startswith(("/api/tags/", "/api/correspondents/", "/api/document_types/")):
                    ep = self.path.split("/")[2]
                    items = list(calls["created"].get(ep, {}).values())
                    self._send({"count": len(items), "results": items})
                else:
                    self._send({"count": 0, "results": []})

            def do_POST(self):
                raw = self._read()
                if self.path.startswith("/api/documents/post_document/"):
                    calls["post_doc"] += 1
                    calls["uploads"].append(raw)
                    # consumer instant in stub: each upload appends a doc
                    # whose original_file_name is parsed from multipart
                    import re
                    m = re.search(rb'filename="([^"]+)"', raw)
                    fn = m.group(1).decode() if m else "doc.md"
                    doc_id = 7 + len(state["docs"])
                    state["docs"].append({"id": doc_id, "title": "doc",
                                            "original_file_name": fn})
                    tid = f"task-uuid-{calls['post_doc']}"
                    state["task_docs"][tid] = doc_id
                    self._send(tid)
                elif self.path.startswith(("/api/tags/", "/api/correspondents/", "/api/document_types/")):
                    ep = self.path.split("/")[2]
                    body = json.loads(raw.decode() or "{}")
                    store = calls["created"].setdefault(ep, {})
                    nid = len(store) + 1
                    store[body.get("name")] = {"id": nid, "name": body.get("name")}
                    self._send({"id": nid, "name": body.get("name")}, status=201)
                else:
                    self._send({}, status=404)

            def do_PATCH(self):
                raw = self._read()
                calls["patch"].append(json.loads(raw.decode() or "{}"))
                self._send({"id": 7})

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv, calls

    def test_autopatch_wires_ids(self):
        import os, tempfile
        srv, calls = self._make_stub()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "5"
        try:
            with tempfile.TemporaryDirectory() as td:
                f = pathlib.Path(td) / "doc.md"
                f.write_text("# Titolo prova\n\nCorpo sintetico.\n")
                payload = org.build_generic_payload(str(f), synthetic=True)
                out = org.post_attachments(base, "tok", str(f), payload)
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old
            srv.shutdown()
        self.assertEqual(out["metadata_patch"][0]["state"], "patched")
        self.assertEqual(out["metadata_patch"][0]["document_id"], 7)
        self.assertEqual(len(calls["patch"]), 1)
        self.assertEqual(calls["patch"][0]["title"], payload["title"])
        self.assertTrue(calls["patch"][0]["tags"])


FATTURAPA_XML = """<?xml version="1.0" encoding="UTF-8"?>
<FatturaElettronica><FatturaElettronicaHeader>
<DatiTrasmissione><IdTrasmittente><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdTrasmittente><ProgressivoInvio>00001</ProgressivoInvio><FormatoTrasmissione>FPR12</FormatoTrasmissione><CodiceDestinatario>XXXXXXX</CodiceDestinatario></DatiTrasmissione>
<CedentePrestatore><DatiAnagrafici><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdFiscaleIVA><CodiceFiscale>01234567890</CodiceFiscale><Anagrafica><Denominazione>ACME Synthetic SRL</Denominazione></Anagrafica><RegimeFiscale>RF01</RegimeFiscale></DatiAnagrafici></CedentePrestatore>
<CessionarioCommittente><DatiAnagrafici><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>09876543210</IdCodice></IdFiscaleIVA><CodiceFiscale>09876543210</CodiceFiscale><Anagrafica><Denominazione>Cliente Synthetic SPA</Denominazione></Anagrafica></DatiAnagrafici></CessionarioCommittente>
</FatturaElettronicaHeader>
<FatturaElettronicaBody><DatiGenerali>
<DatiGeneraliDocumento><TipoDocumento>TD01</TipoDocumento><Divisa>EUR</Divisa><Numero>00001</Numero><Data>2026-12-01</Data>
<TotaleDocumento>122.00</TotaleDocumento><Causale>Vendita synthetic</Causale>
</DatiGeneraliDocumento></DatiGenerali>
</FatturaElettronicaBody></FatturaElettronica>
"""


class XmlFirstTest(unittest.TestCase):
    def _write_xml(self, td, name="IT01234567890_00001.xml", text=FATTURAPA_XML):
        f = pathlib.Path(td) / name
        f.write_text(text, encoding="utf-8")
        return f

    def test_extract_fatturapa_fields(self):
        fields = org.extract_xml_fields(FATTURAPA_XML.encode())
        self.assertEqual(fields["numero"], "00001")
        self.assertEqual(fields["data"], "2026-12-01")
        self.assertEqual(fields["totale_documento"], "122.00")
        self.assertEqual(fields["causale"], "Vendita synthetic")
        self.assertNotIn("descrizione", fields)
        self.assertEqual(fields["cedente"], "ACME Synthetic SRL")
        self.assertEqual(fields["cessionario"], "Cliente Synthetic SPA")
        self.assertEqual(fields["root"], "FatturaElettronica")
        self.assertEqual(fields["tipo_documento"], "TD01")
        self.assertEqual(fields["regime_fiscale"], "RF01")
        self.assertEqual(fields["divisa"], "EUR")
        self.assertEqual(fields["cedente_id_paese"], "IT")
        self.assertEqual(fields["cedente_id_codice"], "01234567890")
        self.assertEqual(fields["cedente_codice_fiscale"], "01234567890")
        self.assertEqual(fields["cessionario_id_paese"], "IT")
        self.assertEqual(fields["cessionario_id_codice"], "09876543210")
        self.assertEqual(fields["cessionario_codice_fiscale"], "09876543210")
        self.assertNotIn("bodies", fields)

    def test_individual_nome_cognome_fallback(self):
        xml = ("<FatturaElettronica><FatturaElettronicaHeader>"
               "<CedentePrestatore><DatiAnagrafici><Anagrafica>"
               "<Nome> Mario </Nome><Cognome> Rossi </Cognome></Anagrafica>"
               "</DatiAnagrafici></CedentePrestatore></FatturaElettronicaHeader>"
               "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
               "<Numero>00002</Numero><Data>2026-01-03</Data>"
               "</DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody>"
               "</FatturaElettronica>")
        fields = org.extract_xml_fields(xml.encode())
        self.assertEqual(fields["cedente"], "Mario Rossi")
        self.assertNotIn("cessionario", fields)

    def test_body_cedente_decoy_does_not_override_header(self):
        xml = ("<FatturaElettronica><FatturaElettronicaHeader>"
               "<CedentePrestatore><DatiAnagrafici><Anagrafica>"
               "<Denominazione>HEADER SRL</Denominazione></Anagrafica>"
               "</DatiAnagrafici></CedentePrestatore></FatturaElettronicaHeader>"
               "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
               "<Numero>00003</Numero><Data>2026-01-04</Data>"
               "</DatiGeneraliDocumento></DatiGenerali>"
               "<CedentePrestatore><DatiAnagrafici><Anagrafica>"
               "<Denominazione>BODY DECOY</Denominazione></Anagrafica>"
               "</DatiAnagrafici></CedentePrestatore>"
               "</FatturaElettronicaBody></FatturaElettronica>")
        fields = org.extract_xml_fields(xml.encode())
        self.assertEqual(fields["cedente"], "HEADER SRL")

    def test_multi_body_count_and_first_body_fields(self):
        import tempfile
        xml = ("<FatturaElettronica><FatturaElettronicaBody><DatiGenerali>"
               "<DatiGeneraliDocumento><Numero>FIRST</Numero>"
               "<Data>2026-01-01</Data><TotaleDocumento>10.00</TotaleDocumento>"
               "</DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody>"
               "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
               "<Numero>SECOND</Numero><Data>2026-01-02</Data>"
               "<TotaleDocumento>20.00</TotaleDocumento>"
               "</DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody>"
               "</FatturaElettronica>")
        fields = org.extract_xml_fields(xml.encode())
        self.assertEqual(fields["bodies"], 2)
        self.assertEqual(fields["numero"], "FIRST")
        self.assertEqual(fields["totale_documento"], "10.00")
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "multi.xml"
            f.write_text(xml)
            self.assertIn("bodies: 2", org.xml_first_info(str(f))["derivative_text"])

    def test_decoy_and_empty_first_do_not_shadow_anchored_fields(self):
        xml = ("<FatturaElettronica><Note><Numero>999</Numero>"
               "<CedentePrestatore><DatiAnagrafici><Anagrafica><Denominazione>DECOY</Denominazione></Anagrafica>"
               "</DatiAnagrafici></CedentePrestatore></Note>"
               "<FatturaElettronicaHeader><CedentePrestatore><DatiAnagrafici><Anagrafica>"
               "<Denominazione>REAL SRL</Denominazione></Anagrafica>"
               "</DatiAnagrafici></CedentePrestatore></FatturaElettronicaHeader>"
               "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
               "<Numero/><Numero>00042</Numero><Data>2026-01-02</Data>"
               "</DatiGeneraliDocumento></DatiGenerali>"
               "<CedentePrestatore><DatiAnagrafici><Anagrafica><Denominazione>BODY DECOY</Denominazione></Anagrafica>"
               "</DatiAnagrafici></CedentePrestatore></FatturaElettronicaBody></FatturaElettronica>")
        fields = org.extract_xml_fields(xml.encode())
        self.assertEqual(fields["numero"], "00042")
        self.assertEqual(fields["cedente"], "REAL SRL")

    def test_simplified_flat_and_title(self):
        import tempfile
        # FIN-05: simplified shape per VFSM10 1.0.2 (direct parties).
        xml = ("<FatturaElettronicaSemplificata versione=\"FSM10\">"
               "<FatturaElettronicaHeader>"
               "<CedentePrestatore><IdFiscaleIVA><IdPaese>IT</IdPaese>"
               "<IdCodice>01234567890</IdCodice></IdFiscaleIVA>"
               "<CodiceFiscale>01234567890</CodiceFiscale>"
               "<Denominazione>ACME Simplified SRL</Denominazione>"
               "<RegimeFiscale>RF19</RegimeFiscale></CedentePrestatore>"
               "<CessionarioCommittente><IdentificativiFiscali>"
               "<IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>09876543210</IdCodice></IdFiscaleIVA>"
               "</IdentificativiFiscali><AltriDatiIdentificativi>"
               "<Denominazione>Cliente Simplified SPA</Denominazione>"
               "</AltriDatiIdentificativi></CessionarioCommittente>"
               "</FatturaElettronicaHeader>"
               "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
               "<TipoDocumento>TD07</TipoDocumento><Divisa>EUR</Divisa>"
               "<Data>2026-12-01</Data><Numero>00007</Numero>"
               "</DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody>"
               "</FatturaElettronicaSemplificata>")
        fields = org.extract_xml_fields(xml.encode())
        self.assertEqual(fields, {
            "root": "FatturaElettronicaSemplificata", "numero": "00007",
            "data": "2026-12-01", "tipo_documento": "TD07", "divisa": "EUR",
            "regime_fiscale": "RF19", "cedente_id_paese": "IT",
            "cedente_id_codice": "01234567890",
            "cedente_codice_fiscale": "01234567890",
            "cessionario_id_paese": "IT", "cessionario_id_codice": "09876543210",
            "cedente": "ACME Simplified SRL",
            "cessionario": "Cliente Simplified SPA"})
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "simpl.xml"
            f.write_text(xml)
            info = org.xml_first_info(str(f))
            self.assertEqual(info["invoice"]["bodies"][0]["document"]["numero"], "00007")
            self.assertIn("bodies_structured: 1", info["derivative_text"])
            self.assertEqual(org.build_xml_payload(str(f), info=info)["title"],
                             "Fattura 00007 del 2026-12-01")

    def test_generic_root_yields_no_fattura_fields_or_title(self):
        import tempfile
        xml = "<Recipe><Numero>5</Numero><Data>2026-01-01</Data></Recipe>"
        self.assertEqual(org.extract_xml_fields(xml.encode()), {"root": "Recipe"})
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "recipe.xml"
            f.write_text(xml)
            self.assertEqual(org.build_xml_payload(str(f))["title"], "recipe")

    def test_fields_sanitized_no_forged_lines_and_bounded(self):
        xml = ("<FatturaElettronica><FatturaElettronicaBody><DatiGenerali>"
               "<DatiGeneraliDocumento><Numero>1\nsha256: FORGED</Numero>"
               "<Data>2026-01-01</Data><Causale>" + "A" * 5000 +
               "</Causale></DatiGeneraliDocumento></DatiGenerali>"
               "</FatturaElettronicaBody></FatturaElettronica>")
        fields = org.extract_xml_fields(xml.encode())
        self.assertNotIn("\n", fields["numero"])
        self.assertEqual(len(fields["causale"]), 500)

    def test_oversize_and_doctype_recorded_as_errors(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            big = pathlib.Path(td) / "big.xml"
            big.write_text("<r>" + "A" * (org.XML_MAX_BYTES + 1) + "</r>")
            self.assertIn("xml_too_large", org.xml_first_info(str(big))["fields"]["error"])
            xxe = pathlib.Path(td) / "xxe.xml"
            xxe.write_text('<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r/>')
            self.assertIn("doctype", org.xml_first_info(str(xxe))["fields"]["error"])

    def test_find_document_excludes_baseline_ids(self):
        docs = [{"id": 99, "original_file_name": "f.txt", "title": "Fattura 1 del 2026-01-01"},
                {"id": 100, "original_file_name": "f.txt", "title": "Fattura 1 del 2026-01-01"}]
        orig = org._api
        org._api = lambda *a, **k: {"results": docs}
        try:
            found = org._find_document("b", "t", original_filename="f.txt",
                                       timeout_s=0, filename_only=True,
                                       exclude_ids=frozenset({99}))
        finally:
            org._api = orig
        self.assertEqual(found["id"], 100)

    def test_info_derivative_deterministic_and_preserving(self):
        import hashlib, tempfile
        with tempfile.TemporaryDirectory() as td:
            f = self._write_xml(td)
            first = org.xml_first_info(str(f))
            second = org.xml_first_info(str(f))
            self.assertEqual(first["sha256"],
                             hashlib.sha256(FATTURAPA_XML.encode()).hexdigest())
            self.assertEqual(first["derivative_bytes"], second["derivative_bytes"])
            self.assertEqual(first["derivative_filename"], "IT01234567890_00001.pdf")
            self.assertEqual(first["derivative_mime"], "application/pdf")
            self.assertTrue(first["derivative_bytes"].startswith(b"%PDF-1.4"))
            self.assertTrue(first["derivative_bytes"].rstrip().endswith(b"%%EOF"))
            text = first["derivative_text"]
            self.assertIn("numero: 00001", text)
            self.assertIn("totale_documento: 122.00", text)

    def test_build_xml_payload_title_and_tags(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            f = self._write_xml(td)
            p = org.build_xml_payload(str(f), synthetic=True)
            self.assertEqual(p["title"], "Fattura 00001 del 2026-12-01")
            self.assertIn("xml-first", p["tags"])
            self.assertIn("xml", p["tags"])
            self.assertEqual(p["document_type"], "XML")
            self.assertEqual(p["xml_first"]["fields"]["cedente"],
                             "ACME Synthetic SRL")

    def test_garbage_p7m_records_error_derivative(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "fattura.p7m"
            f.write_bytes(b"not a cms blob")
            info = org.xml_first_info(str(f))
            self.assertIn("error", info["fields"])
            self.assertIn("error:", info["derivative_text"])
            self.assertIn("UNVERIFIED", info["signature"])
            self.assertIn("signature: UNVERIFIED", info["derivative_text"])
            payload = org.build_xml_payload(str(f), info=info)
            self.assertTrue(payload["xml_first"]["signature_unverified"])
            self.assertNotIn("\n", info["fields"]["error"])

    def test_render_pdf_derivative_deterministic_and_escaped(self):
        text = "numero: 00001 (draft)\\path\n" + "x " * 80 + "\n"
        first = org.render_pdf_derivative(text)
        second = org.render_pdf_derivative(text)
        self.assertEqual(first, second)
        self.assertTrue(first.startswith(b"%PDF-1.4"))
        self.assertIn(b"numero: 00001 \\(draft\\)", first)
        self.assertNotIn(b"CreationDate", first)
        self.assertNotIn(b"/ID", first)

    def test_invalid_xml_records_error(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            f = self._write_xml(td, name="broken.xml", text="<not-closed>")
            info = org.xml_first_info(str(f))
            self.assertIn("error", info["fields"])

    def test_post_surfaces_extraction_error_in_uploaded_record(self):
        import os, tempfile
        srv, _calls = AutoPatchStubTest()._make_stub()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "0"
        try:
            with tempfile.TemporaryDirectory() as td:
                f = self._write_xml(td, name="broken.xml", text="<not-closed>")
                info = org.xml_first_info(str(f))
                payload = org.build_xml_payload(str(f), info=info)
                out = org.post_attachments(base, "tok", str(f), payload, xml_info=info)
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old
            srv.shutdown()
        self.assertIn("extraction_error", out["tasks"][0])
        self.assertIn("extraction_error", out["metadata_patch"][0])

    def _write_pec_with_xml_attachment(self, td, xml_bytes,
                                       xml_name="IT01234567890_00001.xml",
                                       real_pdf=False):
        from email.message import EmailMessage
        msg = EmailMessage()
        msg["Subject"] = "PEC fattura synthetic"
        msg["From"] = "sender@example.invalid"
        msg["To"] = "pec@example.invalid"
        msg.set_content("Messaggio PEC sintetico.\n")
        msg.add_attachment(xml_bytes, maintype="application", subtype="xml",
                           filename=xml_name)
        if real_pdf:
            msg.add_attachment(b"%PDF-1.4 real preview\n", maintype="application",
                               subtype="pdf", filename="fattura.pdf")
        msg.add_attachment(b"nota allegata\n", maintype="text", subtype="plain",
                           filename="nota.txt")
        f = pathlib.Path(td) / "pec.eml"
        f.write_bytes(msg.as_bytes())
        return f

    def _post_pec_stub(self, eml):
        import os
        srv, calls = AutoPatchStubTest()._make_stub()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "2"
        try:
            payload = org.build_generic_payload(str(eml), synthetic=True)
            return org.post_attachments(base, "tok", str(eml), payload), calls
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old
            srv.shutdown()

    def test_xml_first_info_from_bytes_matches_file(self):
        import hashlib, tempfile
        with tempfile.TemporaryDirectory() as td:
            f = self._write_xml(td)
            from_file = org.xml_first_info(str(f))
            from_bytes = org.xml_first_info(data=FATTURAPA_XML.encode(),
                                            name="IT01234567890_00001.xml")
            self.assertEqual(from_bytes["sha256"], from_file["sha256"])
            self.assertEqual(from_bytes["derivative_bytes"],
                             from_file["derivative_bytes"])
            self.assertEqual(from_bytes["fields"]["numero"], "00001")
            big_data = b"A" * (org.XML_MAX_BYTES + 1)
            big = org.xml_first_info(data=big_data, name="big.xml")
            self.assertIn("xml_too_large", big["fields"]["error"])
            self.assertEqual(big["sha256"],
                             hashlib.sha256(big_data).hexdigest())

    def test_pec_xml_attachment_uploads_pdf_derivative(self):
        import hashlib, tempfile
        with tempfile.TemporaryDirectory() as td:
            eml = self._write_pec_with_xml_attachment(td, FATTURAPA_XML.encode())
            out, calls = self._post_pec_stub(eml)
            kinds = [t["kind"] for t in out["tasks"]]
            self.assertEqual(kinds, ["email-raw", "xml-derivative", "attachment"])
            deriv = out["tasks"][1]
            self.assertEqual(deriv["filename"], "IT01234567890_00001.pdf")
            self.assertEqual(deriv["source_filename"], "IT01234567890_00001.xml")
            self.assertEqual(deriv["original_sha256"],
                             hashlib.sha256(FATTURAPA_XML.encode()).hexdigest())
            self.assertNotIn("extraction_error", deriv)
            raws = calls["uploads"]
            self.assertEqual(len(raws), 3)
            self.assertTrue(any(b"%PDF-1.4" in r and b"numero: 00001" in r
                                for r in raws))
            self.assertFalse(any(b"<FatturaElettronica>" in r for r in raws))
            self.assertTrue(any(b"nota allegata" in r for r in raws))

    def test_pec_real_pdf_and_xml_same_stem_patch_distinct_docs(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            eml = self._write_pec_with_xml_attachment(
                td, FATTURAPA_XML.encode(), xml_name="fattura.xml", real_pdf=True)
            out, _calls = self._post_pec_stub(eml)
            deriv, real = out["metadata_patch"][1], out["metadata_patch"][2]
            self.assertEqual((deriv["filename"], real["filename"]),
                             ("fattura.pdf", "fattura.pdf"))
            self.assertEqual(deriv["state"], "patched")
            self.assertEqual(real["state"], "patched")
            self.assertNotEqual(deriv["document_id"], real["document_id"])

    def test_pec_broken_xml_attachment_records_error(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            eml = self._write_pec_with_xml_attachment(td, b"<not-closed>",
                                                      xml_name="broken.xml")
            out, _calls = self._post_pec_stub(eml)
            deriv = out["tasks"][1]
            self.assertEqual(deriv["kind"], "xml-derivative")
            self.assertIn("extraction_error", deriv)
            self.assertIn("extraction_error", out["metadata_patch"][1])

    def test_pec_p7m_attachment_derivative_unverified(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            eml = self._write_pec_with_xml_attachment(td, b"not a cms blob",
                                                      xml_name="fattura.xml.p7m")
            out, calls = self._post_pec_stub(eml)
            deriv = out["tasks"][1]
            self.assertEqual(deriv["kind"], "xml-derivative")
            self.assertEqual(deriv["filename"], "fattura.xml.pdf")
            self.assertIn("extraction_error", deriv)
            self.assertTrue(any(b"UNVERIFIED" in r for r in calls["uploads"]))

    @unittest.skipUnless(__import__("shutil").which("openssl"), "openssl unavailable")
    def test_real_p7m_signed_xml_extracts(self):
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            xml = self._write_xml(str(td), name="fattura.xml")
            key = td / "key.pem"; cert = td / "cert.pem"; p7m = td / "fattura.xml.p7m"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                            "-keyout", str(key), "-out", str(cert),
                            "-days", "1", "-nodes", "-subj", "/CN=synthetic"],
                           capture_output=True, timeout=120, check=True)
            subprocess.run(["openssl", "smime", "-sign", "-binary", "-nodetach",
                            "-in", str(xml), "-signer", str(cert),
                            "-inkey", str(key), "-outform", "DER", "-out", str(p7m)],
                           capture_output=True, timeout=120, check=True)
            info = org.xml_first_info(str(p7m))
            self.assertNotIn("error", info["fields"])
            self.assertEqual(info["fields"]["numero"], "00001")
            self.assertEqual(info["kind"], "signed-xml")
            self.assertIn("UNVERIFIED", info["signature"])
            # FIN-05: structured model survives the P7M path, signature
            # stays unverified (content extraction only).
            self.assertEqual(info["invoice"]["bodies"][0]["document"]["numero"], "00001")
            self.assertEqual(info["signature"], org.SIGNATURE_UNVERIFIED)


class AuthoritativeCorrelationTest(unittest.TestCase):
    """DI-01 (#245): task-API correlation instead of filename polling.

    Stub v2: paginated /api/documents/, scripted /api/tasks/ records
    (pending -> success/failure/duplicate), PATCH ids recorded.
    Written against the pre-DI-01 organizer these tests reproduce
    the wrong-document PATCH defects (same filename/title, >25
    baseline truncation, silent baseline failure, same-stem swap).
    """

    def _make_stub(self, seed_docs=(), task_script=(), fail_docs_list=False,
                   listing_desc=False):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from urllib.parse import parse_qs, urlparse
        calls = {"patch": [], "post_doc": 0, "created": {}}
        state = {"docs": list(seed_docs), "script": list(task_script),
                 "tasks": {}, "gets": {}}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, payload, status=200):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _read(self):
                n = int(self.headers.get("Content-Length", "0") or 0)
                return self.rfile.read(n) if n else b""

            def do_GET(self):
                parsed = urlparse(self.path)
                qs = parse_qs(parsed.query)
                if parsed.path == "/api/documents/":
                    if fail_docs_list:
                        self._send({"detail": "boom"}, status=500)
                        return
                    page = int(qs.get("page", ["1"])[0])
                    size = int(qs.get("page_size", ["25"])[0])
                    docs = sorted(state["docs"], key=lambda d: d["id"],
                                  reverse=listing_desc)
                    chunk = docs[(page - 1) * size: page * size]
                    self._send({"count": len(docs), "results": chunk})
                elif parsed.path.startswith("/api/documents/"):
                    doc_id = int(parsed.path.split("/")[3])
                    doc = next((d for d in state["docs"]
                                if d["id"] == doc_id), None)
                    if doc is None:
                        self._send({"detail": "not found"}, status=404)
                    else:
                        self._send(doc)
                elif parsed.path == "/api/tasks/":
                    tid = qs.get("task_id", [""])[0]
                    rec = state["tasks"].get(tid)
                    if rec is None:
                        self._send({"count": 0, "results": []})
                        return
                    n = state["gets"].get(tid, 0)
                    state["gets"][tid] = n + 1
                    if n < rec.get("pending_polls", 0):
                        out = {**rec, "status": "pending",
                               "result_data": None, "related_document_ids": []}
                    else:
                        out = rec
                    self._send({"count": 1, "results": [out]})
                elif parsed.path.startswith(("/api/tags/", "/api/correspondents/", "/api/document_types/")):
                    ep = parsed.path.split("/")[2]
                    items = list(calls["created"].get(ep, {}).values())
                    self._send({"count": len(items), "results": items})
                else:
                    self._send({"count": 0, "results": []})

            def do_POST(self):
                raw = self._read()
                if self.path.startswith("/api/documents/post_document/"):
                    calls["post_doc"] += 1
                    import re
                    m = re.search(rb'filename="([^"]+)"', raw)
                    fn = m.group(1).decode() if m else "doc.pdf"
                    spec = state["script"].pop(0)
                    if spec.get("doc_id") is not None:
                        state["docs"].append(
                            {"id": spec["doc_id"], "title": "doc",
                             "original_file_name": fn})
                    rec = {"task_id": spec["task_id"],
                           "status": spec.get("status", "success"),
                           "result_data": spec.get("result_data"),
                           "related_document_ids": spec.get("related", []),
                           "pending_polls": spec.get("pending_polls", 0)}
                    if not spec.get("no_record"):
                        state["tasks"][spec["task_id"]] = rec
                    self._send(spec["task_id"])
                elif self.path.startswith(("/api/tags/", "/api/correspondents/", "/api/document_types/")):
                    ep = self.path.split("/")[2]
                    body = json.loads(raw.decode() or "{}")
                    store = calls["created"].setdefault(ep, {})
                    nid = len(store) + 1
                    store[body.get("name")] = {"id": nid, "name": body.get("name")}
                    self._send({"id": nid, "name": body.get("name")}, status=201)
                else:
                    self._send({}, status=404)

            def do_PATCH(self):
                raw = self._read()
                doc_id = int(self.path.split("/")[3])
                calls["patch"].append(
                    {"id": doc_id, "body": json.loads(raw.decode() or "{}")})
                self._send({"id": doc_id})

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv, calls

    def _run_generic(self, stub_kwargs, filename="fattura.pdf", timeout="10"):
        import os, tempfile
        srv, calls = self._make_stub(**stub_kwargs)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = timeout
        try:
            with tempfile.TemporaryDirectory() as td:
                f = pathlib.Path(td) / filename
                f.write_bytes(b"%PDF-1.4 synthetic\n")
                payload = org.build_generic_payload(str(f), synthetic=True)
                out = org.post_attachments(base, "tok", str(f), payload)
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old
            srv.shutdown()
        return out, calls

    def test_task_correlation_ignores_preexisting_same_filename(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "fattura",
                           "original_file_name": "fattura.pdf"}],
            "task_script": [{"task_id": "t1", "doc_id": 8,
                              "result_data": {"document_id": 8},
                              "related": [8]}],
        })
        rec = out["metadata_patch"][0]
        self.assertEqual(rec["state"], "patched")
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(rec.get("task_id"), "t1")
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_task_correlation_ignores_preexisting_same_title(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "fattura",
                           "original_file_name": "other.pdf"}],
            "task_script": [{"task_id": "t1", "doc_id": 8,
                              "result_data": {"document_id": 8},
                              "related": [8]}],
        })
        self.assertEqual(out["metadata_patch"][0]["document_id"], 8)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_baseline_paginates_beyond_25(self):
        import os
        seed = [{"id": i, "title": "d", "original_file_name": "x.pdf"}
                for i in range(1, 31)]
        srv, _calls = self._make_stub(seed_docs=seed)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            ids = org._document_ids(base, "tok")
        finally:
            srv.shutdown()
        self.assertEqual(len(ids), 30)
        self.assertIn(30, ids)

    def test_baseline_failure_aborts_post_without_upload(self):
        out, calls = self._run_generic({
            "fail_docs_list": True,
            "task_script": [{"task_id": "t1", "doc_id": 8,
                              "result_data": {"document_id": 8},
                              "related": [8]}],
        })
        self.assertIn("baseline_error", out)
        self.assertEqual(calls["post_doc"], 0)
        self.assertEqual(calls["patch"], [])

    def test_duplicate_task_never_patches(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "doc",
                           "original_file_name": "fattura.pdf"}],
            "task_script": [{"task_id": "t1", "doc_id": None,
                              "result_data": {"duplicate_of": 7},
                              "related": [7]}],
        })
        rec = out["metadata_patch"][0]
        self.assertEqual(rec["state"], "duplicate")
        self.assertEqual(rec["document_id"], 7)
        self.assertEqual(calls["patch"], [])

    def test_task_failure_never_patches(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "doc",
                           "original_file_name": "fattura.pdf"}],
            "task_script": [{"task_id": "t1", "doc_id": None,
                              "status": "failure",
                              "result_data": {"message": "boom"},
                              "related": []}],
        })
        self.assertEqual(out["metadata_patch"][0]["state"], "task_failed")
        self.assertEqual(calls["patch"], [])

    def test_delayed_task_success_patches_own_doc(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "doc",
                           "original_file_name": "fattura.pdf"}],
            "task_script": [{"task_id": "t1", "doc_id": 8, "pending_polls": 1,
                              "result_data": {"document_id": 8},
                              "related": [8]}],
        }, timeout="60")
        self.assertEqual(out["metadata_patch"][0]["document_id"], 8)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_reverse_completion_same_stem_pec(self):
        import os, tempfile
        eml = pathlib.Path(tempfile.mkdtemp()) / "pec.eml"
        XmlFirstTest()._write_pec_with_xml_attachment(
            str(eml.parent), FATTURAPA_XML.encode(),
            xml_name="fattura.xml", real_pdf=True)
        # created order: email-raw, xml-derivative, attachment, attachment
        # script in upload order; listing by id puts the real-PDF doc (8)
        # before the derivative doc (9): filename polling swaps them.
        srv, calls = self._make_stub(task_script=[
            {"task_id": "t-mail", "doc_id": None, "status": "failure",
             "result_data": {"message": "no converter"}, "related": []},
            {"task_id": "t-deriv", "doc_id": 9,
             "result_data": {"document_id": 9}, "related": [9]},
            {"task_id": "t-real", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]},
            {"task_id": "t-nota", "doc_id": 10,
             "result_data": {"document_id": 10}, "related": [10]},
        ])
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "10"
        try:
            payload = org.build_generic_payload(str(eml), synthetic=True)
            out = org.post_attachments(base, "tok", str(eml), payload)
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old
            srv.shutdown()
        by_kind = {}
        for task, rec in zip(out["tasks"], out["metadata_patch"]):
            by_kind[(task["kind"], task["filename"])] = rec
        self.assertEqual(by_kind[("xml-derivative", "fattura.pdf")]["document_id"], 9)
        self.assertEqual(by_kind[("attachment", "fattura.pdf")]["document_id"], 8)
        self.assertEqual(by_kind[("attachment", "nota.txt")]["document_id"], 10)
        self.assertEqual(sorted(p["id"] for p in calls["patch"]), [8, 9, 10])

    def test_task_timeout_pending_reconciliation_no_patch(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "fattura",
                           "original_file_name": "fattura.pdf"}],
            "task_script": [{"task_id": "t1", "doc_id": 8, "pending_polls": 999,
                              "result_data": {"document_id": 8},
                              "related": [8]}],
        }, timeout="2")
        self.assertEqual(out["metadata_patch"][0]["state"],
                         "pending_reconciliation")
        self.assertEqual(calls["patch"], [])

    def test_missing_task_record_pending_reconciliation_no_patch(self):
        out, calls = self._run_generic({
            "seed_docs": [{"id": 7, "title": "fattura",
                           "original_file_name": "fattura.pdf"}],
            "task_script": [{"task_id": "t-gone", "doc_id": 8,
                              "no_record": True,
                              "result_data": {"document_id": 8},
                              "related": [8]}],
        }, timeout="2")
        self.assertEqual(out["metadata_patch"][0]["state"],
                         "pending_reconciliation")
        self.assertEqual(calls["patch"], [])

    def test_ambiguous_related_ids_no_patch(self):
        out, calls = self._run_generic({
            "seed_docs": [],
            "task_script": [{"task_id": "t1", "doc_id": 8,
                              "result_data": {}, "related": [8, 9]}],
        })
        self.assertEqual(out["metadata_patch"][0]["state"], "ambiguous")
        self.assertEqual(calls["patch"], [])

    def test_conflicting_document_and_related_no_patch(self):
        out, calls = self._run_generic({
            "seed_docs": [],
            "task_script": [{"task_id": "t1", "doc_id": 8,
                              "result_data": {"document_id": 8},
                              "related": [9]}],
        })
        self.assertEqual(out["metadata_patch"][0]["state"], "ambiguous")
        self.assertEqual(calls["patch"], [])


class PreservationTest(unittest.TestCase):
    """DI-02 (#246): durable original preservation (WF-04/WF-07).

    Originals are persisted atomically (content-addressed paths,
    never filename-derived) and committed to the IngestLedger
    BEFORE any Paperless upload. QUARANTINE / DUPLICATE_NOOP /
    preservation failures skip the upload. One physical store
    directory per deployment holds originals + ledger + associations.
    """

    def _post(self, srv, f, payload, store):
        import os
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "10"
        try:
            return org.post_attachments(base, "tok", str(f), payload,
                                        store_dir=str(store))
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old

    def _source(self, data, external_id="ext-1", filename="fattura.pdf",
                mime="application/pdf", kind="document"):
        return {"data": data, "filename": filename, "mime_type": mime,
                "source_kind": kind, "system": "pec-organizer",
                "external_id": external_id}

    def test_original_survives_caller_deletion_and_verifies(self):
        import hashlib, tempfile
        stub = AuthoritativeCorrelationTest()
        srv, calls = stub._make_stub(task_script=[
            {"task_id": "t1", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]}])
        data = b"%PDF-1.4 synthetic original\n"
        sha = hashlib.sha256(data).hexdigest()
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(data)
                store = td / "store"
                payload = org.build_generic_payload(str(f), synthetic=True)
                out = self._post(srv, f, payload, store)
                f.unlink()
                self.assertEqual(org._load_preserved(str(store), sha), data)
        finally:
            srv.shutdown()
        rec = out["metadata_patch"][0]
        self.assertEqual(rec["state"], "patched")
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(rec["store_ref"], f"originals/{sha[:2]}/{sha}")
        self.assertTrue(rec["natural_key"].endswith(sha))
        self.assertEqual(calls["post_doc"], 1)

    def test_duplicate_ingestion_noop_skips_upload(self):
        import tempfile
        stub = AuthoritativeCorrelationTest()
        srv, calls = stub._make_stub(task_script=[
            {"task_id": "t1", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]}])
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(b"%PDF-1.4 synthetic original\n")
                store = td / "store"
                payload = org.build_generic_payload(str(f), synthetic=True)
                first = self._post(srv, f, payload, store)
                second = self._post(srv, f, payload, store)
        finally:
            srv.shutdown()
        self.assertEqual(first["metadata_patch"][0]["state"], "patched")
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["state"], "duplicate_preserved")
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual(len(calls["patch"]), 1)

    def test_same_key_different_bytes_quarantined(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            store = str(pathlib.Path(td) / "store")
            first = org._preserve_sources(
                store, [self._source(b"version-one")], "personal")
            second = org._preserve_sources(
                store, [self._source(b"version-two")], "personal")
        self.assertEqual(first[0]["outcome"], "ACCEPT_NEW")
        self.assertEqual(second[0]["outcome"], "QUARANTINE")
        self.assertIn("ambiguous_changed_version", second[0]["reason_codes"])

    def test_corrupt_existing_store_file_detected(self):
        import hashlib, tempfile
        data = b"expected bytes"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            store = pathlib.Path(td) / "store"
            victim = store / "originals" / sha[:2] / sha
            victim.parent.mkdir(parents=True)
            victim.write_bytes(b"corrupt")
            recs = org._preserve_sources(
                str(store), [self._source(data)], "personal")
            self.assertEqual(recs[0]["outcome"], "preservation_failed")
            with self.assertRaises(ValueError):
                org._load_preserved(str(store), sha)
            self.assertEqual(victim.read_bytes(), b"corrupt")

    def test_path_traversal_filename_never_escapes_store(self):
        import hashlib, tempfile
        data = b"traversal probe"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            store = pathlib.Path(td) / "store"
            recs = org._preserve_sources(
                str(store),
                [self._source(data, filename="../../evil.pdf")],
                "personal")
            self.assertEqual(recs[0]["outcome"], "ACCEPT_NEW")
            self.assertEqual(org._load_preserved(str(store), sha), data)
            self.assertFalse((pathlib.Path(td) / "evil.pdf").exists())
            self.assertFalse((pathlib.Path(td).parent / "evil.pdf").exists())

    def test_cross_deployment_load_refused(self):
        import hashlib, tempfile
        data = b"deployment A bytes"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            store_a = str(pathlib.Path(td) / "a")
            store_b = str(pathlib.Path(td) / "b")
            org._preserve_sources(store_a, [self._source(data)], "personal")
            self.assertEqual(org._load_preserved(store_a, sha), data)
            with self.assertRaises(LookupError):
                org._load_preserved(store_b, sha)

    def test_pec_envelope_and_attachments_preserved(self):
        import hashlib, tempfile
        stub = AuthoritativeCorrelationTest()
        srv, calls = stub._make_stub(task_script=[
            {"task_id": "t-mail", "doc_id": None, "status": "failure",
             "result_data": {"message": "no converter"}, "related": []},
            {"task_id": "t-deriv", "doc_id": 9,
             "result_data": {"document_id": 9}, "related": [9]},
            {"task_id": "t-nota", "doc_id": 10,
             "result_data": {"document_id": 10}, "related": [10]},
        ])
        try:
            with tempfile.TemporaryDirectory() as td:
                eml = XmlFirstTest()._write_pec_with_xml_attachment(
                    td, FATTURAPA_XML.encode(), xml_name="fattura.xml")
                store = pathlib.Path(td) / "store"
                payload = org.build_generic_payload(str(eml), synthetic=True)
                out = self._post(srv, eml, payload, store)
                raw_eml = pathlib.Path(eml).read_bytes()
                eml_sha = hashlib.sha256(raw_eml).hexdigest()
                self.assertEqual(org._load_preserved(str(store), eml_sha),
                                 raw_eml)
                deriv_task = out["tasks"][1]
                self.assertEqual(deriv_task["kind"], "xml-derivative")
                prec = deriv_task["preserve"]
                self.assertIn("#att-1", prec["external_id"])
                self.assertEqual(
                    org._load_preserved(str(store), prec["sha256"]),
                    FATTURAPA_XML.encode())
        finally:
            srv.shutdown()
        self.assertEqual(out["metadata_patch"][1]["state"], "patched")
        self.assertEqual(out["tasks"][0]["preserve"]["outcome"], "ACCEPT_NEW")

    def test_store_copy_restores_provenance(self):
        import hashlib, shutil, tempfile
        data = b"restore probe bytes"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            store = td / "store"
            org._preserve_sources(str(store), [self._source(data)], "personal")
            restored = td / "restored"
            shutil.copytree(store, restored)
            self.assertEqual(org._load_preserved(str(restored), sha), data)
            lib = org._manifest_lib()
            with lib.IngestLedger(restored / "ingest-ledger.sqlite3") as ledger:
                self.assertEqual(ledger.count(), 1)


def _mini_fatturapa_xml(numero):
    return (
        "<FatturaElettronica xmlns=\"http://ivaservizi.agenziaentrate.gov.it"
        "/docs/xsd/fatture/v1.2\">"
        "<FatturaElettronicaHeader><CedentePrestatore><DatiAnagrafici>"
        "<Anagrafica><Denominazione>ACME</Denominazione></Anagrafica></DatiAnagrafici>"
        "</CedentePrestatore></FatturaElettronicaHeader>"
        "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
        f"<Numero>{numero}</Numero><Data>2026-01-01</Data>"
        "<TotaleDocumento>10.00</TotaleDocumento>"
        "</DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody>"
        "</FatturaElettronica>").encode()


class RecoverySnapshotTest(unittest.TestCase):
    """Track B (#246 recovery): single-read snapshots, upload
    checkpoint/resume, and store symlink guard."""

    def _post(self, srv, f, payload, store):
        import os
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "10"
        try:
            return org.post_attachments(base, "tok", str(f), payload,
                                        store_dir=str(store))
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old

    def test_generic_xml_single_snapshot_under_mutation(self):
        """B3: bytes preserved, hashed and uploaded must be ONE read.

        The file changes after the first read (v1 -> v2); a second
        read would preserve v1 but derive/upload v2."""
        import hashlib, tempfile
        from unittest import mock
        stub = AuthoritativeCorrelationTest()
        srv, calls = stub._make_stub(task_script=[
            {"task_id": "t1", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]}])
        v1 = _mini_fatturapa_xml("INV-1")
        v2 = _mini_fatturapa_xml("INV-2")
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.xml"
                f.write_bytes(v1)
                store = td / "store"
                payload = org.build_generic_payload(str(f), synthetic=True)
                real_read_bytes = pathlib.Path.read_bytes
                state = {"reads": 0}

                def mutating_read_bytes(self):
                    if str(self) == str(f):
                        state["reads"] += 1
                        return v1 if state["reads"] == 1 else v2
                    return real_read_bytes(self)

                with mock.patch.object(pathlib.Path, "read_bytes",
                                       mutating_read_bytes):
                    out = self._post(srv, f, payload, store)
                self.assertEqual(state["reads"], 1)
        finally:
            srv.shutdown()
        sha_v1 = hashlib.sha256(v1).hexdigest()
        self.assertEqual(out["tasks"][0]["original_sha256"], sha_v1)
        self.assertEqual(out["tasks"][0]["preserve"]["sha256"], sha_v1)
        self.assertEqual(out["metadata_patch"][0]["state"], "patched")

    def test_eml_read_once_during_post(self):
        """B3 (PEC path): the .eml file is read exactly once."""
        import tempfile
        from unittest import mock
        stub = AuthoritativeCorrelationTest()
        srv, calls = stub._make_stub(task_script=[
            {"task_id": "t-mail", "doc_id": None, "status": "failure",
             "result_data": {"message": "no converter"}, "related": []},
            {"task_id": "t-deriv", "doc_id": 9,
             "result_data": {"document_id": 9}, "related": [9]},
            {"task_id": "t-nota", "doc_id": 10,
             "result_data": {"document_id": 10}, "related": [10]},
        ])
        try:
            with tempfile.TemporaryDirectory() as td:
                eml = XmlFirstTest()._write_pec_with_xml_attachment(
                    td, FATTURAPA_XML.encode(), xml_name="fattura.xml")
                store = pathlib.Path(td) / "store"
                payload = org.build_generic_payload(str(eml), synthetic=True)
                real_read_bytes = pathlib.Path.read_bytes
                state = {"reads": 0}

                def counting_read_bytes(self):
                    if str(self) == str(eml):
                        state["reads"] += 1
                    return real_read_bytes(self)

                with mock.patch.object(pathlib.Path, "read_bytes",
                                       counting_read_bytes):
                    out = self._post(srv, eml, payload, store)
        finally:
            srv.shutdown()
        self.assertEqual(state["reads"], 1)
        self.assertEqual(out["metadata_patch"][1]["state"], "patched")

    def test_resume_after_crash_before_association_write(self):
        """B1: upload succeeded, process died before the final
        association write. A rerun must recover the document link
        from the upload checkpoint instead of losing it."""
        import tempfile
        from unittest import mock
        stub = AuthoritativeCorrelationTest()
        srv, calls = stub._make_stub(task_script=[
            {"task_id": "t1", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]}])
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(b"%PDF-1.4 resume probe\n")
                store = td / "store"
                payload = org.build_generic_payload(str(f), synthetic=True)
                real_write = org._write_association

                def crashing_write(store_dir, prec, task_id, document_id):
                    if document_id is not None:
                        raise OSError("simulated crash")
                    return real_write(store_dir, prec, task_id, document_id)

                with mock.patch.object(org.organizer_post, "_write_association",
                                       crashing_write):
                    first = self._post(srv, f, payload, store)
                self.assertEqual(first["metadata_patch"][0]["state"],
                                 "patched")
                self.assertTrue(first["metadata_patch"][0].get(
                    "association_error"))
                second = self._post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(calls["post_doc"], 1)

    def test_symlinked_preserved_original_refused(self):
        """Store guard: a symlink planted at the content-addressed
        path must never be followed, even with matching bytes."""
        import hashlib, tempfile
        data = b"symlink probe bytes"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            store = td / "store"
            outside = td / "outside.bin"
            outside.write_bytes(data)
            dest = store / "originals" / sha[:2] / sha
            dest.parent.mkdir(parents=True)
            dest.symlink_to(outside)
            with self.assertRaises(ValueError):
                org._load_preserved(str(store), sha)
            recs = org._preserve_sources(
                str(store),
                [{"data": data, "filename": "x.bin",
                  "mime_type": "application/octet-stream",
                  "source_kind": "document", "system": "pec-organizer",
                  "external_id": "ext-sym"}], "personal")
            self.assertEqual(recs[0]["outcome"], "preservation_failed")

    def test_symlinked_originals_parent_refused(self):
        """Store guard: a symlinked `originals/` parent must not
        redirect writes outside the deployment store."""
        import hashlib, tempfile
        data = b"parent symlink probe"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            store = td / "store"
            outside = td / "outside"
            outside.mkdir()
            store.mkdir()
            (store / "originals").symlink_to(outside, target_is_directory=True)
            recs = org._preserve_sources(
                str(store),
                [{"data": data, "filename": "x.bin",
                  "mime_type": "application/octet-stream",
                  "source_kind": "document", "system": "pec-organizer",
                  "external_id": "ext-sym2"}], "personal")
            self.assertEqual(recs[0]["outcome"], "preservation_failed")
            self.assertFalse((outside / sha[:2] / sha).exists())


class RecoveryInterruptionTest(unittest.TestCase):
    """QA-01 (#284): deterministic interruption injection at each
    preservation/upload seam. Every fault is followed by a rerun
    against the SAME store: original bytes must stay retrievable
    and hash-identical, no duplicate upload/association may occur,
    and no filename-based correlation may authorize a PATCH."""

    def _env_post(self, srv, f, payload, store):
        import os
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "10"
        try:
            return org.post_attachments(base, "tok", str(f), payload,
                                        store_dir=str(store))
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old

    def _setup(self, td, data=b"%PDF-1.4 qa01 probe\n", name="fattura.pdf"):
        td = pathlib.Path(td)
        f = td / name
        f.write_bytes(data)
        return f, org.build_generic_payload(str(f), synthetic=True), td / "store"

    def _stub(self):
        return AuthoritativeCorrelationTest()._make_stub(task_script=[
            {"task_id": "t1", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]}])

    def _assert_original(self, store, data):
        import hashlib
        sha = hashlib.sha256(data).hexdigest()
        self.assertEqual(org._load_preserved(str(store), sha), data)
        return sha

    def test_interrupt_original_persistence_recovers_on_rerun(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                with mock.patch("os.replace",
                                side_effect=OSError("crash mid-store")):
                    first = self._env_post(srv, f, payload, store)
                rec = first["metadata_patch"][0]
                self.assertEqual(rec["state"], "preservation_failed")
                self.assertEqual(calls["post_doc"], 0)
                leftovers = [p for p in store.rglob("*")
                             if p.name.startswith(".tmp-")]
                self.assertEqual(leftovers, [])
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        self.assertEqual(second["metadata_patch"][0]["state"], "patched")
        self.assertEqual(calls["post_doc"], 1)

    def test_interrupt_manifest_registration_recovers_on_rerun(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        lib = org._manifest_lib()
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                with mock.patch.object(lib.IngestLedger, "register",
                                       side_effect=RuntimeError("crash")):
                    with self.assertRaises(RuntimeError):
                        self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
                self.assertEqual(calls["post_doc"], 0)
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        self.assertEqual(second["metadata_patch"][0]["state"], "patched")
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_interrupt_derivative_generation_recovers_on_rerun(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = _mini_fatturapa_xml("QA01")
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data, "fattura.xml")
                with mock.patch.object(org.organizer_post.xml_ingest, "render_pdf_derivative",
                                       side_effect=RuntimeError("crash")):
                    with self.assertRaises(RuntimeError):
                        self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
                self.assertEqual(calls["post_doc"], 0)
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        self.assertEqual(second["metadata_patch"][0]["state"], "patched")
        self.assertEqual(calls["post_doc"], 1)

    def test_interrupt_upload_checkpoint_is_best_effort(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                real_write = org._write_association

                writes = {"doc_none": 0}

                def crashing_checkpoint(store_dir, prec, task_id, document_id):
                    if document_id is None:
                        writes["doc_none"] += 1
                        if writes["doc_none"] == 2:
                            # 2nd doc-None write = post-POST checkpoint
                            # (1st is the pre-POST intent, which succeeds)
                            raise OSError("crash at checkpoint")
                    return real_write(store_dir, prec, task_id, document_id)

                with mock.patch.object(org.organizer_post, "_write_association",
                                       crashing_checkpoint):
                    first = self._env_post(srv, f, payload, store)
                self.assertEqual(first["metadata_patch"][0]["state"],
                                 "patched")
                second = self._env_post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["state"], "duplicate_preserved")
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_interrupt_intent_failure_blocks_post(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                with mock.patch.object(org.organizer_post, "_write_association",
                                       side_effect=OSError("store down")):
                    first = self._env_post(srv, f, payload, store)
                self.assertEqual(first["metadata_patch"][0]["state"],
                                 "pending_reconciliation")
                self.assertEqual(calls["post_doc"], 0)
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        self.assertEqual(second["metadata_patch"][0]["state"], "patched")
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_intent_only_association_is_explicit_pending(self):
        import hashlib, tempfile
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                sha = hashlib.sha256(data).hexdigest()
                precs = org._preserve_sources(str(store), [{
                    "data": data, "filename": "fattura.pdf",
                    "mime_type": "application/pdf",
                    "source_kind": "document", "system": "pec-organizer",
                    "external_id": f"sha256:{sha}"}], "personal")
                org._write_association(str(store), precs[0], None, None)
                out = self._env_post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = out["metadata_patch"][0]
        self.assertEqual(rec["state"], "pending_reconciliation")
        self.assertIn("intent", rec["error"])
        self.assertEqual(calls["post_doc"], 0)
        self.assertEqual(calls["patch"], [])

    def test_corrupt_association_shape_fails_closed(self):
        import hashlib, tempfile
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                sha = hashlib.sha256(data).hexdigest()
                precs = org._preserve_sources(str(store), [{
                    "data": data, "filename": "fattura.pdf",
                    "mime_type": "application/pdf",
                    "source_kind": "document", "system": "pec-organizer",
                    "external_id": f"sha256:{sha}"}], "personal")
                dest = org._association_path(str(store),
                                             precs[0]["manifest_digest"])
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text('"corrupt-shape"')
                out = self._env_post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = out["metadata_patch"][0]
        self.assertEqual(rec["state"], "pending_reconciliation")
        self.assertEqual(calls["post_doc"], 0)
        self.assertEqual(calls["patch"], [])

    def test_interrupt_upload_response_lost_no_duplicate_upload(self):
        import tempfile
        import urllib.error
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        real_urlopen = org.urllib.request.urlopen

        def losing_urlopen(req, timeout=None, **kw):
            resp = real_urlopen(req, timeout=timeout, **kw)
            if "post_document" in req.full_url:
                resp.read()
                resp.close()
                raise urllib.error.URLError("response lost")
            return resp

        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                with mock.patch.object(org.urllib.request, "urlopen",
                                       losing_urlopen):
                    with self.assertRaises(urllib.error.URLError):
                        self._env_post(srv, f, payload, store)
                self.assertEqual(calls["post_doc"], 1)
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["state"], "pending_reconciliation")
        self.assertIn("intent", rec["error"])
        self.assertIsNone(rec.get("document_id"))
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual(calls["patch"], [])

    def test_interrupt_task_polling_resumes_from_checkpoint(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                with mock.patch.object(org.organizer_post, "_task_outcome",
                                       side_effect=RuntimeError("crash")):
                    with self.assertRaises(RuntimeError):
                        self._env_post(srv, f, payload, store)
                self.assertEqual(calls["post_doc"], 1)
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["state"], "patched")
        self.assertTrue(rec.get("resumed"))
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_interrupt_metadata_patch_resumes_on_rerun(self):
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                with mock.patch.object(org.organizer_post, "apply_metadata",
                                       side_effect=RuntimeError("crash")):
                    first = self._env_post(srv, f, payload, store)
                rec = first["metadata_patch"][0]
                self.assertEqual(rec["state"], "patch_failed")
                self.assertEqual(rec["document_id"], 8)
                second = self._env_post(srv, f, payload, store)
                self._assert_original(store, data)
        finally:
            srv.shutdown()
        self.assertEqual(second["metadata_patch"][0]["state"], "patched")
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_interrupt_association_commit_leaves_valid_checkpoint(self):
        import json as _json
        import tempfile
        from unittest import mock
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa01 probe\n"
        try:
            with tempfile.TemporaryDirectory() as td:
                f, payload, store = self._setup(td, data)
                real_write = org._write_association

                def crashing_commit(store_dir, prec, task_id, document_id):
                    if document_id is not None:
                        raise OSError("crash at commit")
                    return real_write(store_dir, prec, task_id, document_id)

                with mock.patch.object(org.organizer_post, "_write_association",
                                       crashing_commit):
                    first = self._env_post(srv, f, payload, store)
                self.assertTrue(first["metadata_patch"][0].get(
                    "association_error"))
                files = sorted((store / "associations").glob("*"))
                self.assertEqual(len(files), 1)
                on_disk = _json.loads(files[0].read_text())
                self.assertEqual(on_disk["task_id"], "t1")
                self.assertIsNone(on_disk["document_id"])
                second = self._env_post(srv, f, payload, store)
                final = _json.loads(files[0].read_text())
        finally:
            srv.shutdown()
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["state"], "patched")
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(final["document_id"], 8)
        self.assertEqual(calls["post_doc"], 1)
        self.assertTrue(all(p["id"] == 8 for p in calls["patch"]))


def _qual_source(data, external_id):
    return {"data": data, "filename": "fattura.pdf",
            "mime_type": "application/pdf", "source_kind": "document",
            "system": "pec-organizer", "external_id": external_id}


class ConcurrencyQualificationTest(unittest.TestCase):
    """QA-03 (#287): concurrent preserve of duplicate/distinct content
    and repeated-resume convergence on one deployment store."""

    def test_concurrent_preserve_same_and_distinct_sources(self):
        import hashlib, tempfile
        from concurrent.futures import ThreadPoolExecutor
        same = b"concurrent same bytes"
        distinct = [f"distinct-{i}".encode() for i in range(4)]
        with tempfile.TemporaryDirectory() as td:
            store = str(pathlib.Path(td) / "store")
            jobs = ([(same, "ext-same")] * 4
                    + [(d, f"ext-{i}") for i, d in enumerate(distinct)])
            import threading
            barrier = threading.Barrier(len(jobs))

            def preserve(job):
                barrier.wait(timeout=10)
                return org._preserve_sources(
                    store, [_qual_source(job[0], job[1])], "personal")[0]

            with ThreadPoolExecutor(max_workers=8) as ex:
                results = list(ex.map(preserve, jobs))
            lib = org._manifest_lib()
            with lib.IngestLedger(
                    pathlib.Path(store) / "ingest-ledger.sqlite3") as ledger:
                self.assertEqual(ledger.count(), 5)
            same_outcomes = sorted(r["outcome"] for r in results
                                   if r["external_id"] == "ext-same")
            self.assertEqual(same_outcomes,
                             ["ACCEPT_NEW"] + ["DUPLICATE_NOOP"] * 3)
            for data in [same] + distinct:
                sha = hashlib.sha256(data).hexdigest()
                self.assertEqual(org._load_preserved(store, sha), data)

    def _post(self, srv, f, payload, store):
        import os
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "10"
        try:
            return org.post_attachments(base, "tok", str(f), payload,
                                        store_dir=str(store))
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old

    def test_repeated_resume_converges_idempotently(self):
        import tempfile
        from unittest import mock
        srv, calls = AuthoritativeCorrelationTest()._make_stub(
            task_script=[{"task_id": "t1", "doc_id": 8,
                          "result_data": {"document_id": 8},
                          "related": [8]}])
        real_outcome = org._task_outcome
        polls = {"n": 0}

        def flaky_outcome(*a, **kw):
            polls["n"] += 1
            if polls["n"] <= 2:
                raise RuntimeError("crash")
            return real_outcome(*a, **kw)

        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(b"%PDF resume x3\n")
                payload = org.build_generic_payload(str(f), synthetic=True)
                store = td / "store"
                with mock.patch.object(org.organizer_post, "_task_outcome", flaky_outcome):
                    for _ in range(2):
                        with self.assertRaises(RuntimeError):
                            self._post(srv, f, payload, store)
                    third = self._post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = third["metadata_patch"][0]
        self.assertEqual(rec["state"], "patched")
        self.assertTrue(rec.get("resumed"))
        self.assertEqual(calls["post_doc"], 1)
        self.assertEqual([p["id"] for p in calls["patch"]], [8])

    def test_store_copy_restore_resumes_without_reupload(self):
        """QA-02 store-level slice (#286): a byte-copied store (originals
        + ledger + associations) resumes completed work with no new
        upload. Full disposable-stack DB/media restore is separate."""
        import hashlib, shutil, tempfile
        data = b"%PDF restore-store probe\n"
        sha = hashlib.sha256(data).hexdigest()
        srv, calls = AuthoritativeCorrelationTest()._make_stub(
            task_script=[{"task_id": "t1", "doc_id": 8,
                          "result_data": {"document_id": 8},
                          "related": [8]}])
        srv2, calls2 = AuthoritativeCorrelationTest()._make_stub()
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(data)
                payload = org.build_generic_payload(str(f), synthetic=True)
                store = td / "store"
                first = self._post(srv, f, payload, store)
                self.assertEqual(first["metadata_patch"][0]["state"],
                                 "patched")
                restored = td / "restored"
                shutil.copytree(store, restored)
                second = self._post(srv2, f, payload, restored)
                self.assertEqual(org._load_preserved(str(restored), sha),
                                 data)
                lib = org._manifest_lib()
                with lib.IngestLedger(restored / "ingest-ledger.sqlite3") as ledger:
                    self.assertEqual(ledger.count(), 1)
        finally:
            srv.shutdown()
            srv2.shutdown()
        rec = second["metadata_patch"][0]
        self.assertEqual(rec["state"], "duplicate_preserved")
        self.assertEqual(rec["document_id"], 8)
        self.assertEqual(calls2["post_doc"], 0)
        self.assertEqual(calls2["patch"], [])


class StorageSeparationQualificationTest(unittest.TestCase):
    """QA-04 (#288): symlinked ledger, empty tenant identity, and
    overlapping store roots must fail closed."""

    def test_symlinked_ledger_refused_and_outside_untouched(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            store = td / "store"
            store.mkdir()
            outside = td / "outside.sqlite3"
            outside.write_bytes(b"")
            (store / "ingest-ledger.sqlite3").symlink_to(outside)
            with self.assertRaises(ValueError):
                org._preserve_sources(str(store),
                                      [_qual_source(b"x", "ext-1")],
                                      "personal")
            self.assertEqual(outside.read_bytes(), b"")

    def test_empty_tenant_identity_refused(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            store = str(pathlib.Path(td) / "store")
            with self.assertRaises(ValueError):
                org._preserve_sources(store, [_qual_source(b"x", "ext-1")], "")

    def test_delimiter_tenant_quarantined_never_accepted(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            store = str(pathlib.Path(td) / "store")
            recs = org._preserve_sources(store,
                                         [_qual_source(b"x", "ext-1")],
                                         "a|b")
            self.assertEqual(recs[0]["outcome"], "QUARANTINE")

    def test_overlapping_store_nested_under_original_file_fails_closed(self):
        import hashlib, tempfile
        data = b"overlap probe bytes"
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            store = td / "store"
            org._preserve_sources(str(store),
                                  [_qual_source(data, "ext-outer")],
                                  "personal")
            inner = store / "originals" / sha[:2] / sha
            recs = org._preserve_sources(str(inner),
                                         [_qual_source(data, "ext-inner")],
                                         "personal")
            self.assertEqual(recs[0]["outcome"], "preservation_failed")
            self.assertEqual(org._load_preserved(str(store), sha), data)


class MalformedInputQualificationTest(unittest.TestCase):
    """QA-05 (#289): malformed/oversized inputs preserved with explicit
    states; corrupt or stale associations fail closed."""

    def _post(self, srv, f, payload, store):
        import os
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        old = os.environ.get("PEC_ORGANIZER_POLL_TIMEOUT_S")
        os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = "10"
        try:
            return org.post_attachments(base, "tok", str(f), payload,
                                        store_dir=str(store))
        finally:
            if old is None:
                os.environ.pop("PEC_ORGANIZER_POLL_TIMEOUT_S", None)
            else:
                os.environ["PEC_ORGANIZER_POLL_TIMEOUT_S"] = old

    def _stub(self, script=None):
        return AuthoritativeCorrelationTest()._make_stub(task_script=script or [
            {"task_id": "t1", "doc_id": 8,
             "result_data": {"document_id": 8}, "related": [8]}])

    def test_malformed_xml_preserved_with_extraction_error(self):
        import hashlib, tempfile
        srv, calls = self._stub()
        data = b"<not-xml"
        sha = hashlib.sha256(data).hexdigest()
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.xml"
                f.write_bytes(data)
                payload = org.build_generic_payload(str(f), synthetic=True)
                out = self._post(srv, f, payload, td / "store")
                self.assertEqual(org._load_preserved(str(td / "store"), sha),
                                 data)
        finally:
            srv.shutdown()
        self.assertTrue(out["metadata_patch"][0].get("extraction_error"))
        self.assertEqual(out["metadata_patch"][0]["state"], "patched")

    def test_oversized_xml_explicit_error_original_preserved(self):
        import tempfile
        srv, calls = self._stub()
        data = b"<x>" + b"a" * org.XML_MAX_BYTES
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "big.xml"
                f.write_bytes(data)
                payload = org.build_generic_payload(str(f), synthetic=True)
                out = self._post(srv, f, payload, td / "store")
                import hashlib
                sha = hashlib.sha256(data).hexdigest()
                self.assertEqual(org._load_preserved(str(td / "store"), sha),
                                 data)
        finally:
            srv.shutdown()
        err = out["metadata_patch"][0].get("extraction_error", "")
        self.assertIn("xml_too_large", err)

    def test_invalid_json_association_fails_closed_no_post(self):
        import hashlib, tempfile
        srv, calls = self._stub()
        data = b"%PDF-1.4 qa05 probe\n"
        sha = hashlib.sha256(data).hexdigest()
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(data)
                payload = org.build_generic_payload(str(f), synthetic=True)
                store = td / "store"
                precs = org._preserve_sources(
                    str(store), [_qual_source(data, f"sha256:{sha}")],
                    "personal")
                dest = org._association_path(str(store),
                                             precs[0]["manifest_digest"])
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text("{invalid json")
                out = self._post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = out["metadata_patch"][0]
        self.assertEqual(rec["state"], "pending_reconciliation")
        self.assertEqual(calls["post_doc"], 0)
        self.assertEqual(calls["patch"], [])

    def test_stale_association_unknown_task_explicit_no_patch(self):
        import hashlib, tempfile
        srv, calls = AuthoritativeCorrelationTest()._make_stub()
        data = b"%PDF-1.4 qa05 probe\n"
        sha = hashlib.sha256(data).hexdigest()
        try:
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                f = td / "fattura.pdf"
                f.write_bytes(data)
                payload = org.build_generic_payload(str(f), synthetic=True)
                store = td / "store"
                precs = org._preserve_sources(
                    str(store), [_qual_source(data, f"sha256:{sha}")],
                    "personal")
                org._write_association(str(store), precs[0], "t1", None)
                # Stale checkpoint points at a task the server no longer
                # knows (stub learns tasks only on POST, and DUPLICATE_NOOP
                # skips upload): resume poll yields no terminal success,
                # which must surface as resume_error with no PATCH/post.
                out = self._post(srv, f, payload, store)
        finally:
            srv.shutdown()
        rec = out["metadata_patch"][0]
        self.assertTrue(rec.get("resume_error"))
        self.assertEqual(calls["post_doc"], 0)
        self.assertEqual(calls["patch"], [])


if __name__ == "__main__":
    unittest.main()
