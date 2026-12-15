"""Stage 6 (#248): two synthetic domain-pack demonstrations.

Personal Finance and APT Document Intelligence packs provisioned
on physically separate stub deployments, exercised through the
shared core (FatturaPA extraction, SdI correlation, PEC
preservation/provenance, production pack_exports builders).
Synthetic fixtures only; no real fiscal transmissions, payments,
or institutional documents. TD04/TD17 coverage is extraction-level
(tipo passthrough + linked-document references), not fiscal
validation.
"""
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APT = ROOT / "scripts" / "apt"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


org = load("pec_organizer", APT / "pec_organizer.py")
sdi = load("sdi_receipts", APT / "sdi_receipts.py")
pack_mod = load("document_pack", APT / "document_pack.py")
exports = load("pack_exports", APT / "pack_exports.py")
stub_mod = load("test_document_pack", ROOT / "tests/apt/test_document_pack.py")
StubPaperless = stub_mod.StubPaperless

PF_PACK = json.loads((APT / "packs/personal-finance.pack.json").read_text())
APT_PACK = json.loads(
    (APT / "packs/apt-document-intelligence.pack.json").read_text())

INVOICE_XML = (
    "<FatturaElettronica xmlns=\"http://ivaservizi.agenziaentrate.gov.it"
    "/docs/xsd/fatture/v1.2\">"
    "<FatturaElettronicaHeader>"
    "<CedentePrestatore><DatiAnagrafici><Anagrafica>"
    "<Denominazione>ACME Synthetic SRL</Denominazione></Anagrafica>"
    "</DatiAnagrafici></CedentePrestatore>"
    "<CessionarioCommittente><DatiAnagrafici><Anagrafica>"
    "<Denominazione>Cliente Synthetic SPA</Denominazione></Anagrafica>"
    "</DatiAnagrafici></CessionarioCommittente>"
    "</FatturaElettronicaHeader>"
    "<FatturaElettronicaBody><DatiGenerali>"
    "<DatiGeneraliDocumento><TipoDocumento>{tipo}</TipoDocumento>"
    "<Numero>{numero}</Numero><Data>2026-01-01</Data>"
    "<TotaleDocumento>122.00</TotaleDocumento></DatiGeneraliDocumento>"
    "<DatiFattureCollegate><IdDocumento>{linked}</IdDocumento>"
    "<Data>2026-11-01</Data></DatiFattureCollegate>"
    "</DatiGenerali>"
    "<DatiBeniServizi><DettaglioLinee><NumeroLinea>1</NumeroLinea>"
    "<Descrizione>Servizio A</Descrizione>"
    "<PrezzoTotale>100.00</PrezzoTotale></DettaglioLinee></DatiBeniServizi>"
    "<DatiPagamento><DettaglioPagamento>"
    "<ModalitaPagamento>MP05</ModalitaPagamento>"
    "<DataScadenzaPagamento>2026-12-31</DataScadenzaPagamento>"
    "<ImportoPagamento>122.00</ImportoPagamento>"
    "</DettaglioPagamento></DatiPagamento>"
    "</FatturaElettronicaBody></FatturaElettronica>")


def _invoice(tipo="TD01", numero="42", linked="ORD-1"):
    return INVOICE_XML.format(tipo=tipo, numero=numero,
                              linked=linked).encode()


SDI_CONSEGNA = (
    b"<RicevutaConsegna xmlns=\"http://www.fatturapa.gov.it/sdi/"
    b"messaggi/v1.0\"><IdentificativoSdI>777</IdentificativoSdI>"
    b"<NomeFile>b.xml</NomeFile><MessageId>1</MessageId>"
    b"</RicevutaConsegna>")


class PersonalFinancePackDemoTest(unittest.TestCase):
    def test_pack_provisions_on_own_deployment_only(self):
        stub = StubPaperless()
        self.addCleanup(stub.stop)
        other = StubPaperless()
        self.addCleanup(other.stop)
        pack_mod.validate_pack(PF_PACK)
        result = pack_mod.apply_pack(stub.base, "tok", PF_PACK,
                                     expected_tenant="personal")
        self.assertEqual(result["state"], "applied")
        self.assertEqual(stub.names("tags"),
                         ["credit-note", "finance", "invoice", "payment",
                          "sdi-receipt"])
        self.assertEqual(stub.names("document_types"),
                         ["CreditNote", "Invoice"])
        self.assertEqual(stub.names("custom_fields"),
                         ["invoice_number", "payment_reference"])
        self.assertEqual(other.names("tags"), [])
        with self.assertRaises(ValueError):
            pack_mod.apply_pack(other.base, "tok", PF_PACK,
                                expected_tenant="institutional")
        self.assertEqual(other.posts, 0)
        self.assertEqual(other.gets, 0)

    def test_invoice_credit_note_td17_sdi_and_export(self):
        invoice = org.extract_fatturapa_invoice(_invoice())["bodies"][0]
        self.assertEqual(invoice["document"]["numero"], "42")
        self.assertEqual(invoice["document"]["tipo_documento"], "TD01")
        self.assertEqual(invoice["totale_documento"], "122.00")
        self.assertEqual(invoice["payments"][0]["modalita"], "MP05")
        self.assertEqual(invoice["linked_documents"][0]["riferimento_numero"],
                         "ORD-1")

        credit = org.extract_fatturapa_invoice(
            _invoice("TD04", "43", "42"))["bodies"][0]
        self.assertEqual(credit["document"]["tipo_documento"], "TD04")
        self.assertEqual(credit["linked_documents"][0]["riferimento_numero"],
                         "42")

        td17 = org.extract_fatturapa_invoice(
            _invoice("TD17", "44", "42"))["bodies"][0]
        self.assertEqual(td17["document"]["tipo_documento"], "TD17")
        self.assertEqual(td17["linked_documents"][0]["riferimento_numero"],
                         "42")

        record = sdi.parse_sdi_outcome(SDI_CONSEGNA)
        self.assertEqual(record["status"], "delivered")
        corr = sdi.correlate_outcome(
            record, [{"identificativo_sdi": "777", "nome_file": "inv.xml"}])
        self.assertEqual(corr["state"], "matched")

        export = exports.build_finance_export(
            invoice, corr, pack_id=PF_PACK["pack_id"],
            tenant=PF_PACK["tenant_boundary_class"])
        self.assertEqual(export["invoice_number"], "42")
        self.assertEqual(export["payment_reference"], "MP05")
        self.assertEqual(export["sdi_state"], "matched")
        self.assertEqual(export["verification_status"], "pending_human")
        self.assertEqual(export["linked_documents"],
                         invoice["linked_documents"])
        dumped = json.dumps(export, sort_keys=True)
        self.assertEqual(dumped, json.dumps(
            exports.build_finance_export(
                invoice, corr, pack_id=PF_PACK["pack_id"],
                tenant=PF_PACK["tenant_boundary_class"]), sort_keys=True))

    def test_foreign_pdf_invoice_generic_classification(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "foreign.pdf"
            data = b"%PDF-1.4 synthetic foreign invoice\n"
            f.write_bytes(data)
            payload = org.build_generic_payload(str(f), synthetic=True)
            self.assertEqual(payload["kind"], "pdf")
            self.assertEqual(payload["mime"], "application/pdf")
            self.assertEqual(payload["document_type"], "PDF")
            self.assertEqual(payload["title"], "foreign")
            self.assertIn("apt-synthetic", payload["tags"])
            export = exports.build_finance_export(
                {"document": {}, "payments": [], "linked_documents": []},
                {"state": "unmatched"}, pack_id=PF_PACK["pack_id"],
                tenant=PF_PACK["tenant_boundary_class"],
                foreign_pdf_sha256=hashlib.sha256(data).hexdigest())
            self.assertEqual(export["foreign_pdf_sha256"],
                             hashlib.sha256(data).hexdigest())


def _apt_eml(note):
    msg = EmailMessage()
    msg["From"] = "apt@example.test"
    msg["To"] = "suap@example.test"
    msg["Subject"] = "QA-stage6 synthetic PEC"
    msg["Message-ID"] = "<qa-stage6@example.test>"
    msg.set_content("synthetic pec body\n")
    msg.add_attachment(note.encode(), maintype="text", subtype="plain",
                       filename="nota.txt")
    return msg.as_bytes(), msg


class AptPackDemoTest(unittest.TestCase):
    def test_pack_provisions_on_own_deployment_only(self):
        stub = StubPaperless()
        self.addCleanup(stub.stop)
        pack_mod.validate_pack(APT_PACK)
        result = pack_mod.apply_pack(stub.base, "tok", APT_PACK,
                                     expected_tenant="institutional")
        self.assertEqual(result["state"], "applied")
        self.assertEqual(stub.names("document_types"),
                         ["AdministrativeDossier", "PecMessage"])
        self.assertEqual(stub.names("tags"),
                         ["apt", "dossier", "pec", "scia", "suap"])
        self.assertEqual(stub.names("custom_fields"),
                         ["administrative_id", "entity_code"])
        posts, gets = stub.posts, stub.gets
        with self.assertRaises(ValueError):
            pack_mod.apply_pack(stub.base, "tok", APT_PACK,
                                expected_tenant="personal")
        self.assertEqual(stub.posts, posts)
        self.assertEqual(stub.gets, gets)

    def test_pec_provenance_ids_and_dossier_export(self):
        note = ("SUAP practice SUAP-2026-001; SCIA ref SCIA-9; "
                "entities CIN:CIN12345 CIR:CIR999 SIST:code77\n")
        eml, msg = _apt_eml(note)
        parent_id = org._eml_external_id(eml)
        self.assertEqual(parent_id,
                         f"message-id:{str(msg['Message-ID']).strip()}")
        attachments = org._attachments(data=eml)
        self.assertTrue(any(fn == "nota.txt" for fn, _, _ in attachments))

        with tempfile.TemporaryDirectory() as td:
            store = str(Path(td) / "apt-store")
            sources = [{"data": eml, "filename": "pec.eml",
                        "mime_type": "message/rfc822", "source_kind": "email",
                        "system": "pec-organizer",
                        "external_id": parent_id}]
            for idx, (fn, blob, ctype) in enumerate(attachments, 1):
                sources.append({
                    "data": blob, "filename": fn, "mime_type": ctype,
                    "source_kind": org._source_kind_for(
                        org.classify_document(fn)[0]),
                    "system": "pec-organizer",
                    "external_id": f"{parent_id}#att-{idx}"})
            records = org._preserve_sources(store, sources, "institutional")
            self.assertEqual(len(records), 1 + len(attachments))
            self.assertTrue(all(r["outcome"] == "ACCEPT_NEW" for r in records))
            self.assertEqual(org._load_preserved(
                store, records[0]["sha256"]), eml)
            att = next(r for r in records
                       if r["external_id"].endswith("#att-1"))
            self.assertEqual(org._load_preserved(store, att["sha256"]),
                             attachments[0][1])

        registry = {
            "CIN12345": {"kind": "CIN", "name": "Synthetic B&B"},
            "CIR999": {"kind": "CIR", "name": "Synthetic apartment"},
        }
        dossier = exports.build_apt_dossier(
            pack_id=APT_PACK["pack_id"],
            tenant=APT_PACK["tenant_boundary_class"],
            parent_external_id=parent_id, records=records,
            texts_by_filename={fn: blob.decode("utf-8", "replace")
                               for fn, blob, _ in attachments},
            entity_registry=registry)
        self.assertEqual(dossier["administrative_ids"],
                         ["SCIA-9", "SUAP-2026-001"])
        self.assertEqual(dossier["entities"]["CIN12345"]["name"],
                         "Synthetic B&B")
        self.assertEqual(dossier["entities"]["CIR999"]["kind"], "CIR")
        self.assertEqual(dossier["unresolved_entities"], ["code77"])
        self.assertEqual(dossier["provenance"][0]["external_id"], parent_id)
        self.assertTrue(dossier["provenance"][1]["external_id"]
                        .endswith("#att-1"))

    def test_deployments_are_physically_separate(self):
        pf_stub = StubPaperless()
        apt_stub = StubPaperless()
        self.addCleanup(pf_stub.stop)
        self.addCleanup(apt_stub.stop)
        pack_mod.apply_pack(pf_stub.base, "tok", PF_PACK,
                            expected_tenant="personal")
        pack_mod.apply_pack(apt_stub.base, "tok", APT_PACK,
                            expected_tenant="institutional")
        self.assertTrue(set(pf_stub.names("tags"))
                        .isdisjoint(set(apt_stub.names("tags"))))
        self.assertTrue(set(pf_stub.names("document_types"))
                        .isdisjoint(set(apt_stub.names("document_types"))))
        self.assertTrue(set(pf_stub.names("custom_fields"))
                        .isdisjoint(set(apt_stub.names("custom_fields"))))
        # Physical store separation: each deployment's originals are
        # retrievable only from its own store.
        invoice_bytes = _invoice()
        eml_bytes, _msg = _apt_eml("separation probe\n")
        inv_sha = hashlib.sha256(invoice_bytes).hexdigest()
        eml_sha = hashlib.sha256(eml_bytes).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            store_pf = str(Path(td) / "pf-store")
            store_apt = str(Path(td) / "apt-store")
            org._preserve_sources(store_pf, [{
                "data": invoice_bytes, "filename": "fattura.xml",
                "mime_type": "application/xml", "source_kind": "xml",
                "system": "pec-organizer",
                "external_id": f"sha256:{inv_sha}"}], "personal")
            org._preserve_sources(store_apt, [{
                "data": eml_bytes, "filename": "pec.eml",
                "mime_type": "message/rfc822", "source_kind": "email",
                "system": "pec-organizer",
                "external_id": f"sha256:{eml_sha}"}], "institutional")
            self.assertEqual(org._load_preserved(store_pf, inv_sha),
                             invoice_bytes)
            self.assertEqual(org._load_preserved(store_apt, eml_sha),
                             eml_bytes)
            with self.assertRaises(LookupError):
                org._load_preserved(store_pf, eml_sha)
            with self.assertRaises(LookupError):
                org._load_preserved(store_apt, inv_sha)


if __name__ == "__main__":
    unittest.main()
