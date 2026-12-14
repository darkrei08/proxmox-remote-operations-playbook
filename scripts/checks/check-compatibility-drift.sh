#!/usr/bin/env bash
# STAB-08 (#210): WF-15 drift check. Recomputes the three pinned
# service images from stacks/paperless/compose.yaml and compares them
# to docs/document-intelligence/compatibility-manifest.json.
# Exit 0 = no drift, 1 = drift, 2 = manifest/compose unreadable.
# Never prints secrets; image references are not secrets.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MANIFEST="$REPO_ROOT/docs/document-intelligence/compatibility-manifest.json"
COMPOSE="$REPO_ROOT/stacks/paperless/compose.yaml"

command -v python3 >/dev/null 2>&1 || { echo "DRIFT-CHECK-REFUSE python3 missing" >&2; exit 2; }
[ -f "$MANIFEST" ] || { echo "DRIFT-CHECK-REFUSE manifest missing" >&2; exit 2; }
[ -f "$COMPOSE" ] || { echo "DRIFT-CHECK-REFUSE compose missing" >&2; exit 2; }

MANIFEST_JSON="$MANIFEST" COMPOSE_YAML="$COMPOSE" python3 - <<'PY'
import json, os, re, sys
manifest = json.load(open(os.environ["MANIFEST_JSON"]))
compose = open(os.environ["COMPOSE_YAML"]).read()
images = re.findall(r"image:\s*(\S+)", compose)
keys = ["paperless_image", "postgres_image", "redis_image"]
drift = []
for key in keys:
    want = manifest.get(key)
    if want not in images:
        drift.append(key)
if drift:
    print(f"DRIFT detected for: {', '.join(drift)}")
    print("compose images:", images)
    sys.exit(1)
print("COMPATIBILITY OK: 3 pinned images match manifest")
PY
