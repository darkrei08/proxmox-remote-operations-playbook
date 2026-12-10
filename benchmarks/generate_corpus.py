#!/usr/bin/env python3
"""Synthetic corpus generator for the Document Intelligence benchmark (issue #88).

Deterministic (seeded, stdlib only): generates the smoke subset of the
240-document synthetic corpus defined in WF-06 / WF-16, plus a SHA-256
manifest. The full corpus and the measurement harness are later steps of
#88/#95; this foundation guarantees reproducible fixtures and hash checks.

Usage:
  python3 benchmarks/generate_corpus.py [--out DIR] [--check MANIFEST]
"""
import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

# WF-16 stratification classes; smoke subset = 2 documents per class.
STRATA = [
    "born_digital", "scanned", "multilingual", "form", "table_layout",
    "email_nested", "xml_document", "low_quality", "duplicate", "updated",
    "deleted", "adversarial",
]
LANGS = ["it", "en"]

WORDS_IT = "comune documento pratica protocollo allegato firma data registro sezione importo totale nota".split()
WORDS_EN = "municipality document practice protocol attachment signature date register section amount total note".split()


def body_for(rng: random.Random, cls: str, lang: str, idx: int) -> str:
    words = WORDS_IT if lang == "it" else WORDS_EN
    lines = [f"{cls} fixture {idx} language={lang}"]
    for n in range(6):
        lines.append(" ".join(rng.choice(words) for _ in range(8)) + f" {n}")
    if cls == "form":
        lines += ["", "field_name: Mario Rossi", "field_amount: 1234.56", "field_date: 2026-01-15"]
    if cls == "table_layout":
        lines += ["", "| voce | importo |", "|---|---|", "| alpha | 10 |", "| beta | 20 |"]
    if cls == "xml_document":
        return (f'<?xml version="1.0" encoding="UTF-8"?>\n<root lang="{lang}">\n'
                + "\n".join(f"  <item id=\"{n}\">{' '.join(rng.choice(words) for _ in range(4))}</item>" for n in range(4))
                + "\n</root>\n")
    if cls == "email_nested":
        return (f"From: a@example.test\nTo: b@example.test\nSubject: {cls} {idx}\n"
                f"Content-Type: multipart/mixed; boundary=BB\n\n--BB\n\n"
                + "\n".join(lines)
                + "\n\n--BB\nContent-Type: message/rfc822\n\nFrom: c@example.test\n\nnested body\n--BB--\n")
    if cls == "adversarial":
        return "\x00binary\xff garbage " + "x" * 512 + "\n" + "\n".join(lines)
    if cls == "low_quality":
        return "\n".join(line[::-1] for line in lines) + "\n"  # simulated degraded scan text
    return "\n".join(lines) + "\n"


SUFFIX = {"xml_document": ".xml", "email_nested": ".eml"}


def generate(out: Path) -> dict:
    rng = random.Random(20261210)  # fixed seed: identical input, identical output
    entries = []
    first_text = {}
    for cls in STRATA:
        for lang in LANGS:
            for idx in (1, 2):
                doc_id = f"smoke-{cls}-{lang}-{idx}"
                suffix = SUFFIX.get(cls, ".txt")
                text = body_for(rng, cls, lang, idx)
                if cls == "duplicate":
                    if idx == 1:
                        first_text[lang] = text
                    else:
                        text = first_text[lang]  # byte-identical twin of idx 1
                data = text.encode("utf-8", "surrogatepass") if cls == "adversarial" else text.encode("utf-8")
                rel = Path(cls) / f"{doc_id}{suffix}"
                path = out / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                entries.append({
                    "id": doc_id, "path": rel.as_posix(), "class": cls, "language": lang,
                    "split": "smoke", "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                })
    return {"generator_seed": 20261210, "corpus": "wf06-synthetic-smoke-v1", "documents": entries}


def check(manifest_path: Path, root: Path) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad = 0
    for e in manifest["documents"]:
        data = (root / e["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            print(f"MISMATCH {e['id']}")
            bad += 1
    print(f"checked {len(manifest['documents'])} documents, {bad} mismatches")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="benchmarks/corpus/smoke")
    ap.add_argument("--manifest", default="benchmarks/corpus/smoke.manifest.json")
    ap.add_argument("--check", metavar="MANIFEST")
    args = ap.parse_args()
    if args.check:
        root = Path(args.check).with_suffix("").with_suffix("")  # strip .manifest.json
        return check(Path(args.check), root if root.is_dir() else Path("benchmarks/corpus/smoke"))
    manifest = generate(Path(args.out))
    Path(args.manifest).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"generated {len(manifest['documents'])} smoke documents -> {args.out}")
    print(f"manifest -> {args.manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
