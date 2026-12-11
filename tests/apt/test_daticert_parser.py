"""Tests for the downstream daticert parser prototype (#100, P1-PEC-02).

Uses the committed #101 synthetic fixtures (benchmarks/apt-fixtures/pec/)
plus synthetic variants generated in-test. The module under test is a
DOWNSTREAM prototype (scripts/apt/); the generic layer
(scripts/email/recursive_mime.py) must stay opaque to daticert semantics.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "apt" / "daticert_parser.py"
GENERIC_SCRIPT = ROOT / "scripts" / "email" / "recursive_mime.py"
PEC = ROOT / "benchmarks" / "apt-fixtures" / "pec"
ORIGINAL = PEC / "original.eml"
ACCETTAZIONE = PEC / "accettazione.eml"
CONSEGNA = PEC / "consegna.eml"

ORIGINAL_MESSAGE_ID = "apt-synthetic-original-001@pec.example.invalid"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


daticert_mod = load_module("daticert_parser", SCRIPT)
mime_mod = load_module("recursive_mime_under_test", GENERIC_SCRIPT)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def daticert_xml(tipo="accettazione", riferimento=ORIGINAL_MESSAGE_ID,
                 identificativo="apt-synthetic-acceptance-001@pec.example.invalid",
                 data_ora="2026-12-11T09:01:00+01:00", extra_dati=""):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<postacert xmlns="http://example.invalid/apt-synthetic/daticert/v1" '
        f'tipo="{tipo}" errore="0">\n'
        "  <intestazione>\n"
        f"    <tipoRicevuta>{tipo}</tipoRicevuta>\n"
        f"    <riferimentoMessageId>{riferimento}</riferimentoMessageId>\n"
        f"    <identificativoRicevuta>{identificativo}</identificativoRicevuta>\n"
        '    <erroreSintetico codice="0">nessuno</erroreSintetico>\n'
        "  </intestazione>\n"
        "  <dati>\n"
        "    <mittente>mittente-sintetico@pec.example.invalid</mittente>\n"
        "    <destinatario>suap-sintetico@pec.example.invalid</destinatario>\n"
        "    <gestore>gestore-sintetico.example.invalid</gestore>\n"
        f"    <dataOra>{data_ora}</dataOra>\n"
        f"{extra_dati}"
        "  </dati>\n"
        "</postacert>\n"
    ).encode("utf-8")


def make_receipt_eml(dirpath, name, xml_bytes,
                     message_id="<apt-synthetic-acceptance-001@pec.example.invalid>"):
    msg = EmailMessage()
    msg["From"] = "gestore-sintetico@pec.example.invalid"
    msg["To"] = "mittente-sintetico@pec.example.invalid"
    msg["Subject"] = "Ricevuta sintetica di test"
    msg["Message-ID"] = message_id
    msg.set_content("Notifica sintetica di test.\n")
    msg.add_attachment(xml_bytes, maintype="application", subtype="xml",
                       filename="daticert.xml")
    path = Path(dirpath) / name
    path.write_bytes(msg.as_bytes())
    return path


class AccettazioneFixtureTest(unittest.TestCase):
    def test_fields_and_kind(self):
        record = daticert_mod.extract_daticert(ACCETTAZIONE)
        self.assertEqual(record["state"], "parsed")
        self.assertEqual(record["reason_codes"], [])
        self.assertEqual(record["kind"], "acceptance")
        self.assertEqual(record["tipo"], "accettazione")
        self.assertEqual(record["tipoRicevuta"], "accettazione")
        self.assertEqual(record["riferimentoMessageId"], ORIGINAL_MESSAGE_ID)
        self.assertEqual(record["identificativoRicevuta"],
                         "apt-synthetic-acceptance-001@pec.example.invalid")
        self.assertEqual(record["errore"], {"codice": "0", "text": "nessuno"})
        self.assertEqual(record["mittente"],
                         "mittente-sintetico@pec.example.invalid")
        self.assertEqual(record["destinatario"],
                         "suap-sintetico@pec.example.invalid")
        self.assertEqual(record["gestore"], "gestore-sintetico.example.invalid")
        self.assertEqual(record["dataOra"], "2026-12-11T09:01:00+01:00")
        # Part located generically and cross-checked against the record hash.
        self.assertEqual(record["part"]["filename"], "daticert.xml")
        self.assertEqual(record["part"]["mime_type"], "application/xml")
        self.assertEqual(record["daticert_sha256"], record["part"]["sha256"])
        self.assertEqual(record["source_eml_sha256"], sha256(ACCETTAZIONE.read_bytes()))


class ConsegnaFixtureTest(unittest.TestCase):
    def test_delivery_kind_same_reference(self):
        record = daticert_mod.extract_daticert(CONSEGNA)
        self.assertEqual(record["kind"], "delivery")
        self.assertEqual(record["tipo"], "consegna")
        self.assertEqual(record["riferimentoMessageId"], ORIGINAL_MESSAGE_ID)
        self.assertEqual(record["identificativoRicevuta"],
                         "apt-synthetic-delivery-001@pec.example.invalid")
        self.assertEqual(record["dataOra"], "2026-12-11T09:05:00+01:00")


class CorrelationTest(unittest.TestCase):
    def test_both_receipts_linked_and_idempotent(self):
        correlation = daticert_mod.build_correlation(
            ORIGINAL, [ACCETTAZIONE, CONSEGNA])
        self.assertEqual(correlation["kind"], "pec-correlation")
        self.assertEqual(correlation["original"]["message_id"],
                         ORIGINAL_MESSAGE_ID)
        self.assertEqual(correlation["original"]["sha256"],
                         sha256(ORIGINAL.read_bytes()))
        self.assertEqual([r["kind"] for r in correlation["receipts"]],
                         ["acceptance", "delivery"])
        for receipt in correlation["receipts"]:
            self.assertEqual(receipt["state"], "matched")
            self.assertEqual(receipt["riferimentoMessageId"],
                             ORIGINAL_MESSAGE_ID)
            self.assertEqual(
                receipt["natural_key"],
                "institutional|pec|" + receipt["identificativoRicevuta"])
        self.assertEqual(correlation["duplicates"], [])

        # Idempotence: a rerun, and a duplicated input, give the same record.
        rerun = daticert_mod.build_correlation(ORIGINAL, [ACCETTAZIONE, CONSEGNA])
        self.assertEqual(sha256(json.dumps(correlation, sort_keys=True)
                                .encode("utf-8")),
                         sha256(json.dumps(rerun, sort_keys=True).encode("utf-8")))
        with_dup = daticert_mod.build_correlation(
            ORIGINAL, [ACCETTAZIONE, ACCETTAZIONE, CONSEGNA])
        self.assertEqual(correlation, with_dup)

    def test_correlate_function_directly(self):
        parsed = daticert_mod.extract_daticert(ACCETTAZIONE)
        matched = daticert_mod.correlate(parsed, f"<{ORIGINAL_MESSAGE_ID}>")
        self.assertEqual(matched["state"], "matched")
        self.assertEqual(parsed["state"], "parsed")  # input not mutated


class UnmatchedTest(unittest.TestCase):
    def test_wrong_original_id_unmatched_and_cli_exit_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = make_receipt_eml(
                tmp, "wrong-original.eml", b"Subject: x\n\nbody\n")
            # Reuse make helper shape: build a bare original via EmailMessage.
            msg = EmailMessage()
            msg["From"] = "mittente-sintetico@pec.example.invalid"
            msg["To"] = "suap-sintetico@pec.example.invalid"
            msg["Subject"] = "altro"
            msg["Message-ID"] = "<someone-else@pec.example.invalid>"
            msg.set_content("corpo sintetico\n")
            wrong.write_bytes(msg.as_bytes())

            correlation = daticert_mod.build_correlation(wrong, [ACCETTAZIONE])
            receipt = correlation["receipts"][0]
            self.assertEqual(receipt["state"], "unmatched")
            self.assertEqual(receipt["reason_codes"],
                             ["daticert_unmatched_reference"])

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), str(ACCETTAZIONE),
                 "--original", str(wrong)],
                capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(proc.returncode, 3, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["receipts"][0]["state"], "unmatched")
            self.assertIn("daticert_unmatched_reference",
                          payload["receipts"][0]["reason_codes"])

    def test_cli_matched_exit_0(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(ACCETTAZIONE), str(CONSEGNA),
             "--original", str(ORIGINAL)],
            capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual([r["state"] for r in payload["receipts"]],
                         ["matched", "matched"])


class SecurityAndMalformedTest(unittest.TestCase):
    def test_xxe_quarantined_no_leak(self):
        xml = (
            '<?xml version="1.0"?>\n'
            '<!DOCTYPE postacert [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>\n'
            '<postacert tipo="accettazione"><intestazione>'
            f"<riferimentoMessageId>&xxe;</riferimentoMessageId>"
            "</intestazione></postacert>"
        ).encode("utf-8")
        record = daticert_mod.parse_daticert(xml)
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_xxe"])
        blob = json.dumps(record)
        self.assertNotIn("root:", blob)
        self.assertNotIn("/etc/passwd", blob)
        self.assertIsNone(record["riferimentoMessageId"])

    def test_utf16le_internal_entity_not_expanded(self):
        filler = "x" * 10000
        template = (
            '<?xml version="1.0" encoding="UTF-16"?>\n'
            f'<!DOCTYPE postacert [<!ENTITY a "{filler}">]>\n'
            '<postacert tipo="accettazione"><intestazione>'
            "<riferimentoMessageId>&a;&a;</riferimentoMessageId>"
            "</intestazione></postacert>"
        )
        xml = template.encode("utf-16")  # UTF-16LE with BOM
        record = daticert_mod.parse_daticert(xml)
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_xxe"])
        self.assertNotIn(filler, json.dumps(record))
        self.assertNotIn(filler, str(record))
        self.assertIsNone(record["riferimentoMessageId"])

    def test_utf16le_external_entity_quarantined_xxe(self):
        template = (
            '<?xml version="1.0" encoding="UTF-16"?>\n'
            '<!DOCTYPE postacert [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>\n'
            '<postacert tipo="accettazione"><intestazione>'
            "<riferimentoMessageId>&xxe;</riferimentoMessageId>"
            "</intestazione></postacert>"
        )
        xml = template.encode("utf-16-le")
        xml = b"\xff\xfe" + xml  # UTF-16LE BOM
        record = daticert_mod.parse_daticert(xml)
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_xxe"])
        self.assertNotIn("root:", json.dumps(record))
        self.assertIsNone(record["riferimentoMessageId"])

    def test_utf16be_internal_entity_quarantined_xxe(self):
        filler = "x" * 10000
        template = (
            '<?xml version="1.0" encoding="UTF-16"?>\n'
            f'<!DOCTYPE postacert [<!ENTITY a "{filler}">]>\n'
            '<postacert tipo="accettazione"><intestazione>'
            "<riferimentoMessageId>&a;</riferimentoMessageId>"
            "</intestazione></postacert>"
        )
        xml = b"\xfe\xff" + template.encode("utf-16-be")  # UTF-16BE BOM
        record = daticert_mod.parse_daticert(xml)
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_xxe"])
        self.assertNotIn(filler, json.dumps(record))
        self.assertIsNone(record["riferimentoMessageId"])

    def test_malformed_xml(self):
        record = daticert_mod.parse_daticert(b"<postacert tipo='accettazione'><intestazione>")
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_malformed"])

    def test_oversize_with_small_limit(self):
        record = daticert_mod.parse_daticert(daticert_xml(), max_bytes=64)
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_too_large"])

    def test_too_many_elements(self):
        xml = daticert_xml(extra_dati="".join(
            f"    <extra{i}>x</extra{i}>\n" for i in range(600)))
        record = daticert_mod.parse_daticert(xml)
        self.assertEqual(record["reason_codes"], ["daticert_too_large"])

    def test_wrong_root(self):
        record = daticert_mod.parse_daticert(
            b'<notapostacert tipo="accettazione"/>')
        self.assertEqual(record["reason_codes"],
                         ["daticert_unexpected_root"])

    def test_unknown_tipo(self):
        record = daticert_mod.parse_daticert(daticert_xml(tipo="smistamento"))
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_unknown_tipo"])

    def test_missing_required_fields(self):
        xml = (b'<?xml version="1.0"?><postacert><intestazione>'
               b"<tipoRicevuta>accettazione</tipoRicevuta>"
               b"</intestazione></postacert>")
        record = daticert_mod.parse_daticert(xml)
        self.assertEqual(record["state"], "quarantined")
        self.assertEqual(record["reason_codes"], ["daticert_missing_field"])
        self.assertEqual(record["missing_fields"], ["riferimentoMessageId"])

        xml2 = (b'<?xml version="1.0"?><postacert><intestazione>'
                b"</intestazione></postacert>")
        record2 = daticert_mod.parse_daticert(xml2)
        self.assertEqual(record2["missing_fields"],
                         ["tipo", "riferimentoMessageId"])


class DuplicateConflictTest(unittest.TestCase):
    def test_same_identificativo_different_bytes_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = make_receipt_eml(tmp, "first.eml", daticert_xml())
            second = make_receipt_eml(
                tmp, "second.eml",
                daticert_xml(data_ora="2026-12-11T09:02:00+01:00"))
            correlation = daticert_mod.build_correlation(
                ORIGINAL, [first, second])
            self.assertEqual(len(correlation["receipts"]), 1)
            self.assertTrue(correlation["receipts"][0].get("duplicate_conflict"))
            self.assertEqual(len(correlation["duplicates"]), 1)
            conflict = correlation["duplicates"][0]
            self.assertEqual(conflict["state"], "duplicate_conflict")
            self.assertEqual(conflict["reason_codes"], ["duplicate_conflict"])
            self.assertEqual(conflict["identificativoRicevuta"],
                             "apt-synthetic-acceptance-001@pec.example.invalid")
            self.assertNotEqual(conflict["daticert_sha256"],
                                conflict["conflicts_with_sha256"])
            self.assertIn("duplicate_conflict",
                          json.dumps(correlation))


class BoundaryTest(unittest.TestCase):
    def test_module_downstream_and_generic_layer_opaque(self):
        self.assertEqual(SCRIPT.parent.name, "apt")
        self.assertTrue(SCRIPT.is_relative_to(ROOT / "scripts" / "apt"))
        with tempfile.TemporaryDirectory() as tmp:
            record = mime_mod.process_eml(ACCETTAZIONE, out_dir=tmp)
        blob = json.dumps(record)
        # Generic transport facts only (filename/mime/sha); no semantics.
        # ('accettazione' alone is the source filename, a transport fact:
        # it is excluded and the semantic names below are asserted absent.)
        for semantic in ("riferimentoMessageId", "identificativoRicevuta",
                         "postacert", "tipoRicevuta",
                         "mittente-sintetico"):
            self.assertNotIn(semantic, blob)

        def keys_of(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    yield key
                    yield from keys_of(value)
            elif isinstance(node, list):
                for item in node:
                    yield from keys_of(item)

        self.assertFalse(any("daticert" in key for key in keys_of(record)))


if __name__ == "__main__":
    unittest.main()
