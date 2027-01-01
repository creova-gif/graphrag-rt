#!/usr/bin/env bash
# A JSONL manifest stands in for any SaaS export (Notion/Drive/…).
set -euo pipefail
cd "$(dirname "$0")"
cat > /tmp/grt-ex-export.jsonl <<'JSONL'
{"id": "page-1", "text": "Chargeback disputes open within 120 days."}
{"id": "page-2", "text": "Terraform plans run on every pull request."}
JSONL
G="graphrag-rt --index /tmp/grt-ex2-idx.json --journal /tmp/grt-ex2-audit.jsonl"
rm -f /tmp/grt-ex2-idx.json /tmp/grt-ex2-audit.jsonl
$G sync /tmp/grt-ex-export.jsonl
$G query "dispute window"
