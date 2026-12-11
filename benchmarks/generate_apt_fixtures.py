#!/usr/bin/env python3
"""Synthetic APT downstream fixtures (issue #101, APT-SPEC).

Deterministic (fixed seed, stdlib only): emits the small synthetic corpus
specified in docs/document-intelligence/apt-downstream-specification.md
(PEC receipts + original, SUAP/MDA envelope, SCIA sample, SIST/CIN/CIR
entities) plus a SHA-256 manifest. Every value is synthetic: names use
example.invalid, codes carry the SYNTH marker, and no real SUAP/MDA XSD,
gestore daticert variant or SIST/CIN/CIR code format is represented.

Usage:
  python3 benchmarks/generate_apt_fixtures.py [--out DIR] [--manifest PATH]
  python3 benchmarks/generate_apt_fixtures.py --check [MANIFEST]
"""
import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

GENERATOR_VERSION = "1.0.0"
SEED = 20261211

ORIGINAL_MESSAGE_ID = "apt-synthetic-original-001@pec.example.invalid"
ACCEPTANCE_MESSAGE_ID = "apt-synthetic-acceptance-001@pec.example.invalid"
DELIVERY_MESSAGE_ID = "apt-synthetic-delivery-001@pec.example.invalid"
SENDER = "mittente-sintetico@pec.example.invalid"
RECIPIENT = "suap-sintetico@pec.example.invalid"
ORIGINAL_DATE = "Fri, 11 Dec 2026 09:00:00 +0100"
ACCEPTANCE_DATE = "Fri, 11 Dec 2026 09:01:00 +0100"
DELIVERY_DATE = "Fri, 11 Dec 2026 09:05:00 +0100"

ISTANZA_TEXT = "Istanza sintetica APT-SPEC (fixture, nessun valore reale).\n"
PLANIMETRIA_TEXT = "Planimetria sintetica APT-SPEC (fixture, nessun valore reale).\n"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def daticert_xml(tipo: str, receipt_id: str, data_ora: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<postacert xmlns="http://example.invalid/apt-synthetic/daticert/v1" '
        f'tipo="{tipo}" errore="0">\n'
        "  <intestazione>\n"
        f"    <tipoRicevuta>{tipo}</tipoRicevuta>\n"
        f"    <riferimentoMessageId>{ORIGINAL_MESSAGE_ID}</riferimentoMessageId>\n"
        f"    <identificativoRicevuta>{receipt_id}</identificativoRicevuta>\n"
        "    <erroreSintetico codice=\"0\">nessuno</erroreSintetico>\n"
        "  </intestazione>\n"
        "  <dati>\n"
        f"    <mittente>{SENDER}</mittente>\n"
        f"    <destinatario>{RECIPIENT}</destinatario>\n"
        "    <gestore>gestore-sintetico.example.invalid</gestore>\n"
        f"    <dataOra>{data_ora}</dataOra>\n"
        "  </dati>\n"
        "</postacert>\n"
    )


def original_eml(filler: str) -> str:
    return (
        f"From: {SENDER}\n"
        f"To: {RECIPIENT}\n"
        f"Subject: Pratica sintetica APT-SPEC 001\n"
        f"Date: {ORIGINAL_DATE}\n"
        f"Message-ID: <{ORIGINAL_MESSAGE_ID}>\n"
        "MIME-Version: 1.0\n"
        'Content-Type: multipart/mixed; boundary="APT-SYNTHETIC-ORIGINAL"\n'
        "\n"
        "--APT-SYNTHETIC-ORIGINAL\n"
        'Content-Type: text/plain; charset="utf-8"\n'
        "\n"
        "Messaggio originale sintetico APT-SPEC. Nessun indirizzo, nome o\n"
        "documento reale. La correlazione con le ricevute e per Message-ID.\n"
        f"{filler}\n"
        "--APT-SYNTHETIC-ORIGINAL\n"
        'Content-Type: text/plain; charset="utf-8"\n'
        'Content-Disposition: attachment; filename="istanza-sintetica.txt"\n'
        "\n"
        f"{ISTANZA_TEXT}"
        "--APT-SYNTHETIC-ORIGINAL--\n"
    )


def receipt_eml(tipo: str, message_id: str, date: str, data_ora: str,
                original: str, filler: str) -> str:
    cert = daticert_xml(tipo, message_id, data_ora)
    notification = "accettazione" if tipo == "accettazione" else "consegna"
    return (
        f"From: gestore-sintetico@pec.example.invalid\n"
        f"To: {SENDER}\n"
        f"Subject: Ricevuta di {notification} sintetica APT-SPEC\n"
        f"Date: {date}\n"
        f"Message-ID: <{message_id}>\n"
        f"In-Reply-To: <{ORIGINAL_MESSAGE_ID}>\n"
        f"References: <{ORIGINAL_MESSAGE_ID}>\n"
        "X-Trasporto: posta-certificata\n"
        f"X-TipoRicevuta: {tipo}\n"
        f"X-Riferimento-Message-ID: {ORIGINAL_MESSAGE_ID}\n"
        "MIME-Version: 1.0\n"
        'Content-Type: multipart/mixed; boundary="APT-SYNTHETIC-RECEIPT"\n'
        "\n"
        "--APT-SYNTHETIC-RECEIPT\n"
        'Content-Type: text/plain; charset="utf-8"\n'
        "\n"
        f"Notifica sintetica di {notification} (fixture APT-SPEC, non firmata,\n"
        "nessun valore reale). Il dettaglio machine-readable e nel daticert.xml.\n"
        f"{filler}\n"
        "--APT-SYNTHETIC-RECEIPT\n"
        'Content-Type: application/xml; charset="utf-8"\n'
        'Content-Disposition: attachment; filename="daticert.xml"\n'
        "\n"
        f"{cert}"
        "--APT-SYNTHETIC-RECEIPT\n"
        "Content-Type: message/rfc822\n"
        'Content-Disposition: attachment; filename="postacert.eml"\n'
        "\n"
        f"{original}"
        "--APT-SYNTHETIC-RECEIPT--\n"
    )


def suap_xml(protocol_suffix: int) -> str:
    attachments = []
    for filename, text in (
        ("istanza-sintetica.txt", ISTANZA_TEXT),
        ("planimetria-sintetica.txt", PLANIMETRIA_TEXT),
    ):
        data = text.encode("utf-8")
        attachments.append(
            "    <Allegato>\n"
            f"      <NomeFile>{filename}</NomeFile>\n"
            "      <MimeType>text/plain</MimeType>\n"
            f"      <Bytes>{len(data)}</Bytes>\n"
            f"      <Sha256>{sha256_hex(data)}</Sha256>\n"
            "    </Allegato>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Submission xmlns="http://example.invalid/apt-synthetic/suap-mda/v1" '
        'schemaVersion="synthetic-v1">\n'
        "  <EnteSintetico>ente-sintetico.example.invalid</EnteSintetico>\n"
        "  <Pratica>\n"
        "    <IdentificativoPratica>PRATICA-SYNTH-0001</IdentificativoPratica>\n"
        f"    <ProtocolloSintetico>PROT-SYNTH-{protocol_suffix:04d}</ProtocolloSintetico>\n"
        "    <DataPresentazione>2026-12-11T09:00:00+01:00</DataPresentazione>\n"
        "  </Pratica>\n"
        "  <Richiedente>\n"
        "    <Denominazione>Richiedente Sintetico APT-SPEC</Denominazione>\n"
        f"    <Mittente>{SENDER}</Mittente>\n"
        "  </Richiedente>\n"
        "  <Allegati>\n"
        + "\n".join(attachments) + "\n"
        "  </Allegati>\n"
        "</Submission>\n"
    )


def scia_json() -> dict:
    return {
        "synthetic": True,
        "fixture_kind": "scia-classification-sample",
        "classification_inputs": {
            "document_type_signals": ["modulo-scia-sintetico", "dichiarazione-sostitutiva-sintetica"],
            "form_template_synthetic": "scia-form-synthetic-v0",
            "declared_activity_code_synthetic": "ACT-SYNTH-001",
            "attachment_kinds_synthetic": ["istanza", "planimetria"],
            "channel_synthetic": "pec-ricevuta-correlata",
        },
        "expected_synthetic_class": "scia-synthetic-class-alpha",
        "classification_status": "proposed",
        "human_verification_required": True,
        "legal_effect": "none-automatic",
        "note": "Synthetic vocabulary only; not verified against any real SCIA schema.",
    }


def entities_json() -> dict:
    return {
        "synthetic": True,
        "fixture_kind": "sist-cin-cir-entities",
        "records": [
            {
                "entity_id": "sist-001",
                "kind": "sist_structure",
                "code_synthetic": "SIST-SYNTH-0001",
                "name_synthetic": "Struttura Sintetica Alpha",
                "municipality_synthetic": "Comune Sintetico Uno",
            },
            {
                "entity_id": "sist-002",
                "kind": "sist_structure",
                "code_synthetic": "SIST-SYNTH-0002",
                "name_synthetic": "Struttura Sintetica Alfa",
                "municipality_synthetic": "Comune Sintetico Uno",
            },
            {
                "entity_id": "cin-001",
                "kind": "cin_host",
                "code_synthetic": "CIN-SYNTH-0001",
                "name_synthetic": "Host Sintetico Uno",
                "structure_ref_synthetic": "SIST-SYNTH-0001",
            },
            {
                "entity_id": "cir-001",
                "kind": "cir_operator",
                "code_synthetic": "CIR-SYNTH-0001",
                "name_synthetic": "Operatore Sintetico Uno",
                "host_ref_synthetic": "CIN-SYNTH-0001",
            },
        ],
        "expected_duplicate_pair": {
            "record_ids": ["sist-001", "sist-002"],
            "relation": "fuzzy_duplicate_candidate",
            "matching_keys_synthetic": ["normalised_name", "municipality_synthetic"],
            "confidence_synthetic": 0.87,
            "confidence_threshold_synthetic": 0.95,
            "requires_human_confirmation": True,
        },
    }


def build_files(rng: random.Random) -> list:
    filler_words = "pratica allegato ricevuta protocollo sezione registro nota".split()
    filler = " ".join(rng.choice(filler_words) for _ in range(8))
    protocol_suffix = rng.randint(0, 9999)
    original = original_eml(filler)
    files = [
        ("apt-original-pec", "pec/original.eml", "pec-original", original.encode("utf-8")),
        ("apt-pec-accettazione", "pec/accettazione.eml", "pec-receipt-acceptance",
         receipt_eml("accettazione", ACCEPTANCE_MESSAGE_ID, ACCEPTANCE_DATE,
                     "2026-12-11T09:01:00+01:00", original, filler).encode("utf-8")),
        ("apt-pec-consegna", "pec/consegna.eml", "pec-receipt-delivery",
         receipt_eml("consegna", DELIVERY_MESSAGE_ID, DELIVERY_DATE,
                     "2026-12-11T09:05:00+01:00", original, filler).encode("utf-8")),
        ("apt-suap-mda-submission", "suap/mda-submission.xml", "suap-mda-submission",
         suap_xml(protocol_suffix).encode("utf-8")),
        ("apt-scia-classification", "scia/classification-sample.json", "scia-classification",
         (json.dumps(scia_json(), indent=2, sort_keys=True) + "\n").encode("utf-8")),
        ("apt-sist-cin-cir-entities", "entities/sist-cin-cir.json", "entity-resolution",
         (json.dumps(entities_json(), indent=2, sort_keys=True) + "\n").encode("utf-8")),
    ]
    return files


def generate(out: Path) -> dict:
    rng = random.Random(SEED)  # fixed seed: identical input, identical output
    entries = []
    for fixture_id, rel_path, kind, data in build_files(rng):
        path = out / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        entries.append({
            "fixture_id": fixture_id,
            "path": rel_path,
            "sha256": sha256_hex(data),
            "bytes": len(data),
            "kind": kind,
            "synthetic": True,
        })
    return {
        "generator": "benchmarks/generate_apt_fixtures.py",
        "generator_version": GENERATOR_VERSION,
        "generator_seed": SEED,
        "corpus": "apt-synthetic-fixtures-v1",
        "synthetic": True,
        "fixture_count": len(entries),
        "fixtures": entries,
    }


def manifest_bytes(manifest: dict) -> bytes:
    return (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")


def check(manifest_path: Path) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parent
    bad = 0
    fixtures = manifest.get("fixtures", [])
    if manifest.get("fixture_count") != len(fixtures):
        print(f"MISMATCH count: fixture_count={manifest.get('fixture_count')} != {len(fixtures)} entries")
        bad += 1
    for e in fixtures:
        path = root / e["path"]
        if not path.is_file():
            print(f"MISSING {e['fixture_id']}")
            bad += 1
            continue
        data = path.read_bytes()
        if len(data) != e["bytes"] or sha256_hex(data) != e["sha256"]:
            print(f"MISMATCH {e['fixture_id']}")
            bad += 1
        if e.get("synthetic") is not True:
            print(f"MISMATCH {e['fixture_id']} synthetic flag")
            bad += 1
    print(f"checked {len(fixtures)} fixtures, {bad} mismatches")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="benchmarks/apt-fixtures")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--check", nargs="?", const="__DEFAULT__", metavar="MANIFEST",
                    help="verify hashes/counts against MANIFEST (default: <out>/manifest.json)")
    args = ap.parse_args()
    out = Path(args.out)
    manifest_path = Path(args.manifest) if args.manifest else out / "manifest.json"
    if args.check:
        target = manifest_path if args.check == "__DEFAULT__" else Path(args.check)
        return check(target)
    manifest = generate(out)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(manifest_bytes(manifest))
    print(f"generated {manifest['fixture_count']} APT fixtures -> {out}")
    print(f"manifest -> {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
