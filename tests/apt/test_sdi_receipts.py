"""FIN-07 (#282): SdI outcome receipt parsing, correlation, XSD verdict.

Parser fixtures omit the (XSD-required) ds:Signature except where
signature presence is under test; a structurally valid minimal
signature fixture drives the cache-guarded XSD-valid test. Harness
pattern mirrors test_fatturapa_xsd.py: cache-guarded tests skip on a
clean checkout (schemas fetched, never vendored).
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
NS = "http://www.fatturapa.gov.it/sdi/messaggi/v1.0"
DSNS = "http://www.w3.org/2000/09/xmldsig#"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


sdi = load("sdi_receipts", APT / "sdi_receipts.py")
MANIFEST = json.loads((APT / "fatturapa_schemas.json").read_text())
CACHE = APT / ".fatturapa-schemas"


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cache_ok():
    try:
        return all((CACHE / s["file"]).exists() and _sha(CACHE / s["file"]) == s["sha256"]
                   for s in MANIFEST["schemas"])
    except Exception:
        return False


HAS_CACHE = cache_ok()
try:
    import lxml  # noqa: F401
    HAS_LXML = True
except Exception:
    HAS_LXML = False

SIG = ('<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">'
       '<ds:SignedInfo>'
       '<ds:CanonicalizationMethod Algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315"/>'
       '<ds:SignatureMethod Algorithm="http://www.w3.org/2000/09/xmldsig#rsa-sha1"/>'
       '<ds:Reference URI=""><ds:Transforms>'
       '<ds:Transform Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>'
       '</ds:Transforms>'
       '<ds:DigestMethod Algorithm="http://www.w3.org/2000/09/xmldsig#sha1"/>'
       '<ds:DigestValue>AAAA</ds:DigestValue></ds:Reference></ds:SignedInfo>'
       '<ds:SignatureValue>AAAA</ds:SignatureValue>'
       '<ds:KeyInfo><ds:X509Data><ds:X509Certificate>AAAA</ds:X509Certificate>'
       '</ds:X509Data></ds:KeyInfo></ds:Signature>')


def wrap(root, body, extra_attrs='versione="1.0"'):
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<p:{root} xmlns:p="{NS}" xmlns="" {extra_attrs}>{body}</p:{root}>')


CONSEGNA_BODY = (
    "<IdentificativoSdI>12345</IdentificativoSdI>"
    "<NomeFile>IT01234567890_00001.xml</NomeFile>"
    "<DataOraRicezione>2026-01-02T03:04:05</DataOraRicezione>"
    "<DataOraConsegna>2026-01-02T04:05:06</DataOraConsegna>"
    "<Destinatario><Codice>XXXXXXX</Codice><Descrizione>PA Cliente</Descrizione></Destinatario>"
    "<RiferimentoArchivio><IdentificativoSdI>999</IdentificativoSdI>"
    "<NomeFile>arch.xml</NomeFile></RiferimentoArchivio>"
    "<MessageId>msg-1</MessageId>")
CONSEGNA = wrap("RicevutaConsegna", CONSEGNA_BODY)
CONSEGNA_SIGNED = wrap("RicevutaConsegna", CONSEGNA_BODY + SIG)

SCARTO = wrap("NotificaScarto",
              "<IdentificativoSdI>222</IdentificativoSdI>"
              "<NomeFile>IT01234567890_00002.xml</NomeFile>"
              "<DataOraRicezione>2026-01-02T03:04:05</DataOraRicezione>"
              "<ListaErrori>"
              "<Errore><Codice>00400</Codice><Descrizione>Errore uno</Descrizione></Errore>"
              "<Errore><Codice>00401</Codice><Descrizione>Errore due</Descrizione></Errore>"
              "</ListaErrori><MessageId>msg-2</MessageId>")

MANCATA = wrap("NotificaMancataConsegna",
               "<IdentificativoSdI>333</IdentificativoSdI>"
               "<NomeFile>IT01234567890_00003.xml</NomeFile>"
               "<DataOraRicezione>2026-01-02T03:04:05</DataOraRicezione>"
               "<MessageId>msg-3</MessageId>")


def esito_xml(esito_inner):
    return wrap("NotificaEsito",
                "<IdentificativoSdI>444</IdentificativoSdI>"
                "<NomeFile>IT01234567890_00004.xml</NomeFile>"
                f"<EsitoCommittente>{esito_inner}</EsitoCommittente>"
                "<MessageId>msg-4</MessageId>")


ATTESTAZIONE = wrap("AttestazioneTrasmissioneFattura",
                    "<IdentificativoSdI>555</IdentificativoSdI>"
                    "<NomeFile>IT01234567890_00005.xml</NomeFile>"
                    "<DataOraRicezione>2026-01-02T03:04:05</DataOraRicezione>"
                    "<Destinatario><Codice>YYYYYYY</Codice>"
                    "<Descrizione>PA Destinataria</Descrizione></Destinatario>"
                    "<MessageId>msg-5</MessageId>"
                    "<HashFileOriginale>abc123hash</HashFileOriginale>")

DECORRENZA = wrap("NotificaDecorrenzaTermini",
                  "<IdentificativoSdI>666</IdentificativoSdI>"
                  "<NomeFile>IT01234567890_00006.xml</NomeFile>"
                  "<MessageId>msg-6</MessageId>")


class ParseOutcomesTest(unittest.TestCase):
    def test_ricevuta_consegna_exact(self):
        data = CONSEGNA.encode()
        r = sdi.parse_sdi_outcome(data)
        self.assertEqual(r["schema_version"], 1)
        self.assertEqual(r["root"], "RicevutaConsegna")
        self.assertEqual(r["namespace"], NS)
        self.assertEqual(r["outcome_type"], "RicevutaConsegna")
        self.assertEqual(r["status"], "delivered")
        self.assertEqual(r["identificativo_sdi"], "12345")
        self.assertEqual(r["nome_file"], "IT01234567890_00001.xml")
        self.assertEqual(r["data_ora_ricezione"], "2026-01-02T03:04:05")
        self.assertEqual(r["data_ora_consegna"], "2026-01-02T04:05:06")
        self.assertEqual(r["destinatario_codice"], "XXXXXXX")
        self.assertEqual(r["destinatario_descrizione"], "PA Cliente")
        self.assertEqual(r["message_id"], "msg-1")
        self.assertEqual(r["errors"], [])
        self.assertIsNone(r["esito_committente"])
        self.assertIsNone(r["hash_file_originale"])
        self.assertEqual(r["riferimento_file"],
                         {"identificativo_sdi": "999", "nome_file": "arch.xml"})
        self.assertFalse(r["signature_present"])
        self.assertEqual(r["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(r["size"], len(data))

    def test_notifica_scarto_errors_exact(self):
        r = sdi.parse_sdi_outcome(SCARTO.encode())
        self.assertEqual(r["outcome_type"], "NotificaScarto")
        self.assertEqual(r["status"], "rejected_by_sdi")
        self.assertEqual(r["errors"],
                         [{"codice": "00400", "descrizione": "Errore uno"},
                          {"codice": "00401", "descrizione": "Errore due"}])
        self.assertIsNone(r["data_ora_consegna"])
        self.assertIsNone(r["destinatario_codice"])

    def test_mancata_consegna(self):
        r = sdi.parse_sdi_outcome(MANCATA.encode())
        self.assertEqual(r["status"], "delivery_impossible_temporary")
        self.assertEqual(r["identificativo_sdi"], "333")
        self.assertEqual(r["message_id"], "msg-3")

    def test_esito_ec01_ec02_unknown_missing(self):
        base = "<IdentificativoSdI>444</IdentificativoSdI>"
        r1 = sdi.parse_sdi_outcome(esito_xml(
            base + "<Esito>EC01</Esito><Descrizione>ok</Descrizione>").encode())
        self.assertEqual(r1["status"], "accepted_by_pa_customer")
        self.assertEqual(r1["esito_committente"],
                         {"identificativo_sdi": "444", "esito": "EC01",
                          "descrizione": "ok"})
        r2 = sdi.parse_sdi_outcome(esito_xml(base + "<Esito>EC02</Esito>").encode())
        self.assertEqual(r2["status"], "rejected_by_pa_customer")
        self.assertIsNone(r2["esito_committente"]["descrizione"])
        r3 = sdi.parse_sdi_outcome(esito_xml(base + "<Esito>EC99</Esito>").encode())
        self.assertEqual(r3["status"], "pa_customer_outcome_unknown")
        self.assertEqual(r3["esito_committente"]["esito"], "EC99")
        r4 = sdi.parse_sdi_outcome(esito_xml(base).encode())
        self.assertEqual(r4["status"], "pa_customer_outcome_unknown")

    def test_attestazione_hash(self):
        r = sdi.parse_sdi_outcome(ATTESTAZIONE.encode())
        self.assertEqual(r["status"], "transmission_attested")
        self.assertEqual(r["hash_file_originale"], "abc123hash")
        self.assertEqual(r["destinatario_codice"], "YYYYYYY")

    def test_decorrenza_no_dates_required(self):
        r = sdi.parse_sdi_outcome(DECORRENZA.encode())
        self.assertEqual(r["status"], "deadline_expired_no_outcome")
        self.assertEqual(r["identificativo_sdi"], "666")
        self.assertIsNone(r["data_ora_ricezione"])
        self.assertIsNone(r["data_ora_consegna"])

    def test_signature_present_only_no_trust_keys(self):
        r = sdi.parse_sdi_outcome(CONSEGNA_SIGNED.encode())
        self.assertTrue(r["signature_present"])
        self.assertNotIn("verified", " ".join(r.keys()))
        self.assertNotIn("signature_verified", r)
        # Presence only: a Signature element in the WRONG namespace is absent.
        wrong = CONSEGNA.replace("<MessageId>msg-1</MessageId>",
                                 "<MessageId>msg-1</MessageId>"
                                 '<ds:Signature xmlns:ds="http://example.invalid/x"/>')
        self.assertFalse(sdi.parse_sdi_outcome(wrong.encode())["signature_present"])


class ErrorContractTest(unittest.TestCase):
    def test_malformed_xml_error_record(self):
        data = b"<not-closed>"
        r = sdi.parse_sdi_outcome(data)
        self.assertEqual(r["schema_version"], 1)
        self.assertTrue(r["error"].startswith("malformed_xml"), r)
        self.assertEqual(r["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(r["size"], len(data))
        self.assertNotIn("outcome_type", r)

    def test_doctype_error_record(self):
        data = b'<?xml version="1.0"?><!DOCTYPE RicevutaConsegna [<!ENTITY x "y">]><Recipe/>'
        r = sdi.parse_sdi_outcome(data)
        self.assertTrue(r["error"].startswith("xml_doctype_or_entity_forbidden"), r)

    def test_oversize_error_record(self):
        data = b"<Recipe/>" + b" " * (1024 * 1024)
        r = sdi.parse_sdi_outcome(data)
        self.assertTrue(r["error"].startswith("xml_too_large"), r)
        self.assertEqual(r["size"], len(data))

    def test_b2b_root_unsupported(self):
        xml = ('<RicevutaScarto xmlns="http://ivaservizi.agenziaentrate.gov.it'
               '/docs/xsd/fattura/messaggi/v1.0" versione="1.0">'
               "<IdentificativoSdI>1</IdentificativoSdI></RicevutaScarto>")
        r = sdi.parse_sdi_outcome(xml.encode())
        self.assertEqual(r["outcome_type"], "unsupported_root")
        self.assertEqual(r["status"], "unsupported_root")
        self.assertEqual(r["root"], "RicevutaScarto")
        self.assertIsNone(r["identificativo_sdi"])

    def test_generic_root_unsupported(self):
        r = sdi.parse_sdi_outcome(b"<Recipe/>")
        self.assertEqual(r["outcome_type"], "unsupported_root")
        self.assertEqual(r["status"], "unsupported_root")
        self.assertEqual(r["namespace"], "")

    def test_known_root_wrong_namespace_unsupported(self):
        xml = CONSEGNA.replace(NS, "http://example.invalid/other")
        r = sdi.parse_sdi_outcome(xml.encode())
        self.assertEqual(r["outcome_type"], "unsupported_root")


class CorrelateTest(unittest.TestCase):
    TX = [{"identificativo_sdi": "12345", "nome_file": "a.xml"},
          {"identificativo_sdi": "777", "nome_file": "b.xml"}]

    def test_matched_by_id(self):
        r = sdi.correlate_outcome({"identificativo_sdi": "777", "nome_file": "zz.xml"}, self.TX)
        self.assertEqual(r, {"state": "matched", "basis": "identificativo_sdi", "matches": [1]})

    def test_ambiguous_by_id(self):
        tx = self.TX + [{"identificativo_sdi": "777", "nome_file": "c.xml"}]
        r = sdi.correlate_outcome({"identificativo_sdi": "777"}, tx)
        self.assertEqual(r["state"], "ambiguous")
        self.assertEqual(r["matches"], [1, 2])

    def test_id_miss_no_nome_file_fallback(self):
        # Strict rule: a present id decides; nome_file never rescues a miss.
        r = sdi.correlate_outcome({"identificativo_sdi": "404", "nome_file": "a.xml"}, self.TX)
        self.assertEqual(r, {"state": "unmatched", "basis": "identificativo_sdi", "matches": []})

    def test_nome_file_fallback_unique(self):
        r = sdi.correlate_outcome({"nome_file": "b.xml"}, self.TX)
        self.assertEqual(r, {"state": "matched", "basis": "nome_file", "matches": [1]})

    def test_nome_file_fallback_ambiguous(self):
        tx = [{"nome_file": "dup.xml"}, {"nome_file": "dup.xml"}]
        r = sdi.correlate_outcome({"identificativo_sdi": None, "nome_file": "dup.xml"}, tx)
        self.assertEqual(r["state"], "ambiguous")
        self.assertEqual(r["matches"], [0, 1])

    def test_never_match_on_none_or_empty(self):
        tx = [{"identificativo_sdi": None, "nome_file": None},
              {"identificativo_sdi": "", "nome_file": ""}, {}]
        self.assertEqual(sdi.correlate_outcome({"identificativo_sdi": None, "nome_file": None}, tx),
                         {"state": "unmatched", "basis": None, "matches": []})
        self.assertEqual(sdi.correlate_outcome({}, tx)["state"], "unmatched")
        self.assertEqual(sdi.correlate_outcome({"nome_file": "absent.xml"}, tx),
                         {"state": "unmatched", "basis": "nome_file", "matches": []})


class ManifestPinTest(unittest.TestCase):
    def test_sdi_pin(self):
        pins = [s for s in MANIFEST["schemas"] if s.get("kind") == "sdi_messaggi"]
        self.assertEqual(len(pins), 1)
        pin = pins[0]
        self.assertEqual(pin["file"], "MessaggiTypes_v1.1.xsd")
        self.assertEqual(pin["sha256"],
                         "6885c70b10593a42a1278fd4bb90386fa47b6c62a8557b80c71a1a0bf215ea6d")
        self.assertEqual(pin["bytes"], 14168)
        self.assertEqual(pin["namespace"], NS)
        self.assertIn("RicevutaConsegna", pin["roots"])


class ValidationTest(unittest.TestCase):
    @unittest.skipIf(not HAS_LXML, "lxml absent: validator reports lxml_unavailable first")
    def test_missing_schema_is_not_checked(self):
        with tempfile.TemporaryDirectory() as td:
            r = sdi.validate_sdi_outcome_xsd(CONSEGNA_SIGNED.encode(), "RicevutaConsegna", NS,
                                             schemas_dir=Path(td))
        self.assertEqual(r["xsd_status"], "not_checked")
        self.assertEqual(r["reason"], "schema_unavailable")

    @unittest.skipIf(not HAS_LXML, "lxml absent: validator reports lxml_unavailable first")
    def test_hash_mismatch_is_not_checked(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "MessaggiTypes_v1.1.xsd").write_bytes(b"bogus")
            r = sdi.validate_sdi_outcome_xsd(CONSEGNA_SIGNED.encode(), "RicevutaConsegna", NS,
                                             schemas_dir=Path(td))
        self.assertEqual(r["reason"], "schema_hash_mismatch")
        self.assertEqual(r["xsd_status"], "not_checked")

    @unittest.skipIf(not HAS_LXML, "lxml absent: validator reports lxml_unavailable first")
    @unittest.skipIf(not HAS_CACHE, "schema cache absent (clean checkout): fetch pins first")
    def test_xmldsig_hash_mismatch_is_not_checked(self):
        # Regression mirror (PR #275): corrupted xmldsig pin -> never a verdict.
        xpin = next(s for s in MANIFEST["schemas"] if s.get("kind") == "xmldsig")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "MessaggiTypes_v1.1.xsd").write_bytes(
                (CACHE / "MessaggiTypes_v1.1.xsd").read_bytes())
            (Path(td) / xpin["file"]).write_bytes(b"bogus xmldsig")
            r = sdi.validate_sdi_outcome_xsd(CONSEGNA_SIGNED.encode(), "RicevutaConsegna", NS,
                                             schemas_dir=Path(td))
        self.assertEqual(r["xsd_status"], "not_checked")
        self.assertEqual(r["reason"], "schema_hash_mismatch")

    def test_unsupported_root(self):
        r = sdi.validate_sdi_outcome_xsd(b"<Recipe/>", "Recipe", "", schemas_dir=Path("/nonexistent"))
        self.assertEqual(r["xsd_status"], "unsupported_root")

    @unittest.skipIf(not HAS_LXML, "lxml absent")
    def test_malformed_is_not_xsd_invalid(self):
        r = sdi.validate_sdi_outcome_xsd(b"<not-closed>", "RicevutaConsegna", NS,
                                         schemas_dir=Path("/nonexistent"))
        self.assertFalse(r["wellformed"])
        self.assertEqual(r["reason"], "malformed_xml")
        self.assertNotEqual(r["xsd_status"], "invalid")

    def test_lxml_unavailable_is_not_checked(self):
        with mock.patch.dict(sys.modules, {"lxml": None, "lxml.etree": None}):
            r = sdi.validate_sdi_outcome_xsd(CONSEGNA_SIGNED.encode(), "RicevutaConsegna", NS,
                                             schemas_dir=CACHE)
        self.assertEqual(r["xsd_status"], "not_checked")
        self.assertEqual(r["reason"], "lxml_unavailable")

    @unittest.skipUnless(HAS_CACHE and HAS_LXML, "schema cache absent (run fetch_fatturapa_schemas.py)")
    def test_signed_fixture_valid_unsigned_invalid(self):
        r = sdi.validate_sdi_outcome_xsd(CONSEGNA_SIGNED.encode(), "RicevutaConsegna", NS)
        self.assertEqual(r["xsd_status"], "valid", r)
        self.assertEqual(r["schema_file"], "MessaggiTypes_v1.1.xsd")
        bad = sdi.validate_sdi_outcome_xsd(CONSEGNA.encode(), "RicevutaConsegna", NS)
        self.assertEqual(bad["xsd_status"], "invalid")  # ds:Signature is required


if __name__ == "__main__":
    unittest.main()
