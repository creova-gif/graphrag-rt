# graphrag-rt — Execution Checklist

- [ ] Implement paragraph-level SHA-256 diffing so edits only re-index changed chunks and set valid_to on superseded edges
- [ ] Implement hybrid RRF merging BM25, dense cosine, and 2-hop graph PageRank scores
- [ ] Run 20-query multi-hop + contradictory-update benchmark vs. plain vector RAG
- [ ] Add ee/ pre-retrieval document ACL/RBAC filter test verifying 0% unauthorized chunk leaks
