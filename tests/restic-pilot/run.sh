#!/usr/bin/env bash
# Synthetic restic pilot: init, two backups, check, restore, hash compare,
# wrong-password refusal, and plaintext-marker absence. Everything happens
# inside one mktemp directory, removed on exit. Refuses any argument.
# If restic is not installed, exits 2 with NOT RUN (installs nothing).
set -uo pipefail

if [ "$#" -ne 0 ]; then
  echo "FAIL pilot takes no arguments (got $#)"
  exit 2
fi

if ! command -v restic >/dev/null 2>&1; then
  echo "NOT RUN restic binary not found on PATH; nothing installed"
  exit 2
fi

if ! command -v sha256sum >/dev/null 2>&1; then
  echo "NOT RUN sha256sum not found on PATH; nothing installed"
  exit 2
fi

tmp=$(mktemp -d) || { echo "FAIL mktemp failed"; exit 1; }
trap 'rm -rf "$tmp"' EXIT
fails=0

ok() {
  echo "ok   $1"
}

fail() {
  echo "FAIL $1"
  fails=$((fails + 1))
}

check() {
  local name=$1 want=$2 got=$3
  if [ "$got" -eq "$want" ]; then
    ok "$name"
  else
    echo "FAIL $name (want exit $want, got $got)"
    fails=$((fails + 1))
  fi
}

src="$tmp/src"
repo="$tmp/repo"
restore="$tmp/restored"
pwfile="$tmp/pw.txt"
wrongpw="$tmp/wrong-pw.txt"
cache="$tmp/cache"
marker="PLAINTEXT-MARKER-7f3a9c51-do-not-leak"

mkdir -p "$src/sub" "$restore" "$cache"
export RESTIC_CACHE_DIR="$cache"
export XDG_CACHE_HOME="$cache"

printf 'synthetic pilot password file (throwaway)\n' >"$pwfile"
printf 'wrong synthetic password (throwaway)\n' >"$wrongpw"
chmod 600 "$pwfile" "$wrongpw"

printf 'hello pilot\n%s\n' "$marker" >"$src/sub/marker.txt"
printf 'first version\n' >"$src/file1.txt"
printf 'second file\n' >"$src/file2.txt"

if command -v sqlite3 >/dev/null 2>&1; then
  echo "INFO sqlite3 available: creating a small sqlite database inside the pilot source"
  if sqlite3 "$src/pilot.db" "CREATE TABLE t(x TEXT); INSERT INTO t VALUES('$marker');" >/dev/null 2>&1; then
    ok "sqlite source database created"
  else
    fail "sqlite source database creation"
  fi
else
  echo "INFO sqlite3 not available: using plain files only, no sqlite database"
  printf 'plain-files pilot (no sqlite3 on this host)\n' >"$src/plain.txt"
fi

restic -r "$repo" -p "$pwfile" --no-cache init -q
check "restic init (local encrypted repo)" 0 $?

restic -r "$repo" -p "$pwfile" --no-cache backup -q --host pilot "$src"
check "first backup" 0 $?

printf 'first version MODIFIED\n' >"$src/file1.txt"
printf 'added after first backup\n' >"$src/file3-added.txt"

restic -r "$repo" -p "$pwfile" --no-cache backup -q --host pilot "$src"
check "incremental backup after modify+add" 0 $?

snap_json=$(restic -r "$repo" -p "$pwfile" --no-cache snapshots --json 2>/dev/null)
snap_count=$(printf '%s' "$snap_json" | grep -o '"id"' | wc -l)
snap_count=$(printf '%s' "$snap_count" | tr -d ' ')
if [ "$snap_count" = "2" ]; then
  ok "exactly 2 snapshots present"
else
  fail "expected 2 snapshots, got '$snap_count'"
fi

restic -r "$repo" -p "$pwfile" --no-cache check -q
check "restic check" 0 $?

restic -r "$repo" -p "$pwfile" --no-cache restore -q latest --target "$restore"
check "restore latest to second temp dir" 0 $?

restored_src="$restore$src"
if [ -d "$restored_src" ]; then
  ok "restored source tree found under restore target"
else
  fail "restored source tree missing under restore target"
  restored_src=""
fi

if [ -n "$restored_src" ]; then
  compare_failed=0
  # shellcheck disable=SC2038
  while IFS= read -r f; do
    rel=${f#"$src"/}
    if [ ! -f "$restored_src/$rel" ]; then
      echo "FAIL restored file missing: $rel"
      compare_failed=$((compare_failed + 1))
      continue
    fi
    want=$(sha256sum "$f" | cut -d' ' -f1)
    got=$(sha256sum "$restored_src/$rel" | cut -d' ' -f1)
    if [ "$want" = "$got" ]; then
      ok "sha256 match $rel"
    else
      echo "FAIL sha256 mismatch $rel"
      compare_failed=$((compare_failed + 1))
    fi
  done <<EOF
$(find "$src" -type f | sort)
EOF
  if [ "$compare_failed" -ne 0 ]; then
    fails=$((fails + compare_failed))
  fi
fi

mkdir -p "$tmp/wrong-restore"
if restic -r "$repo" -p "$wrongpw" --no-cache restore -q latest --target "$tmp/wrong-restore" >/dev/null 2>&1; then
  fail "restore with wrong password unexpectedly succeeded"
else
  ok "restore with wrong password fails"
fi

if grep -r -a -F -q -- "$marker" "$repo" 2>/dev/null; then
  fail "plaintext marker leaked into repository"
else
  ok "repository contains no plaintext marker"
fi

echo
if [ "$fails" -eq 0 ]; then
  echo "PASS restic-pilot"
  exit 0
fi
echo "FAIL $fails assertion(s)"
exit 1
