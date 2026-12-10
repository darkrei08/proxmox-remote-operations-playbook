#!/usr/bin/env bash
# Privacy scan for published artifacts: repository files and, with --github,
# issue/PR bodies and comments. Prints only the source, the category and the
# line numbers; never echoes the matched value.
#
# Usage:
#   privacy-scan.sh FILE...            scan files
#   git ls-files | privacy-scan.sh -    scan standard input
#   privacy-scan.sh --github           scan issue/PR bodies and comments via gh
set -uo pipefail

patterns=(
  '\b([Cc][Tt]|[Vv][Mm]|[Ll][Xx][Cc])s? ?[0-9]{2,4}\b|\b([Vv][Mm]|[Cc][Tt])-[0-9]{2,4}\b'
  '\b(10\.[0-9]{1,3}|192\.168|172\.(1[6-9]|2[0-9]|3[01]))\.[0-9]{1,3}\.[0-9]{1,3}\b'
  '\b([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b'
  '(BEGIN (RSA|OPENSSH|EC|PGP) PRIVATE KEY|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|xox[baprs]-)'
)
names=('a real guest ID' 'a private IPv4 address' 'a device MAC address' 'credential material')
fail=0

scan_text() {
  local src=$1 text=$2 i lines
  for i in "${!patterns[@]}"; do
    lines=$(printf '%s\n' "$text" | grep -nE "${patterns[$i]}" | cut -d: -f1 | tr '\n' ' ')
    if [ -n "$lines" ]; then
      echo "privacy scan: $src matched ${names[$i]} (lines: ${lines% })"
      fail=1
    fi
  done
}

scan_stream() {
  local src=$1
  scan_text "$src" "$(cat)"
}

if [ "${1:-}" = "--github" ]; then
  command -v gh >/dev/null || { echo "privacy scan: gh not installed" >&2; exit 2; }
  repo=$(gh repo view --json nameWithOwner -q .nameWithOwner) || exit 2
  # Capture first: a scan inside a pipeline would run in a subshell and lose the failure flag.
  for n in $(gh issue list --state all --limit 200 --json number -q '.[].number'); do
    scan_text "issue #$n body" "$(gh issue view "$n" --json body -q .body)"
    scan_text "issue #$n comments" "$(gh api "repos/$repo/issues/$n/comments" --paginate --jq '.[].body')"
  done
  for n in $(gh pr list --state all --limit 200 --json number -q '.[].number'); do
    scan_text "PR #$n body" "$(gh pr view "$n" --json body -q .body)"
    scan_text "PR #$n comments" "$(gh api "repos/$repo/issues/$n/comments" --paginate --jq '.[].body')"
  done
elif [ "${1:-}" = "-" ]; then
  scan_stream "stdin"
else
  [ $# -gt 0 ] || { echo "usage: $0 FILE... | - | --github" >&2; exit 2; }
  for f in "$@"; do
    scan_text "$f" "$(cat "$f")"
  done
fi

[ $fail -eq 0 ] && echo "privacy scan: PASS"
exit $fail
