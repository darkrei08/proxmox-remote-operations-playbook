#!/usr/bin/env python3
"""Fetch pinned FatturaPA/W3C schemas into the gitignored cache (FIN-03).

Downloads are hash-verified against fatturapa_schemas.json, never
executed. An existing file whose hash mismatches is refused, never
overwritten. `--check` verifies the cache offline (no network).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_DIR = "FATTURAPA_SCHEMAS_DIR"


def load_pins():
    return json.loads((HERE / "fatturapa_schemas.json").read_text(encoding="utf-8"))["schemas"]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def target_dir(explicit=None):
    return Path(explicit or os.environ.get(ENV_DIR) or (HERE / ".fatturapa-schemas"))


def check(directory):
    ok = True
    for pin in load_pins():
        path = directory / pin["file"]
        state = "ok" if path.exists() and sha256(path) == pin["sha256"] else "MISSING_OR_MISMATCH"
        ok = ok and state == "ok"
        print(f"{state} {pin['file']} sha256={pin['sha256']}")
    return 0 if ok else 1


def fetch(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for pin in load_pins():
        path = directory / pin["file"]
        if path.exists():
            if sha256(path) == pin["sha256"]:
                print(f"skip (hash ok) {pin['file']}")
                continue
            print(f"refusing overwrite of mismatched {path}", file=sys.stderr)
            return 1
        print(f"fetch {pin['url']}")
        with urllib.request.urlopen(pin["url"], timeout=30) as resp:  # noqa: S310 - pinned URL
            blob = resp.read(pin["bytes"] + 1)  # bounded: oversize fails hash check below
        digest = hashlib.sha256(blob).hexdigest()
        if digest != pin["sha256"] or len(blob) != pin["bytes"]:
            print(f"hash/size mismatch for {pin['file']}: {digest} {len(blob)}B",
                  file=sys.stderr)
            return 1
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(blob)
        tmp.replace(path)
    return check(directory)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify cached hashes offline")
    ap.add_argument("--dir", default=None, help=f"cache dir (default: ${ENV_DIR} or ./.fatturapa-schemas)")
    args = ap.parse_args(argv)
    directory = target_dir(args.dir)
    return check(directory) if args.check else fetch(directory)


if __name__ == "__main__":
    raise SystemExit(main())
