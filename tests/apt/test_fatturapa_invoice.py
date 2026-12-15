"""FIN-04 (#276): versioned per-body structured FatturaPA invoice model."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APT = ROOT / "scripts" / "apt"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


org = load("pec_organizer_fin04", APT / "pec_organizer.py")

HEADER = ("<FatturaElettronicaHeader>"
          "<CedentePrestatore><DatiAnagrafici>"
          "<IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdFiscaleIVA>"
          "<CodiceFiscale>01234567890</CodiceFiscale>"
          "<Anagrafica><Denominazione>ACME Synthetic SRL</Denominazione></Anagrafica>"
          "<RegimeFiscale>RF01</RegimeFiscale></DatiAnagrafici></CedentePrestatore>"
          "<CessionarioCommittente><DatiAnagrafici>"
          "<IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>09876543210</IdCodice></IdFiscaleIVA>"
          "<CodiceFiscale>09876543210</CodiceFiscale>"
          "<Anagrafica><Denominazione>Cliente Synthetic SPA</Denominazione></Anagrafica>"
          "</DatiAnagrafici></CessionarioCommittente></FatturaElettronicaHeader>")

BODY1 = ("<FatturaElettronicaBody>"
         "<DatiGenerali><DatiGeneraliDocumento>"
         "<TipoDocumento>TD01</TipoDocumento><Divisa>EUR</Divisa>"
         "<Numero>00001</Numero><Data>2026-12-01</Data>"
         "<DatiBollo><BolloVirtuale>SI</BolloVirtuale><ImportoBollo>2.00</ImportoBollo></DatiBollo>"
         "<ImportoTotaleDocumento>122.00</ImportoTotaleDocumento>"
         "<Causale>Vendita synthetic</Causale>"
         "</DatiGeneraliDocumento>"
         "<DatiFattureCollegate><IdDocumento>ORD-1</IdDocumento><Data>2026-11-01</Data></DatiFattureCollegate>"
         "</DatiGenerali>"
         "<DatiBeniServizi>"
         "<DettaglioLinee><NumeroLinea>1</NumeroLinea><Descrizione>Servizio A</Descrizione>"
         "<Quantita>1.00</Quantita><PrezzoUnitario>100.00</PrezzoUnitario>"
         "<PrezzoTotale>100.00</PrezzoTotale>"
         "<AliquotaIVA>22.00</AliquotaIVA></DettaglioLinee>"
         "<DettaglioLinee><NumeroLinea>2</NumeroLinea><Descrizione>Servizio B</Descrizione>"
         "<PrezzoUnitario>1.10</PrezzoUnitario><PrezzoTotale>0.10</PrezzoTotale>"
         "<AliquotaIVA>22.00</AliquotaIVA><Natura>N6.4</Natura></DettaglioLinee>"
         "<DatiRiepilogo><AliquotaIVA>22.00</AliquotaIVA>"
         "<ImponibileImporto>100.00</ImponibileImporto><Imposta>22.00</Imposta></DatiRiepilogo>"
         "<DatiRiepilogo><AliquotaIVA>0.00</AliquotaIVA><Natura>N2.1</Natura>"
         "<ImponibileImporto>0.10</ImponibileImporto><Imposta>0.00</Imposta></DatiRiepilogo>"
         "</DatiBeniServizi>"
         "<DatiPagamento><DettaglioPagamento>"
         "<ModalitaPagamento>MP05</ModalitaPagamento>"
         "<DataScadenzaPagamento>2026-12-31</DataScadenzaPagamento>"
         "<ImportoPagamento>122.00</ImportoPagamento>"
         "</DettaglioPagamento></DatiPagamento>"
         "<Allegati><NomeAttachment>all.xlsx</NomeAttachment>"
         "<DescrizioneAttachment>Allegato synthetic</DescrizioneAttachment></Allegati>"
         "</FatturaElettronicaBody>")

VALID = ("<FatturaElettronica>" + HEADER + BODY1 + "</FatturaElettronica>").encode()

# FIN-05 simplified (VFSM10 1.0.2 verified from pinned XSD): same
# Header/Body element names, but CedentePrestatore carries
# IdFiscaleIVA/CodiceFiscale/Denominazione/RegimeFiscale directly (no
# DatiAnagrafici/Anagrafica), CessionarioCommittente carries
# IdentificativiFiscali + AltriDatiIdentificativi, DatiGeneraliDocumento
# has TipoDocumento(TD07)/Divisa/Data/Numero/BolloVirtuale only (no
# Causale/ImportoTotaleDocumento), and DatiBeniServizi is
# Descrizione/Importo/DatiIVA{Imposta,Aliquota}/Natura (no
# DettaglioLinee/DatiRiepilogo/DatiPagamento).
SIMPLE_HEADER = ("<FatturaElettronicaHeader>"
                 "<DatiTrasmissione><IdTrasmittente><IdPaese>IT</IdPaese>"
                 "<IdCodice>01234567890</IdCodice></IdTrasmittente>"
                 "<ProgressivoInvio>00007</ProgressivoInvio>"
                 "<FormatoTrasmissione>FSM10</FormatoTrasmissione>"
                 "<CodiceDestinatario>XXXXXXX</CodiceDestinatario></DatiTrasmissione>"
                 "<CedentePrestatore><IdFiscaleIVA><IdPaese>IT</IdPaese>"
                 "<IdCodice>01234567890</IdCodice></IdFiscaleIVA>"
                 "<CodiceFiscale>01234567890</CodiceFiscale>"
                 "<Denominazione>ACME Simplified SRL</Denominazione>"
                 "<Sede><Indirizzo>Via Roma</Indirizzo><CAP>00100</CAP>"
                 "<Comune>Roma</Comune><Nazione>IT</Nazione></Sede>"
                 "<RegimeFiscale>RF19</RegimeFiscale></CedentePrestatore>"
                 "<CessionarioCommittente><IdentificativiFiscali>"
                 "<IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>09876543210</IdCodice></IdFiscaleIVA>"
                 "<CodiceFiscale>09876543210</CodiceFiscale></IdentificativiFiscali>"
                 "<AltriDatiIdentificativi><Denominazione>Cliente Simplified SPA</Denominazione>"
                 "<Sede><Indirizzo>Via Milano</Indirizzo><CAP>20100</CAP>"
                 "<Comune>Milano</Comune><Nazione>IT</Nazione></Sede>"
                 "</AltriDatiIdentificativi></CessionarioCommittente>"
                 "</FatturaElettronicaHeader>")
SIMPLE_BODY = ("<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
               "<TipoDocumento>TD07</TipoDocumento><Divisa>EUR</Divisa>"
               "<Data>2026-12-01</Data><Numero>00007</Numero>"
               "<BolloVirtuale>SI</BolloVirtuale></DatiGeneraliDocumento></DatiGenerali>"
               "<DatiBeniServizi><Descrizione>Servizio semplificato</Descrizione>"
               "<Importo>100.00</Importo>"
               "<DatiIVA><Imposta>22.00</Imposta><Aliquota>22.00</Aliquota></DatiIVA>"
               "<Natura>N2.1</Natura></DatiBeniServizi>"
               "<Allegati><NomeAttachment>simpl.pdf</NomeAttachment>"
               "<DescrizioneAttachment>Allegato semplificato</DescrizioneAttachment>"
               "<Attachment>QUJD</Attachment></Allegati>"
               "</FatturaElettronicaBody>")
SIMPLIFIED = ("<FatturaElettronicaSemplificata versione=\"FSM10\">"
              + SIMPLE_HEADER + SIMPLE_BODY
              + "</FatturaElettronicaSemplificata>").encode()
SIMPLIFIED_XSD = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                    "<p:FatturaElettronicaSemplificata "
                    "xmlns:p=\"http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.0\" "
                    "xmlns=\"\" versione=\"FSM10\">" + SIMPLE_HEADER + SIMPLE_BODY
                    + "</p:FatturaElettronicaSemplificata>").encode()


class StructuredInvoiceTest(unittest.TestCase):
    def test_valid_td01_exact(self):
        inv = org.extract_fatturapa_invoice(VALID)
        self.assertEqual(inv["schema_version"], 1)
        self.assertEqual(inv["root"], "FatturaElettronica")
        self.assertEqual(inv["parties"], {
            "supplier": {"name": "ACME Synthetic SRL", "id_paese": "IT",
                         "id_codice": "01234567890", "codice_fiscale": "01234567890",
                         "regime_fiscale": "RF01"},
            "customer": {"name": "Cliente Synthetic SPA", "id_paese": "IT",
                         "id_codice": "09876543210", "codice_fiscale": "09876543210"},
        })
        self.assertEqual(len(inv["bodies"]), 1)
        b = inv["bodies"][0]
        self.assertEqual(b["index"], 0)
        self.assertNotIn("truncated", b)
        self.assertEqual(b["document"], {
            "tipo_documento": "TD01", "divisa": "EUR", "numero": "00001",
            "data": "2026-12-01", "causale": "Vendita synthetic"})
        self.assertEqual(b["lines"][0], {
            "numero_linea": "1", "descrizione": "Servizio A", "quantita": "1.00",
            "prezzo_unitario": "100.00", "prezzo_totale": "100.00",
            "aliquota_iva": "22.00", "natura": None})
        self.assertEqual(b["lines"][1]["prezzo_totale"], "0.10")
        self.assertEqual(b["lines"][1]["natura"], "N6.4")
        self.assertEqual(b["vat_summary"][0], {
            "aliquota_iva": "22.00", "natura": None,
            "imponibile": "100.00", "imposta": "22.00"})
        self.assertEqual(b["vat_summary"][1]["natura"], "N2.1")
        self.assertEqual(b["totale_documento"], "122.00")
        self.assertEqual(b["payments"], [{
            "modalita": "MP05", "data_scadenza": "2026-12-31",
            "importo_pagamento": "122.00"}])
        self.assertEqual(b["stamp_duty"],
                         {"importo_bollo": "2.00", "bollo_virtuale": "SI"})
        self.assertEqual(b["linked_documents"], [{
            "tipo_documento": None, "riferimento_numero": "ORD-1",
            "riferimento_data": "2026-11-01"}])
        self.assertEqual(b["attachments"], [{
            "nome_attachment": "all.xlsx", "descrizione": "Allegato synthetic"}])

    def test_multi_body_independence(self):
        body1 = ("<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
                 "<TipoDocumento>TD01</TipoDocumento></DatiGeneraliDocumento></DatiGenerali>"
                 "</FatturaElettronicaBody>")
        body2 = ("<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
                 "<TipoDocumento>TD04</TipoDocumento><Numero>00002</Numero>"
                 "<Data>2026-12-02</Data></DatiGeneraliDocumento></DatiGenerali>"
                 "</FatturaElettronicaBody>")
        xml = ("<FatturaElettronica>" + HEADER + body1 + body2 + "</FatturaElettronica>").encode()
        inv = org.extract_fatturapa_invoice(xml)
        self.assertEqual([b["document"]["numero"] for b in inv["bodies"]], [None, "00002"])
        self.assertEqual([b["document"]["data"] for b in inv["bodies"]], [None, "2026-12-02"])
        self.assertEqual(inv["bodies"][0]["stamp_duty"], None)
        self.assertEqual(inv["bodies"][0]["lines"], [])

    def test_missing_vs_zero_and_malformed_numeric(self):
        body = ("<FatturaElettronicaBody><DatiBeniServizi>"
                "<DettaglioLinee><NumeroLinea>1</NumeroLinea><Descrizione>X</Descrizione>"
                "<PrezzoUnitario>abc</PrezzoUnitario><PrezzoTotale>1.10</PrezzoTotale></DettaglioLinee>"
                "<DettaglioLinee><NumeroLinea>2</NumeroLinea><Descrizione>Y</Descrizione>"
                "<Quantita>0.00</Quantita><PrezzoUnitario>2.20</PrezzoUnitario>"
                "<PrezzoTotale>2.20</PrezzoTotale></DettaglioLinee>"
                "</DatiBeniServizi></FatturaElettronicaBody>")
        xml = ("<FatturaElettronica>" + body + "</FatturaElettronica>").encode()
        b = org.extract_fatturapa_invoice(xml)["bodies"][0]
        self.assertIsNone(b["lines"][0]["quantita"])
        self.assertIsNone(b["lines"][0]["prezzo_unitario"])  # malformed -> None, no raise
        self.assertEqual(b["lines"][1]["quantita"], "0.00")
        self.assertEqual(b["totale_documento"], None)  # no invented total
        # literal strings only, no float artifacts
        self.assertEqual([l["prezzo_totale"] for l in b["lines"]], ["1.10", "2.20"])

    def test_decimal_literal_preserved_and_invoice_failure_isolated(self):
        # Byte-literal decimals: leading zeros survive (Decimal validates only).
        body = ("<FatturaElettronicaBody><DatiBeniServizi>"
                "<DettaglioLinee><NumeroLinea>1</NumeroLinea><Descrizione>X</Descrizione>"
                "<PrezzoTotale>001.00</PrezzoTotale></DettaglioLinee>"
                "</DatiBeniServizi></FatturaElettronicaBody>")
        xml = ("<FatturaElettronica>" + body + "</FatturaElettronica>").encode()
        line = org.extract_fatturapa_invoice(xml)["bodies"][0]["lines"][0]
        self.assertEqual(line["prezzo_totale"], "001.00")
        # A structured-extraction failure must not clobber FIN-02 flat fields.
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "IT01234567890_00001.xml"
            f.write_bytes(VALID)
            orig = org.xml_ingest.extract_fatturapa_invoice
            org.xml_ingest.extract_fatturapa_invoice = lambda data: (_ for _ in ()).throw(RuntimeError("boom"))
            try:
                info = org.xml_first_info(str(f))
            finally:
                org.xml_ingest.extract_fatturapa_invoice = orig
            self.assertEqual(info["fields"]["numero"], "00001")
            self.assertNotIn("invoice", info)
            self.assertEqual(info.get("invoice_error"), "structured_extraction_failed")

    def test_generic_root(self):
        self.assertEqual(org.extract_fatturapa_invoice(b"<Recipe><N>1</N></Recipe>"),
                         {"schema_version": 1, "root": "Recipe", "bodies": []})

    def test_cap_truncation_explicit(self):
        line = ("<DettaglioLinee><NumeroLinea>1</NumeroLinea>"
                "<Descrizione>X</Descrizione></DettaglioLinee>")
        body = ("<FatturaElettronicaBody><DatiBeniServizi>" + line * 501 +
                "</DatiBeniServizi></FatturaElettronicaBody>")
        xml = ("<FatturaElettronica>" + body + "</FatturaElettronica>").encode()
        # Default XML_MAX_ELEMENTS=500 binds first; raise it to reach the
        # per-body 500-entry cap this test exercises. Stage-4 seam: the
        # constant now lives in fatturapa_extract (org re-exports a copy),
        # so patch the defining module.
        old = org.fatturapa_extract.XML_MAX_ELEMENTS
        org.fatturapa_extract.XML_MAX_ELEMENTS = 100000
        try:
            b = org.extract_fatturapa_invoice(xml)["bodies"][0]
        finally:
            org.fatturapa_extract.XML_MAX_ELEMENTS = old
        self.assertEqual(len(b["lines"]), 500)
        self.assertEqual(b.get("truncated"), True)

    def test_integration_flat_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "IT01234567890_00001.xml"
            f.write_bytes(VALID)
            info = org.xml_first_info(str(f))
            self.assertEqual(info["fields"]["cedente"], "ACME Synthetic SRL")
            self.assertEqual(info["invoice"]["bodies"][0]["document"]["numero"], "00001")
            self.assertIn("bodies_structured: 1", info["derivative_text"])
            payload = org.build_xml_payload(str(f), info=info)
            self.assertEqual(payload["xml_first"]["invoice"], info["invoice"])
            self.assertEqual(payload["xml_first"]["fields"]["numero"], "00001")
            self.assertEqual(payload["xml_first"]["fields"]["tipo_documento"], "TD01")

    def test_simplified_exact(self):
        inv = org.extract_fatturapa_invoice(SIMPLIFIED)
        self.assertEqual(inv["root"], "FatturaElettronicaSemplificata")
        self.assertEqual(inv["parties"], {
            "supplier": {"name": "ACME Simplified SRL", "id_paese": "IT",
                         "id_codice": "01234567890", "codice_fiscale": "01234567890",
                         "regime_fiscale": "RF19"},
            "customer": {"name": "Cliente Simplified SPA", "id_paese": "IT",
                         "id_codice": "09876543210", "codice_fiscale": "09876543210"},
        })
        self.assertEqual(len(inv["bodies"]), 1)
        b = inv["bodies"][0]
        # Absent in simplified schema: causale/total -> explicit None.
        self.assertEqual(b["document"], {
            "tipo_documento": "TD07", "divisa": "EUR", "numero": "00007",
            "data": "2026-12-01", "causale": None})
        self.assertIsNone(b["totale_documento"])
        self.assertEqual(b["lines"], [{
            "numero_linea": None, "descrizione": "Servizio semplificato",
            "quantita": None, "prezzo_unitario": None, "prezzo_totale": "100.00",
            "aliquota_iva": "22.00", "natura": "N2.1"}])
        self.assertEqual(b["vat_summary"], [{
            "aliquota_iva": "22.00", "natura": "N2.1",
            "imponibile": None, "imposta": "22.00"}])
        self.assertEqual(b["payments"], [])
        self.assertEqual(b["linked_documents"], [])
        self.assertEqual(b["stamp_duty"], {"importo_bollo": None, "bollo_virtuale": "SI"})
        self.assertEqual(b["attachments"], [{
            "nome_attachment": "simpl.pdf", "descrizione": "Allegato semplificato"}])

    def test_simplified_xsd_valid_when_cache_present(self):
        cache = APT / ".fatturapa-schemas" / "Schema_VFSM10v_1.0.2.xsd"
        if not cache.exists():
            self.skipTest("schema cache absent (run fetch_fatturapa_schemas.py)")
        xsdmod = load("fatturapa_xsd_fin05", APT / "fatturapa_xsd.py")
        r = xsdmod.validate_fatturapa_xsd(
            SIMPLIFIED_XSD, "FatturaElettronicaSemplificata",
            "http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.0")
        self.assertEqual(r["xsd_status"], "valid", r)

    def test_td04_and_td17_td19_rf19(self):
        for td in ("TD04", "TD17", "TD19"):
            xml = VALID.replace(b"TD01", td.encode())
            self.assertEqual(org.extract_fatturapa_invoice(xml)["bodies"][0]["document"]["tipo_documento"], td)
            self.assertEqual(org.extract_xml_fields(xml)["tipo_documento"], td)
        xml19 = VALID.replace(b"TD01", b"TD19").replace(b"RF01", b"RF19")
        self.assertEqual(org.extract_fatturapa_invoice(xml19)["parties"]["supplier"]["regime_fiscale"], "RF19")
        self.assertEqual(org.extract_xml_fields(xml19)["regime_fiscale"], "RF19")

    def test_multi_vat_exact_and_attachment_ref(self):
        b = org.extract_fatturapa_invoice(VALID)["bodies"][0]
        self.assertEqual(len(b["vat_summary"]), 2)
        self.assertEqual(b["vat_summary"][1], {
            "aliquota_iva": "0.00", "natura": "N2.1",
            "imponibile": "0.10", "imposta": "0.00"})
        self.assertEqual(b["attachments"][0]["nome_attachment"], "all.xlsx")

    def test_generic_root_no_invoice_key(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "r.xml"
            f.write_text("<Recipe/>")
            info = org.xml_first_info(str(f))
            self.assertNotIn("invoice", info)


class DerivativeRepresentationTest(unittest.TestCase):
    """FIN-06 (#280): structured invoice sections in the PDF derivative."""

    def _info(self, data):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "fattura.xml"
            f.write_bytes(data)
            return org.xml_first_info(str(f))

    @staticmethod
    def _scalars(node):
        if isinstance(node, dict):
            for v in node.values():
                yield from DerivativeRepresentationTest._scalars(v)
        elif isinstance(node, list):
            for v in node:
                yield from DerivativeRepresentationTest._scalars(v)
        elif isinstance(node, str):
            yield node

    def test_rich_ordinary_no_loss_sweep(self):
        info = self._info(VALID)
        text = info["derivative_text"]
        for needle in ("Servizio A", "Servizio B", "22.00", "N6.4", "N2.1",
                       "100.00", "0.10", "122.00", "MP05", "2026-12-31",
                       "2.00", "bollo_virtuale=SI", "all.xlsx",
                       "Allegato synthetic", "EUR", "ORD-1", "2026-11-01",
                       "supplier: ACME Synthetic SRL",
                       "supplier_id: IT01234567890",
                       "customer: Cliente Synthetic SPA",
                       "customer_id: IT09876543210",
                       "body 0: TD01 00001 del 2026-12-01",
                       "divisa: EUR", "totale_documento: 122.00"):
            self.assertIn(needle, text)
        # Real no-loss proof: every non-None string scalar of the model
        # (values, not keys) appears verbatim in the derivative text.
        for scalar in self._scalars(info["invoice"]):
            self.assertIn(scalar, text, scalar)
        self.assertNotIn("None", text)

    def test_multi_body_never_merged(self):
        def body(numero, desc, causale):
            return ("<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
                    f"<TipoDocumento>TD01</TipoDocumento><Numero>{numero}</Numero>"
                    f"<Data>2026-12-01</Data><Causale>{causale}</Causale>"
                    "</DatiGeneraliDocumento></DatiGenerali>"
                    "<DatiBeniServizi><DettaglioLinee><NumeroLinea>1</NumeroLinea>"
                    f"<Descrizione>{desc}</Descrizione><PrezzoTotale>10.00</PrezzoTotale>"
                    "</DettaglioLinee></DatiBeniServizi></FatturaElettronicaBody>")
        xml = ("<FatturaElettronica>" + HEADER + body("00001", "Primo corpo", "Causale uno")
               + body("00002", "Secondo corpo", "Causale due")
               + "</FatturaElettronica>").encode()
        text = self._info(xml)["derivative_text"]
        for needle in ("body 0:", "body 1:", "00001", "00002", "Primo corpo",
                       "Secondo corpo", "Causale uno", "Causale due"):
            self.assertIn(needle, text)
        self.assertNotIn("None", text)

    def test_simplified_derivative(self):
        text = self._info(SIMPLIFIED)["derivative_text"]
        self.assertIn("supplier: ACME Simplified SRL", text)
        self.assertIn("customer: Cliente Simplified SPA", text)
        self.assertIn("Servizio semplificato", text)
        self.assertIn("100.00", text)
        self.assertIn("22.00", text)
        self.assertIn("simpl.pdf", text)
        self.assertNotIn("None", text)

    def test_determinism_and_xsd_line(self):
        first = self._info(VALID)
        second = self._info(VALID)
        self.assertEqual(first["derivative_bytes"], second["derivative_bytes"])
        self.assertEqual(first["derivative_text"], second["derivative_text"])
        status = first["xsd"]["xsd_status"]
        self.assertIn(f"xsd_status: {status}", first["derivative_text"])
        if first["xsd"].get("schema_file"):
            self.assertIn(f"xsd_schema: {first['xsd']['schema_file']}",
                          first["derivative_text"])

    def test_unicode_limit_pinned(self):
        # cp1252 has no U+2192: derivative_text keeps it, the PDF text
        # layer replaces it (documented limit, FIN-06 audit note).
        data = VALID.replace(b"Servizio A", "Servizio \u2192 A".encode())
        info = self._info(data)
        self.assertIn("\u2192", info["derivative_text"])
        self.assertNotIn("\u2192".encode(), info["derivative_bytes"])
        self.assertIn(b"Servizio ? A", info["derivative_bytes"])
        # Full fidelity survives in the structured JSON payload.
        self.assertIn("\u2192", info["invoice"]["bodies"][0]["lines"][0]["descrizione"])


if __name__ == "__main__":
    unittest.main()
