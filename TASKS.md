# graphrag-rt — Execution Checklist

- [x] Implement paragraph-level SHA-256 diffing so edits only re-index changed chunks and set valid_to on superseded edges
      (evidence: src/graphrag_rt/ingest.py, tests/test_ingest.py; p95 re-index 0.14ms in benchmarks/results.json)
- [x] Implement hybrid RRF merging BM25, dense cosine, and 2-hop graph PageRank scores
      (evidence: src/graphrag_rt/retrieve.py, tests/test_retrieve.py)
- [x] Run 20-query multi-hop + contradictory-update benchmark vs. plain vector RAG
      (evidence: benchmarks/results.json — hybrid recall@5 0.9 vs vector-only 0.5, tier=synthetic)
- [x] Add ee/ pre-retrieval document ACL/RBAC filter test verifying 0% unauthorized chunk leaks
      (evidence: ee/acl.py, tests/test_ee_acl.py — 7 cases incl. adversarial outranking, graph-walk severing, unlicensed deny-all)
- [x] Add tamper-evident audit journal on ingest and query paths
      (evidence: src/graphrag_rt/audit.py, tests/test_audit.py — hash-chained entries, chain-break detection)
- [x] Add benchmark regression gate against committed baseline, wired into CI
      (evidence: benchmarks/gate.py, .github/workflows/ci.yml — recall/MRR gated vs results.json, latency gated vs 100ms moat bar)
- [x] Add channel-ablation eval suite over the seeded benchmark
      (evidence: evals/ablation.py, evals/results.json — bm25+graph recall 1.0 vs bm25 0.5, graph channel carries multi-hop; tier=synthetic)
- [x] Add index snapshot/restore with integrity checksum and malformed-input hardening
      (evidence: src/graphrag_rt/index.py dump/load, tests/test_snapshot.py, tests/test_ingest.py — corrupted/truncated snapshots rejected, empty/whitespace/unicode ingest cases)
- [x] Add reliability/failure-recovery eval suite
      (evidence: evals/reliability.py, evals/reliability_results.json — 17/17 checks across 5 scenarios; tier=synthetic)
- [x] Record experiment hypotheses, baselines, and negative findings in experiments/
      (evidence: experiments/001–003 — df hairball, nondeterministic ranking, cosine noise)
- [x] Add DocumentSource connector seam with filesystem reference impl and fail-safe sync
      (evidence: src/graphrag_rt/connectors.py, tests/test_connectors.py — delete propagation only on clean fetch; source failure never erases; namespaced doc_ids; retry converges)
- [x] Add query-time provenance: witness paths for graph-carried hits
      (evidence: retrieve.py explain=True + ScoredChunk.witness_path, tests/test_retrieve.py — shortest seed->hit edge path, deterministic; empty without explain)
- [x] Add graphrag-rt CLI with persistent checksummed snapshot + journal
      (evidence: src/graphrag_rt/cli.py, tests/test_cli.py — add/sync/query/history/audit-verify/verify; corrupt snapshot and forged journal abort on load)
- [x] Add ArchiveSource connector proving the DocumentSource seam across packaged corpora
      (evidence: connectors.py ArchiveSource, tests/test_connectors.py — zip+tar.gz sync, delete propagation, corrupt/missing never erases, member/byte caps, in-memory reads; CLI sync accepts archives)
- [x] Add CLI inspection commands (docs, stats) and record persistence/connector
      decisions in ADR-0002 (evidence: cli.py _cmd_docs/_cmd_stats,
      docs/adr/0002-persistence-and-connectors.md, THREAT_MODEL archive + state-file boundaries)
- [x] Add deterministic query expansion behind expand=/​--expand
      (evidence: text.py expand_terms, retrieve.py weighted BM25, tests —
      suffix-mismatch mechanism + seeded-corpus recall non-regression)
- [x] Add --json machine output and a gated expansion benchmark tier
      (evidence: cli.py _emit_json; corpus.py MORPH_PAIRS + run_benchmark
      expansion metric 0.17→1.0 recall@5; gate.py expansion regression check)
- [x] Add temporal diff and retention compaction commands; fix as-of
  visibility so superseded records never leak into later observations
- [x] Add forget (tombstone) command completing the erasure path with
  compact; record temporal semantics in ADR-0003
- [x] Make CLI state writes atomic (tmp + fsync + rename) so crashes can
  never leave torn snapshots or journals
- [x] Cut the 0.2.0 release metadata and gate release artifact builds in CI
      (evidence: pyproject.toml, src/graphrag_rt/__init__.py, CHANGELOG.md, .github/workflows/ci.yml; `uv build` produces sdist + wheel)
- [x] Add tag-triggered PyPI Trusted Publishing release workflow and document external setup
      (evidence: .github/workflows/release.yml, CONTRIBUTING.md)
