#!/usr/bin/env bash
# Real embeddings: needs OPENAI_API_KEY (or OPENAI_BASE_URL → Ollama).
set -euo pipefail
cd "$(dirname "$0")"
: "${OPENAI_API_KEY:?set OPENAI_API_KEY or point OPENAI_BASE_URL at Ollama}"
G="graphrag-rt --embedder openai --index /tmp/grt-ex3-idx.json --journal /tmp/grt-ex3-audit.jsonl"
rm -f /tmp/grt-ex3-idx.json /tmp/grt-ex3-audit.jsonl
$G sync corpus
# Paraphrase: no shared vocabulary with "chargebacks"/"dispute" words
# in the query — hash embedder misses this, semantic embedder won't.
$G query "how do I contest a customer payment reversal"
