#!/usr/bin/env bash
# Full loop: sync → query → incremental re-sync → temporal → forget → verify.
set -euo pipefail
cd "$(dirname "$0")"
G="graphrag-rt --index /tmp/grt-ex-idx.json --journal /tmp/grt-ex-audit.jsonl"
rm -f /tmp/grt-ex-idx.json /tmp/grt-ex-audit.jsonl

echo "== sync ==";           $G sync corpus
echo "== query ==";          $G query "password manager" --explain
echo "== incremental ==";    $G sync corpus
echo "== erasure ==";        $G forget fs:infra.md
echo "== verify ==";         $G verify && $G audit-verify
echo "done — state in /tmp/grt-ex-{idx.json,audit.jsonl}"
