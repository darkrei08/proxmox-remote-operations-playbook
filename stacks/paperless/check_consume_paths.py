#!/usr/bin/env python3
"""Preflight check for Paperless consume directories (STAB-FU #233).

Deployment entry point guard, run before `docker compose up` whenever
PAPERLESS_CONSUME_DIR is set explicitly (institutional deployments):
canonicalizes every candidate path (symlinks resolved) and refuses
empty paths, the filesystem root, duplicates (including symlink
aliases of one directory), and — with --legacy-root — the legacy
shared bare `consume/` directory itself.

Generic installs need no run: the Compose default derives
`consume/<compose-project>` per deployment (see compose.yaml).

Exit: 0 all paths valid and distinct; 2 any error (reasons on stderr).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def canonicalize(path, base=None):
    """Resolve `path` against `base` (or cwd) with symlinks resolved."""
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = (Path(base) if base else Path.cwd()) / p
    return p.resolve()


def validate(paths, *, legacy_root=None, base=None):
    """Return a list of error strings; empty means all paths are usable."""
    errors = []
    seen = {}
    legacy = canonicalize(legacy_root, base) if legacy_root else None
    for raw in paths:
        if not str(raw).strip():
            errors.append("empty consume path")
            continue
        canonical = canonicalize(raw, base)
        if str(canonical) == "/":
            errors.append(f"refusing filesystem root as consume path: {raw!r}")
        elif legacy is not None and canonical == legacy:
            errors.append(
                f"consume path equals legacy shared directory: {canonical}")
        if canonical in seen:
            errors.append(
                f"duplicate consume path: {canonical} "
                f"(from {seen[canonical]!r} and {str(raw)!r})")
        else:
            seen[canonical] = str(raw)
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Refuse duplicate/ambiguous Paperless consume paths.")
    parser.add_argument("paths", nargs="+", metavar="PATH",
                        help="candidate consume directory per deployment")
    parser.add_argument("--legacy-root", default=None,
                        help="legacy shared consume dir to refuse exactly")
    parser.add_argument("--base", default=None,
                        help="base for relative paths (default: cwd)")
    args = parser.parse_args(argv)
    for raw in args.paths:
        if str(raw).strip():
            print(f"canonical: {canonicalize(raw, args.base)}")
    errors = validate(args.paths, legacy_root=args.legacy_root,
                      base=args.base)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(f"consume paths OK: {len(args.paths)} distinct")
    return 0


if __name__ == "__main__":
    sys.exit(main())
