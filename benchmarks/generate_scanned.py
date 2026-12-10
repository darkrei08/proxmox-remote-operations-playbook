#!/usr/bin/env python3
"""Scanned-fixture generator for the Document Intelligence benchmark (#88).

Deterministic (seed 20261210, Python stdlib only): renders text built from
the same WORDS lists as generate_corpus.py to a grayscale raster with a
built-in 5x7 bitmap font, then writes image-only PDFs (FlateDecode raw
raster XObject, no text layer) and PNGs (zlib + struct chunks).

Glyph mapping: FONT maps each supported character to 7 rows of 5 pixels
('1' = ink), rendered at 3x scale with 1 unit of tracking between glyphs
and 2 units between lines.
  - ASCII letters: A-Z uppercase, a-z true lowercase shapes.
  - Digits: 0-9.
  - Space: blank cell.
  - Italian accented lowercase: à è é ì ò ù (grave/acute accent drawn in
    the two top rows above the base letter; ì drops the dot of i).
Any other character raises ValueError so fixtures never silently lose text.

Variants: clean (black on white), rotated180, rotated90 (clockwise 90),
low_contrast (grey ink on white). Generated set: for lang in it,en and
variant in clean/rotated180/low_contrast one image-only PDF each, plus
clean PNGs for it and en. rotated90 is implemented and unit-testable but
is not part of the generated fixture set.

Usage:
  python3 benchmarks/generate_scanned.py [--out DIR] [--manifest PATH]
  python3 benchmarks/generate_scanned.py --check benchmarks/corpus/scanned.manifest.json
"""
import argparse
import hashlib
import json
import random
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_corpus import WORDS_EN, WORDS_IT  # noqa: E402

SEED = 20261210
SCALE = 3
INK = 0
INK_LOW_CONTRAST = 170
BACKGROUND = 255

# 5x7 bitmap font. Each glyph: 7 strings of 5 chars, '1' = ink.
FONT = {
    " ": ["00000"] * 7,
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "a": ["00000", "00000", "01110", "00001", "01111", "10001", "01111"],
    "b": ["10000", "10000", "11110", "10001", "10001", "10001", "11110"],
    "c": ["00000", "00000", "01110", "10000", "10000", "10000", "01110"],
    "d": ["00001", "00001", "01111", "10001", "10001", "10001", "01111"],
    "e": ["00000", "00000", "01110", "10001", "11111", "10000", "01110"],
    "f": ["00110", "01001", "01000", "11110", "01000", "01000", "01000"],
    "g": ["00000", "01111", "10001", "10001", "01111", "00001", "01110"],
    "h": ["10000", "10000", "11110", "10001", "10001", "10001", "10001"],
    "i": ["00100", "00000", "01100", "00100", "00100", "00100", "01110"],
    "j": ["00010", "00000", "00110", "00010", "00010", "10010", "01100"],
    "k": ["10000", "10000", "10010", "10100", "11000", "10100", "10010"],
    "l": ["01100", "00100", "00100", "00100", "00100", "00100", "01110"],
    "m": ["00000", "00000", "11010", "10101", "10101", "10101", "10101"],
    "n": ["00000", "00000", "11110", "10001", "10001", "10001", "10001"],
    "o": ["00000", "00000", "01110", "10001", "10001", "10001", "01110"],
    "p": ["00000", "00000", "11110", "10001", "11110", "10000", "10000"],
    "q": ["00000", "00000", "01111", "10001", "01111", "00001", "00001"],
    "r": ["00000", "00000", "10110", "11001", "10000", "10000", "10000"],
    "s": ["00000", "00000", "01111", "10000", "01110", "00001", "11110"],
    "t": ["01000", "01000", "11100", "01000", "01000", "01001", "00110"],
    "u": ["00000", "00000", "10001", "10001", "10001", "10011", "01101"],
    "v": ["00000", "00000", "10001", "10001", "10001", "01010", "00100"],
    "w": ["00000", "00000", "10001", "10001", "10101", "10101", "01010"],
    "x": ["00000", "00000", "10001", "01010", "00100", "01010", "10001"],
    "y": ["00000", "00000", "10001", "10001", "01111", "00001", "01110"],
    "z": ["00000", "00000", "11111", "00010", "00100", "01000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    # Italian accented lowercase: grave slopes down-left (col3 -> col2),
    # acute slopes up-right (col2 -> col3); body compressed into rows 2-6.
    "à": ["00010", "00100", "01110", "00001", "01111", "10001", "01111"],
    "è": ["00010", "00100", "01110", "10001", "11111", "10000", "01110"],
    "é": ["00100", "00010", "01110", "10001", "11111", "10000", "01110"],
    "ì": ["00010", "00100", "01100", "00100", "00100", "00100", "01110"],
    "ò": ["00010", "00100", "01110", "10001", "10001", "10001", "01110"],
    "ù": ["00010", "00100", "10001", "10001", "10001", "10011", "01101"],
}

for _ch, _glyph in FONT.items():
    assert len(_glyph) == 7 and all(len(r) == 5 for r in _glyph), _ch

# Italian-only line exercising the accented glyphs above.
ACCENTED_LINE_IT = "città perché più"


def render(text: str, ink: int = INK) -> list:
    """Render text lines to a grayscale raster (list of bytearray rows)."""
    lines = text.split("\n")
    max_len = max((len(line) for line in lines), default=0)
    width_units = 20 + max_len * 6 - 1  # 10-unit margins, 1-unit tracking
    height_units = 20 + len(lines) * 9 - 2  # 10-unit margins, 2-unit leading
    width, height = width_units * SCALE, height_units * SCALE
    raster = [bytearray([BACKGROUND]) * width for _ in range(height)]
    for li, line in enumerate(lines):
        for ci, ch in enumerate(line):
            if ch not in FONT:
                raise ValueError(f"unsupported character {ch!r} (U+{ord(ch):04X})")
            glyph = FONT[ch]
            x0 = (10 + ci * 6) * SCALE
            y0 = (10 + li * 9) * SCALE
            for gy, grow in enumerate(glyph):
                for gx, px in enumerate(grow):
                    if px == "1":
                        for dy in range(SCALE):
                            row = raster[y0 + gy * SCALE + dy]
                            start = x0 + gx * SCALE
                            row[start:start + SCALE] = bytes([ink]) * SCALE
    return raster


def rotate180(raster: list) -> list:
    return [bytearray(row[::-1]) for row in raster[::-1]]


def rotate90(raster: list) -> list:
    """Rotate clockwise by 90 degrees."""
    height, width = len(raster), len(raster[0])
    return [bytearray(raster[height - 1 - x][y] for x in range(height))
            for y in range(width)]


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def encode_png(raster: list) -> bytes:
    height, width = len(raster), len(raster[0])
    raw = b"".join(b"\x00" + bytes(row) for row in raster)  # filter type 0
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)  # grayscale
    return (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", zlib.compress(raw)) + _png_chunk(b"IEND", b""))


def encode_pdf(raster: list) -> bytes:
    """Single-page image-only PDF: raw raster as a FlateDecode XObject.

    No text operators, no document-info strings: expected-text strings
    must not leak into the file bytes (asserted by the tests).
    """
    height, width = len(raster), len(raster[0])
    stream = zlib.compress(b"".join(bytes(row) for row in raster))
    content = f"q {width} 0 0 {height} 0 0 cm /Im0 Do Q".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
         f"/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>").encode(),
        (f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
         f"/ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode "
         f"/Length {len(stream)} >>\nstream\n").encode() + stream + b"\nendstream",
        (f"<< /Length {len(content)} >>\nstream\n").encode() + content + b"\nendstream",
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


def raster_for_variant(text: str, variant: str) -> list:
    if variant == "clean":
        return render(text)
    if variant == "low_contrast":
        return render(text, ink=INK_LOW_CONTRAST)
    if variant == "rotated180":
        return rotate180(render(text))
    if variant == "rotated90":
        return rotate90(render(text))
    raise ValueError(f"unknown variant {variant!r}")


def body_for(rng: random.Random, lang: str, idx: int) -> str:
    words = WORDS_IT if lang == "it" else WORDS_EN
    lines = [f"scanned fixture {idx} language {lang}"]
    for n in range(6):
        lines.append(" ".join(rng.choice(words) for _ in range(6)) + f" {n}")
    if lang == "it":
        lines.append(ACCENTED_LINE_IT)
    return "\n".join(lines)


def generate(out: Path) -> dict:
    rng = random.Random(SEED)
    entries = []
    counter = {}
    plan = []
    for lang in ("it", "en"):
        for variant in ("clean", "rotated180", "low_contrast"):
            plan.append((lang, variant, "pdf"))
    for lang in ("it", "en"):
        plan.append((lang, "clean", "png"))
    for lang, variant, fmt in plan:
        counter[lang] = counter.get(lang, 0) + 1
        idx = counter[lang]
        text = body_for(rng, lang, idx)
        raster = raster_for_variant(text, variant)
        data = encode_pdf(raster) if fmt == "pdf" else encode_png(raster)
        name = f"scan-{lang}-{variant}-{idx}.{fmt}"
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        entries.append({
            "id": Path(name).stem, "path": name, "class": "scanned",
            "variant": variant, "language": lang, "format": fmt,
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "expected_text": text,
        })
    return {"generator_seed": SEED, "corpus": "wf06-scanned-v1",
            "generator": "generate_scanned.py", "documents": entries}


def _resolve(manifest_path: Path, root: Path, rel: str):
    candidates = [root / rel, manifest_path.parent / rel,
                  manifest_path.parent / "scanned" / rel]
    derived = manifest_path.parent / manifest_path.name.removesuffix(".manifest.json")
    candidates.insert(0, derived / rel)
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[0]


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
        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            print(f"MISMATCH {e['id']}")
            bad += 1
    print(f"checked {len(manifest['documents'])} documents, {bad} mismatches")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="benchmarks/corpus/scanned")
    ap.add_argument("--manifest", default="benchmarks/corpus/scanned.manifest.json")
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
    print(f"generated {len(manifest['documents'])} scanned documents -> {args.out}")
    print(f"manifest -> {args.manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
