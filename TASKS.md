# graphrag-rt — Execution Checklist

- [x] Implement paragraph-level SHA-256 diffing so edits only re-index changed chunks and set valid_to on superseded edges
      (evidence: src/graphrag_rt/ingest.py, tests/test_ingest.py; p95 re-index 0.14ms in benchmarks/results.json)
- [x] Implement hybrid RRF merging BM25, dense cosine, and 2-hop graph PageRank scores
      (evidence: src/graphrag_rt/retrieve.py, tests/test_retrieve.py)
- [x] Run 20-query multi-hop + contradictory-update benchmark vs. plain vector RAG
      (evidence: benchmarks/results.json — hybrid recall@5 0.9 vs vector-only 0.5, tier=synthetic)
- [x] Add ee/ pre-retrieval document ACL/RBAC filter test verifying 0% unauthorized chunk leaks
      (evidence: ee/acl.py, tests/test_ee_acl.py — 7 cases incl. adversarial outranking, graph-walk severing, unlicensed deny-all)
