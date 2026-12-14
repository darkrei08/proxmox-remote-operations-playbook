#!/usr/bin/env bash
# STAB-04 (#204): guarded restore is the supported automated entry point.
# The native document_importer is never called directly here: it runs
# only after restore_guard.py check ALLOWs (stamped backup, same
# deployment id, empty target, hash intact). A shell operator can still
# bypass this wrapper with unrestricted shell access; that residual is
# documented on PR #165 / issue #92 and in restore_guard.py. Never claim
# protection against root.
#
# Usage (inside the target webserver container, or via docker compose
# exec with $1..$3):
#   guarded_restore.sh <export-dir> <target-deployment-id> <observed-count> [--dry-run]
# Env: PAPERLESS_DIR defaults to /usr/src/paperless.
set -euo pipefail

EXPORT_DIR="${1:?export dir required}"
TARGET_ID="${2:?target deployment id required}"
TARGET_COUNT="${3:?observed document count in target required (mandatory)}"
DRY_RUN="${4:-}"

PAPERLESS_DIR="${PAPERLESS_DIR:-/usr/src/paperless}"
GUARD="${PAPERLESS_DIR}/restore_guard.py"
if [ ! -f "$GUARD" ]; then
  echo "REFUSE guard_not_found $GUARD" >&2
  exit 2
fi

# 1. Pre-flight: stamp is created at export time; here we only verify.
#    check recomputes the backup hash and compares deployment identity
#    and target emptiness BEFORE anything is imported.
python3 "$GUARD" check \
  --export-dir "$EXPORT_DIR" \
  --target-deployment-id "$TARGET_ID" \
  --target-doc-count "$TARGET_COUNT"
CHECK_RC=$?
if [ "$CHECK_RC" -ne 0 ]; then
  echo "REFUSE restore_guard_check_failed rc=$CHECK_RC (importer NOT run)" >&2
  exit "$CHECK_RC"
fi

if [ "$DRY_RUN" = "--dry-run" ]; then
  echo "ALLOW dry-run: importer NOT run"
  exit 0
fi

# 2. Guarded import (only reachable after ALLOW).
exec python3 "${PAPERLESS_DIR}/src/manage.py" document_importer "$EXPORT_DIR"
