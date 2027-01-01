#!/usr/bin/env bash
# Document ACLs (ee/): grant, role-assign, restricted query, offboard.
# Needs the repo checkout (ee/ isn't in the wheel) and SORVEX_LICENSE_KEY.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="../src:.."
export SORVEX_LICENSE_KEY="${SORVEX_LICENSE_KEY:?pilot key required}"
G="python -m graphrag_rt.cli --index /tmp/grt-ex4-idx.json --journal /tmp/grt-ex4-audit.jsonl --acl /tmp/grt-ex4-acl.json"
rm -f /tmp/grt-ex4-{idx.json,audit.jsonl,acl.json}

$G sync corpus
$G acl grant alice fs:incident.md
$G acl grant-role readers fs:infra.md
$G acl assign bob readers
echo "== alice (granted incident.md) =="
$G query chargebacks --principal alice
echo "== bob (reader role → infra.md only) =="
$G query chargebacks --principal bob
$G acl offboard alice
echo "== alice after offboard =="
$G query chargebacks --principal alice
