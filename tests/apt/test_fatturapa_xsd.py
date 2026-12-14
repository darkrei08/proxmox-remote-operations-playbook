"""FIN-03 (#274): offline XSD validation for FatturaPA roots.

Cache-guarded tests skip on a clean checkout (schemas are fetched,
not vendored: licence UNCLEAR, see fatturapa_schemas.json). The
not_checked paths run everywhere without network or cache.
"""
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
APT = ROOT / "scripts" / "apt"
NS12 = "http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2"
NS10 = "http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.0"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


xsd = load("fatturapa_xsd", APT / "fatturapa_xsd.py")
org = load("pec_organizer_under_xsd_test", APT / "pec_organizer.py")
MANIFEST = json.loads((APT / "fatturapa_schemas.json").read_text())
CACHE = APT / ".fatturapa-schemas"


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cache_ok():
    try:
        return all((CACHE / s["file"]).exists()
                   and _sha(CACHE / s["file"]) == s["sha256"]
                   for s in MANIFEST["schemas"])
    except Exception:
        return False


HAS_CACHE = cache_ok()
try:
    import lxml  # noqa: F401
    HAS_LXML = True
except Exception:
    HAS_LXML = False

VALID_XML = """<?xml version="1.0" encoding="UTF-8"?>
<p:FatturaElettronica xmlns:p="http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2" xmlns="" versione="FPR12">
<FatturaElettronicaHeader>
<DatiTrasmissione><IdTrasmittente><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdTrasmittente><ProgressivoInvio>00001</ProgressivoInvio><FormatoTrasmissione>FPR12</FormatoTrasmissione><CodiceDestinatario>XXXXXXX</CodiceDestinatario></DatiTrasmissione>
<CedentePrestatore><DatiAnagrafici><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdFiscaleIVA><Anagrafica><Denominazione>ACME SRL</Denominazione></Anagrafica><RegimeFiscale>RF01</RegimeFiscale></DatiAnagrafici><Sede><Indirizzo>Via Roma</Indirizzo><CAP>00100</CAP><Comune>Roma</Comune><Nazione>IT</Nazione></Sede></CedentePrestatore>
<CessionarioCommittente><DatiAnagrafici><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>09876543210</IdCodice></IdFiscaleIVA><Anagrafica><Denominazione>Cliente SPA</Denominazione></Anagrafica></DatiAnagrafici><Sede><Indirizzo>Via Milano</Indirizzo><CAP>20100</CAP><Comune>Milano</Comune><Nazione>IT</Nazione></Sede></CessionarioCommittente>
</FatturaElettronicaHeader>
<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento><TipoDocumento>TD01</TipoDocumento><Divisa>EUR</Divisa><Data>2026-12-01</Data><Numero>00001</Numero><ImportoTotaleDocumento>122.00</ImportoTotaleDocumento></DatiGeneraliDocumento></DatiGenerali>
<DatiBeniServizi><DettaglioLinee><NumeroLinea>1</NumeroLinea><Descrizione>Servizio</Descrizione><PrezzoUnitario>100.00</PrezzoUnitario><PrezzoTotale>100.00</PrezzoTotale><AliquotaIVA>22.00</AliquotaIVA></DettaglioLinee><DatiRiepilogo><AliquotaIVA>22.00</AliquotaIVA><ImponibileImporto>100.00</ImponibileImporto><Imposta>22.00</Imposta></DatiRiepilogo></DatiBeniServizi>
</FatturaElettronicaBody></p:FatturaElettronica>
"""
SIMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<p:FatturaElettronicaSemplificata xmlns:p="http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.0" xmlns="" versione="FSM10">
<FatturaElettronicaHeader>
<DatiTrasmissione><IdTrasmittente><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdTrasmittente><ProgressivoInvio>00001</ProgressivoInvio><FormatoTrasmissione>FSM10</FormatoTrasmissione><CodiceDestinatario>XXXXXXX</CodiceDestinatario></DatiTrasmissione>
<CedentePrestatore><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>01234567890</IdCodice></IdFiscaleIVA><Denominazione>ACME SRL</Denominazione><Sede><Indirizzo>Via Roma</Indirizzo><CAP>00100</CAP><Comune>Roma</Comune><Nazione>IT</Nazione></Sede><RegimeFiscale>RF01</RegimeFiscale></CedentePrestatore>
<CessionarioCommittente><IdentificativiFiscali><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>09876543210</IdCodice></IdFiscaleIVA></IdentificativiFiscali></CessionarioCommittente>
</FatturaElettronicaHeader>
<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento><TipoDocumento>TD07</TipoDocumento><Divisa>EUR</Divisa><Data>2026-12-01</Data><Numero>00001</Numero></DatiGeneraliDocumento></DatiGenerali>
<DatiBeniServizi><Descrizione>Servizio</Descrizione><Importo>100.00</Importo><DatiIVA><Aliquota>22.00</Aliquota></DatiIVA></DatiBeniServizi>
</FatturaElettronicaBody></p:FatturaElettronicaSemplificata>
"""


class NotCheckedPathsTest(unittest.TestCase):
    @unittest.skipIf(not HAS_LXML, "lxml absent: validator reports lxml_unavailable first")
    def test_missing_schema_is_not_checked(self):
        with tempfile.TemporaryDirectory() as td:
            r = xsd.validate_fatturapa_xsd(VALID_XML.encode(), "FatturaElettronica", NS12,
                                           schemas_dir=Path(td))
        self.assertEqual(r["xsd_status"], "not_checked")
        self.assertEqual(r["reason"], "schema_unavailable")

    @unittest.skipIf(not HAS_LXML, "lxml absent: validator reports lxml_unavailable first")
    def test_hash_mismatch_is_not_checked(self):
        pin = next(s for s in MANIFEST["schemas"] if s.get("root") == "FatturaElettronica")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / pin["file"]).write_bytes(b"bogus")
            r = xsd.validate_fatturapa_xsd(VALID_XML.encode(), "FatturaElettronica", NS12,
                                           schemas_dir=Path(td))
        self.assertEqual(r["reason"], "schema_hash_mismatch")
        self.assertEqual(r["xsd_status"], "not_checked")

    @unittest.skipIf(not HAS_LXML, "lxml absent: validator reports lxml_unavailable first")
    @unittest.skipIf(not HAS_CACHE, "schema cache absent (clean checkout): fetch pins first")
    def test_xmldsig_hash_mismatch_is_not_checked(self):
        # Regression (independent review PR #275): a corrupted xmldsig pin
        # must yield not_checked/schema_hash_mismatch, never a verdict.
        pin = next(s for s in MANIFEST["schemas"] if s.get("root") == "FatturaElettronica")
        xpin = next(s for s in MANIFEST["schemas"] if s.get("kind") == "xmldsig")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / pin["file"]).write_bytes((CACHE / pin["file"]).read_bytes())
            (Path(td) / xpin["file"]).write_bytes(b"bogus xmldsig")
            r = xsd.validate_fatturapa_xsd(VALID_XML.encode(), "FatturaElettronica", NS12,
                                           schemas_dir=Path(td))
        self.assertEqual(r["xsd_status"], "not_checked")
        self.assertEqual(r["reason"], "schema_hash_mismatch")

    def test_unsupported_root(self):
        r = xsd.validate_fatturapa_xsd(b"<Recipe/>", "Recipe", "", schemas_dir=Path("/nonexistent"))
        self.assertEqual(r["xsd_status"], "unsupported_root")

    @unittest.skipIf(not HAS_LXML, "lxml absent")
    def test_malformed_is_not_xsd_invalid(self):
        r = xsd.validate_fatturapa_xsd(b"<not-closed>", "FatturaElettronica", NS12,
                                       schemas_dir=Path("/nonexistent"))
        self.assertFalse(r["wellformed"])
        self.assertEqual(r["reason"], "malformed_xml")
        self.assertNotEqual(r["xsd_status"], "invalid")

    def test_lxml_unavailable_is_not_checked(self):
        with mock.patch.dict(sys.modules, {"lxml": None, "lxml.etree": None}):
            r = xsd.validate_fatturapa_xsd(VALID_XML.encode(), "FatturaElettronica", NS12,
                                           schemas_dir=CACHE)
        self.assertEqual(r["xsd_status"], "not_checked")
        self.assertEqual(r["reason"], "lxml_unavailable")


@unittest.skipUnless(HAS_CACHE and HAS_LXML, "schema cache absent (run fetch_fatturapa_schemas.py)")
class CachedValidationTest(unittest.TestCase):
    def test_valid_ordinary(self):
        r = xsd.validate_fatturapa_xsd(VALID_XML.encode(), "FatturaElettronica", NS12)
        self.assertEqual(r["xsd_status"], "valid", r)
        self.assertEqual(r["schema_file"], "Schema_VFPR12_v1.2.3.xsd")

    def test_invalid_ordinary_enum(self):
        bad = VALID_XML.replace("TD01", "TD99").encode()
        r = xsd.validate_fatturapa_xsd(bad, "FatturaElettronica", NS12)
        self.assertEqual(r["xsd_status"], "invalid")
        self.assertTrue(r["errors"])
        self.assertTrue(r["wellformed"])

    def test_valid_simplified_dispatch(self):
        r = xsd.validate_fatturapa_xsd(SIMPLE_XML.encode(), "FatturaElettronicaSemplificata", NS10)
        self.assertEqual(r["xsd_status"], "valid", r)
        self.assertIn("VFSM10", r["schema_file"])

    def test_invalid_simplified_dispatch(self):
        bad = SIMPLE_XML.replace("TD07", "TD01").encode()
        r = xsd.validate_fatturapa_xsd(bad, "FatturaElettronicaSemplificata", NS10)
        self.assertEqual(r["xsd_status"], "invalid")

    def test_integration_valid_and_payload(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "IT01234567890_00001.xml"
            f.write_text(VALID_XML)
            info = org.xml_first_info(str(f))
            self.assertEqual(info["xsd"]["xsd_status"], "valid")
            self.assertIn("xsd_status: valid", info["derivative_text"])
            self.assertIn("xsd_schema: Schema_VFPR12_v1.2.3.xsd", info["derivative_text"])
            payload = org.build_xml_payload(str(f), info=info)
            self.assertEqual(payload["xml_first"]["xsd"]["xsd_status"], "valid")

    def test_integration_invalid_is_advisory(self):
        bad = VALID_XML.replace("TD01", "TD99")
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "IT01234567890_00001.xml"
            f.write_text(bad)
            info = org.xml_first_info(str(f))
            self.assertEqual(info["xsd"]["xsd_status"], "invalid")
            self.assertEqual(info["fields"]["numero"], "00001")

    def test_integration_generic_root_has_no_xsd(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "recipe.xml"
            f.write_text("<Recipe><Numero>5</Numero></Recipe>")
            info = org.xml_first_info(str(f))
            self.assertNotIn("xsd", info)
            self.assertNotIn("xsd", org.build_xml_payload(str(f), info=info)["xml_first"])


if __name__ == "__main__":
    unittest.main()
