# graphrag-rt: Real-Time Incremental Graph-Vector RAG Engine

- **Full Spec:** [graphrag-rt: Real-Time Incremental Graph-Vector RAG Engine](https://docs.google.com/document/d/1OOCnfgyVHsnyfaO1jS9IS-gl41SgoTa8jIXPS1B1mnk/edit?usp=drivesdk&ouid=110227624285917376281)
- **Roadmap:** [00 - Sorvex Labs](https://docs.google.com/document/d/1mg1C239N5HJAvd8HAl2oJxnJRkkxJv0Fdq8p9hslbyA/edit?usp=drivesdk&ouid=110227624285917376281)

## Goal
Streaming paragraph-diff Graph-Vector RAG with temporal fact versioning and hybrid BM25/vector/PageRank retrieval.

## Day 1–5 Quickstart
- [x] Implement paragraph-level SHA-256 diffing so edits only re-index changed chunks and set valid_to on superseded edges
- [x] Implement hybrid RRF merging BM25, dense cosine, and 2-hop graph PageRank scores
- [x] Run 20-query multi-hop + contradictory-update benchmark vs. plain vector RAG
- [x] Add ee/ pre-retrieval document ACL/RBAC filter test verifying 0% unauthorized chunk leaks
