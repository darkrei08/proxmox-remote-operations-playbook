#!/usr/bin/env python3
"""Full 240-document corpus generator for the Document Intelligence benchmark (issue #95).

Deterministic (seed 20261210, Python stdlib only): generates the full
WF-06 corpus defined in docs/document-intelligence/inference-selection.md
(240 documents, 8 classes x 30, it/en, 180 dev + 60 held-out) plus a
SHA-256 frozen manifest. Text/word lists are reused from
generate_corpus.py; scanned raster/PDF/PNG machinery is reused from
generate_scanned.py.

Deterministic rules (stated so the manifest is auditable):
  - Classes, in global order: born_digital_pdf, scanned_pdf, scanned_png,
    text_txt, form_txt, table_txt, email_eml, multilingual_txt; each with
    per-class indices 0..29 (ids use 1-based 01..30).
  - Language: per-class index even -> "it", odd -> "en" (15 it + 15 en
    per class, 120/120 overall).
  - Split: global enumeration in the class order above; documents
    0..179 are "dev", 180..239 are "heldout". With the class order above
    heldout is exactly email_eml + multilingual_txt.
  - Scanned variants cycle clean -> rotated180 -> low_contrast by
    per-class index modulo 3 (brief shorthand "rot180" is the existing
    generate_scanned variant name "rotated180"); recorded per document.
  - Email: expected_text = body text with the attachment text appended
    (body + "\\n" + attachment). This is a deliberate, documented choice:
    scoring therefore penalises a parser that drops the attachment.

Usage:
  python3 benchmarks/generate_full_corpus.py [--out DIR] [--manifest PATH]
  python3 benchmarks/generate_full_corpus.py --check benchmarks/corpus/full.manifest.json
"""
import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_corpus import WORDS_EN, WORDS_IT  # noqa: E402
from generate_scanned import encode_pdf, encode_png, raster_for_variant  # noqa: E402
from generate_scanned import body_for as scanned_body_for  # noqa: E402

SEED = 20261210
CLASSES = [
    "born_digital_pdf", "scanned_pdf", "scanned_png", "text_txt",
    "form_txt", "table_txt", "email_eml", "multilingual_txt",
]
SCANNED_VARIANTS = ["clean", "rotated180", "low_contrast"]
FORMAT_BY_CLASS = {
    "born_digital_pdf": ("pdf", ".pdf"),
    "scanned_pdf": ("pdf", ".pdf"),
    "scanned_png": ("png", ".png"),
    "text_txt": ("txt", ".txt"),
    "form_txt": ("txt", ".txt"),
    "table_txt": ("txt", ".txt"),
    "email_eml": ("eml", ".eml"),
    "multilingual_txt": ("txt", ".txt"),
}


def language_for(index: int) -> str:
    return "it" if index % 2 == 0 else "en"


def lines_for(rng: random.Random, cls: str, lang: str, idx: int) -> list:
    """ASCII-safe text lines for a document (1-based idx in the header)."""
    words = WORDS_IT if lang == "it" else WORDS_EN
    lines = [f"{cls} fixture {idx} language={lang}"]
    for n in range(6):
        lines.append(" ".join(rng.choice(words) for _ in range(8)) + f" {n}")
    return lines


def text_body(rng, cls, lang, idx) -> str:
    lines = lines_for(rng, cls, lang, idx)
    if cls == "form_txt":
        lines += ["", "field_name: Mario Rossi", "field_amount: 1234.56",
                  "field_date: 2026-01-15"]
    elif cls == "table_txt":
        lines += ["", "| voce | importo |", "|---|---|",
                  "| alpha | 10 |", "| beta | 20 |"]
    elif cls == "multilingual_txt":
        for _ in range(3):
            lines.append(" ".join(rng.choice(WORDS_IT) for _ in range(8)))
        for _ in range(3):
            lines.append(" ".join(rng.choice(WORDS_EN) for _ in range(8)))
    return "\n".join(lines) + "\n"


def email_body(rng, lang, idx):
    """Return (file_text, expected_text). Expected = body + attachment."""
    words = WORDS_IT if lang == "it" else WORDS_EN
    body_lines = [f"email fixture {idx} language={lang}"]
    for n in range(4):
        body_lines.append(" ".join(rng.choice(words) for _ in range(8)) + f" {n}")
    body = "\n".join(body_lines)
    att_lines = [f"attachment fixture {idx} language={lang}"]
    for n in range(3):
        att_lines.append(" ".join(rng.choice(words) for _ in range(8)) + f" a{n}")
    attachment = "\n".join(att_lines)
    file_text = (
        f"From: sender@example.test\nTo: recipient@example.test\n"
        f"Subject: email fixture {idx}\n"
        f"Content-Type: multipart/mixed; boundary=BB\n\n"
        f"--BB\nContent-Type: text/plain; charset=utf-8\n\n{body}\n\n"
        f"--BB\nContent-Type: text/plain; name=\"attachment.txt\"\n"
        f"Content-Disposition: attachment; filename=\"attachment.txt\"\n\n"
        f"{attachment}\n--BB--\n"
    )
    expected = body + "\n" + attachment + "\n"
    return file_text, expected


def _pdf_escape(line: str) -> str:
    return line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def encode_born_digital_pdf(text: str) -> bytes:
    """Minimal single-page PDF with a real Helvetica Type1 text layer."""
    lines = text.rstrip("\n").split("\n")
    parts = ["BT", "/F1 11 Tf", "50 750 Td", "14 TL"]
    for i, line in enumerate(lines):
        if i:
            parts.append("T*")
        parts.append(f"({_pdf_escape(line)}) Tj")
    parts.append("ET")
    stream = ("\n".join(parts) + "\n").encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
         b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >>",
        (f"<< /Length {len(stream)} >>\nstream\n").encode() + stream + b"endstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def build_document(cls, idx0, rng):
    """Return (data_bytes, expected_text, variant_or_None) for one doc."""
    lang = language_for(idx0)
    idx = idx0 + 1
    if cls == "born_digital_pdf":
        text = text_body(rng, cls, lang, idx)
        return encode_born_digital_pdf(text), text, None
    if cls in ("scanned_pdf", "scanned_png"):
        variant = SCANNED_VARIANTS[idx0 % 3]
        text = scanned_body_for(rng, lang, idx)
        raster = raster_for_variant(text, variant)
        data = encode_pdf(raster) if cls == "scanned_pdf" else encode_png(raster)
        return data, text, variant
    if cls == "email_eml":
        file_text, expected = email_body(rng, lang, idx)
        return file_text.encode("utf-8"), expected, None
    text = text_body(rng, cls, lang, idx)
    return text.encode("utf-8"), text, None


def generate(out: Path) -> dict:
    rng = random.Random(SEED)
    entries = []
    global_index = 0
    for cls in CLASSES:
        fmt, suffix = FORMAT_BY_CLASS[cls]
        for idx0 in range(30):
            lang = language_for(idx0)
            doc_id = f"full-{cls}-{lang}-{idx0 + 1:02d}"
            data, expected, variant = build_document(cls, idx0, rng)
            rel = Path(cls) / f"{doc_id}{suffix}"
            path = out / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            entry = {
                "id": doc_id, "path": rel.as_posix(), "class": cls,
                "language": lang, "format": fmt,
                "split": "dev" if global_index < 180 else "heldout",
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "expected_text": expected,
            }
            if variant is not None:
                entry["variant"] = variant
            entries.append(entry)
            global_index += 1
    return {
        "generator_seed": SEED,
        "corpus": "wf06-full-v1",
        "generator": "generate_full_corpus.py",
        "language_rule": "per-class index (0-based) even -> it, odd -> en",
        "split_rule": "global order (classes as listed, then index): first 180 dev, last 60 heldout",
        "variant_rule": "scanned variants cycle clean, rotated180, low_contrast by per-class index modulo 3",
        "email_expected_rule": "expected_text = body text + newline + attachment text",
        "documents": entries,
    }


def _resolve(manifest_path: Path, root: Path, rel: str):
    derived = manifest_path.parent / manifest_path.name.removesuffix(".manifest.json")
    for cand in (root / rel, derived / rel, manifest_path.parent / "full" / rel):
        if cand.is_file():
            return cand
    return derived / rel


def check(manifest_path: Path, root: Path) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad = 0
    for e in manifest["documents"]:
        path = _resolve(manifest_path, root, e["path"])
        try:
            data = path.read_bytes()
        except OSError:
            print(f"MISSING {e['id']}")
            bad += 1
            continue
        if hashlib.sha256(data).hexdigest() != e["sha256"] or len(data) != e["bytes"]:
            print(f"MISMATCH {e['id']}")
            bad += 1
    print(f"checked {len(manifest['documents'])} documents, {bad} mismatches")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="benchmarks/corpus/full")
    ap.add_argument("--manifest", default="benchmarks/corpus/full.manifest.json")
    ap.add_argument("--check", metavar="MANIFEST")
    args = ap.parse_args()
    if args.check:
        manifest_path = Path(args.check)
        root = manifest_path.parent / manifest_path.name.removesuffix(".manifest.json")
        return check(manifest_path, root)
    manifest = generate(Path(args.out))
    Path(args.manifest).write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    print(f"generated {len(manifest['documents'])} full documents -> {args.out}")
    print(f"manifest -> {args.manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
