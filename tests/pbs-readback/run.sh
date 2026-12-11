#!/bin/sh
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
export PATH="$ROOT/tests/pbs-readback/fakebin:$PATH"
AP=${ANSIBLE_PLAYBOOK:-ansible-playbook}
pass=0; failed=0
run_case() {
  name=$1; want=$2; fx=$3
  PBS_FIXTURE_DIR=$ROOT/tests/pbs-readback/fixtures/$fx
  export PBS_FIXTURE_DIR
  log=$(mktemp)
  (cd "$ROOT/ansible" && "$AP" -i "$ROOT/tests/pbs-readback/inventory.ini" \
     playbooks/pve-host-baseline.yml --limit pbs-guest --tags pbs-readback \
     -e pve_host_baseline_pbs_store=pbs-nfs) >"$log" 2>&1
  rc=$?
  if [ "$want" = ok ] && [ "$rc" -eq 0 ]; then echo "PASS $name"; pass=$((pass+1));
  elif [ "$want" = fail ] && [ "$rc" -ne 0 ]; then echo "PASS $name (rc=$rc expected)"; pass=$((pass+1));
  else echo "FAIL $name rc=$rc want=$want"; cat "$log"; failed=$((failed+1)); fi
  rm -f "$log"
}
run_case good ok good
run_case duplicate-id fail dup
run_case bad-json fail badjson
printf '\n%s passed, %s failed\n' "$pass" "$failed"
[ "$failed" -eq 0 ]
