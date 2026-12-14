#!/usr/bin/env python3
"""Pre-flight guard for Paperless restore (#92 residual).

The native `document_importer` is a shell operator tool, not a boundary
control (#93 test 6: into a non-empty foreign deployment it partially
overwrites DB rows before crashing). This guard runs *before* the
importer and refuses, without touching the target, when:

- the backup set carries no (or ambiguous) deployment identity, or
- the backup's deployment id differs from the target deployment id
  (cross-deployment restore), or
- the target is non-empty (observed document count > 0).

A backup set is stamped at export time with a sidecar deployment-id
file inside the export directory; a clean rebuild of the *same*
deployment must be provisioned with the same deployment id. The id is
an operator-managed label, not a credential. The guard cannot stop an
operator who bypasses it and runs the importer directly; deployment
separation (credentials, DB, volumes, network) remains the boundary.

Exit codes: 0 ALLOW, 2 REFUSE (missing/ambiguous metadata),
3 REFUSE (cross-deployment), 4 REFUSE (target not empty),
5 REFUSE (re-stamp to a different deployment_id without
--force-restamp), 6 REFUSE (content hash mismatch: the backup set
was added to or modified after stamping).

The sidecar carries a SHA-256 hash over the sorted
relative-path + per-file-SHA-256 list of every file in the export
dir (sidecar itself excluded); `check` recomputes it and refuses
on any mismatch. This is tamper-evidence on the documented restore
path only: a shell operator can bypass the guard entirely, so it
is a documented-path control, not a security boundary (operator
decision recorded on PR #165 / issue #92).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

SIDECAR_NAME = ".deployment-id"
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_HASH_RE = re.compile(r"^sha256:([0-9a-f]{64})$")

ALLOW = 0
REFUSE_AMBIGUOUS = 2
REFUSE_CROSS_DEPLOYMENT = 3
REFUSE_NOT_EMPTY = 4
REFUSE_RESTAMP = 5
REFUSE_HASH_MISMATCH = 6


def _valid_id(value: str) -> bool:
    return bool(_ID_RE.match(value))


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _backup_hash(export_dir: Path) -> str:
    sidecar = export_dir / SIDECAR_NAME
    entries = []
    for path in sorted(export_dir.rglob("*")):
        if path.is_file() and path != sidecar:
            entries.append(f"{path.relative_to(export_dir).as_posix()}\0{_file_hash(path)}\n")
    return hashlib.sha256("".join(entries).encode("utf-8")).hexdigest()


def _read_sidecar(export_dir: Path) -> tuple[str, str] | None:
    """Return (deployment_id, content_hash) or None if missing/ambiguous."""
    sidecar = export_dir / SIDECAR_NAME
    if not sidecar.is_file():
        return None
    lines = sidecar.read_text(encoding="utf-8").splitlines()
    if len(lines) != 2 or not _valid_id(lines[0]):
        return None
    m = _HASH_RE.match(lines[1])
    return (lines[0], m.group(1)) if m else None


def stamp(export_dir: Path, deployment_id: str,
          force_restamp: bool = False) -> int:
    if not _valid_id(deployment_id):
        print(f"REFUSE ambiguous deployment id: {deployment_id!r}")
        return REFUSE_AMBIGUOUS
    if not (export_dir / "manifest.json").is_file():
        print(f"REFUSE missing manifest.json in {export_dir}")
        return REFUSE_AMBIGUOUS
    sidecar = export_dir / SIDECAR_NAME
    if sidecar.is_file():
        existing = _read_sidecar(export_dir)
        if existing is None:
            if not force_restamp:
                print("REFUSE ambiguous existing deployment identity in backup set")
                return REFUSE_AMBIGUOUS
        elif existing[0] != deployment_id and not force_restamp:
            print(f"REFUSE restamp_refused existing={existing[0]} "
                  f"requested={deployment_id} (pass --force-restamp to change)")
            return REFUSE_RESTAMP
    content_hash = _backup_hash(export_dir)
    sidecar.write_text(f"{deployment_id}\nsha256:{content_hash}\n", encoding="utf-8")
    print(f"STAMPED deployment_id={deployment_id} sha256={content_hash} export_dir={export_dir}")
    return ALLOW


def check(export_dir: Path, target_deployment_id: str,
          target_doc_count: int | None) -> int:
    if not (export_dir / "manifest.json").is_file():
        print(f"REFUSE missing manifest.json in {export_dir}")
        return REFUSE_AMBIGUOUS
    sidecar = export_dir / SIDECAR_NAME
    if not sidecar.is_file():
        print(f"REFUSE missing deployment identity ({SIDECAR_NAME}) in {export_dir}")
        return REFUSE_AMBIGUOUS
    parsed = _read_sidecar(export_dir)
    if parsed is None:
        print("REFUSE ambiguous deployment identity in backup set")
        return REFUSE_AMBIGUOUS
    backup_id, stamped_hash = parsed
    if _backup_hash(export_dir) != stamped_hash:
        print("REFUSE hash_mismatch backup set changed after stamp")
        return REFUSE_HASH_MISMATCH
    if not _valid_id(target_deployment_id):
        print(f"REFUSE ambiguous target deployment id: {target_deployment_id!r}")
        return REFUSE_AMBIGUOUS
    if target_doc_count is None or target_doc_count < 0:
        print("REFUSE ambiguous target document count (must be observed, >= 0)")
        return REFUSE_AMBIGUOUS
    if backup_id != target_deployment_id:
        print(f"REFUSE cross_deployment backup={backup_id} target={target_deployment_id}")
        return REFUSE_CROSS_DEPLOYMENT
    if target_doc_count > 0:
        print(f"REFUSE target_not_empty count={target_doc_count}")
        return REFUSE_NOT_EMPTY
    print(f"ALLOW deployment_id={backup_id} target_doc_count=0")
    return ALLOW


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_stamp = sub.add_parser("stamp", help="stamp a backup set with its deployment id")
    p_stamp.add_argument("--export-dir", required=True, type=Path)
    p_stamp.add_argument("--deployment-id", required=True)
    p_stamp.add_argument("--force-restamp", action="store_true",
                         help="allow changing the deployment_id of an existing sidecar")
    p_check = sub.add_parser("check", help="refuse/allow a restore into a target deployment")
    p_check.add_argument("--export-dir", required=True, type=Path)
    p_check.add_argument("--target-deployment-id", required=True)
    p_check.add_argument("--target-doc-count", type=int, default=None,
                         help="observed document count in target (required, fail-closed if absent)")
    args = ap.parse_args()
    if args.cmd == "stamp":
        return stamp(args.export_dir, args.deployment_id, args.force_restamp)
    return check(args.export_dir, args.target_deployment_id, args.target_doc_count)


if __name__ == "__main__":
    sys.exit(main())
