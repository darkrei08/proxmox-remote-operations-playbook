#!/usr/bin/env bash
# Offline tests for scripts/checks/privacy-scan.sh: clean input passes, every
# category is detected, and the matched value is never echoed.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
scan="$here/../../scripts/checks/privacy-scan.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fails=0

check() {
  local name=$1 want=$2 got=$3
  if [ "$got" -eq "$want" ]; then
    echo "ok   $name"
  else
    echo "FAIL $name (want exit $want, got $got)"
    fails=$((fails + 1))
  fi
}

printf 'The PBS container has no verify job.\n' >"$tmp/clean.md"
"$scan" "$tmp/clean.md" >/dev/null 2>&1
check "clean file passes" 0 $?

printf 'Restored CT 108 and vm-101-disk-0.\n' >"$tmp/guest.md"
out=$("$scan" "$tmp/guest.md" 2>&1)
check "guest ID detected" 1 $?
case $out in
  *'108'*|*'101'*) echo "FAIL guest ID echoed: $out"; fails=$((fails + 1)) ;;
  *'guest ID'*) echo "ok   guest ID not echoed" ;;
  *) echo "FAIL guest ID message missing: $out"; fails=$((fails + 1)) ;;
esac

printf 'Reach it at 192.168.1.10 on the LAN.\n' >"$tmp/ip.md"
"$scan" "$tmp/ip.md" >/dev/null 2>&1
check "private IPv4 detected" 1 $?

printf 'NIC aa:bb:cc:dd:ee:ff.\n' >"$tmp/mac.md"
"$scan" "$tmp/mac.md" >/dev/null 2>&1
check "MAC detected" 1 $?

printf 'token: ghp_abcdefghijklmnopqrstuvwxyz0123456789\n' >"$tmp/secret.md"
"$scan" "$tmp/secret.md" >/dev/null 2>&1
check "credential detected" 1 $?

printf 'CT 42 and 10.0.0.5\n' | "$scan" - >/dev/null 2>&1
check "stdin mode scans" 1 $?

"$scan" >/dev/null 2>&1
check "no argument is a usage error" 2 $?

# --github must fail on dirty metadata, not only print it (regression: the scan
# used to run inside a pipeline subshell and lose the failure flag).
mkdir -p "$tmp/bin"
cat >"$tmp/bin/gh" <<'GH'
#!/usr/bin/env bash
case "$*" in
  *"repo view"*) echo "owner/repo" ;;
  *"issue list"*) echo 7 ;;
  *"pr list"*) : ;;
  *"issue view"*) echo "guest CT 108" ;;
  *) : ;;
esac
GH
chmod +x "$tmp/bin/gh"
PATH="$tmp/bin:$PATH" "$scan" --github >/dev/null 2>&1
check "github mode fails on dirty metadata" 1 $?

echo
if [ "$fails" -eq 0 ]; then echo "PASS privacy-scan tests"; else echo "FAIL $fails assertion(s)"; exit 1; fi
