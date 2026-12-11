# Implementation Plan — graphrag-rt

Goal: build the streaming paragraph-diff Graph-Vector RAG engine described in
`PROJECT_SPEC.md` and `TASKS.md`, under the invariants in `AGENTS.md` and
`CLAUDE.md`. The full Google Doc spec was inaccessible (HTTP 401) at planning
time, so this plan is grounded in the repository documents only.

## Domain model

The engine reduces to three typed records and one protocol:

- `Chunk(doc_id, text, sha256, span, valid_from, valid_to)` — content-hash
  addressed. `valid_to=None` means current.
- `Edge(src, dst, kind, valid_from, valid_to)` — temporal versioning lives in
  the record, not in scattered conditionals.
- `Index` — protocol over three stores: inverted index (BM25), vector store
  (cosine), adjacency map (PageRank).
- `EmbeddingProvider` — protocol; a deterministic stdlib embedder keeps OSS
  tests and benchmarks reproducible without external model calls.

## PR sequence

| PR | Change | Depends on |
|----|--------|-----------|
| PR-1 | Governance scaffolding: THREAT_MODEL, SECURITY, moat_register.yaml, ADR-0001 | trunk |
| PR-2 | Domain model + in-memory index stores + deterministic embedder | PR-1 |
| PR-3 | Paragraph-diff incremental indexer, valid_to supersession | PR-2 |
| PR-4 | Hybrid retrieval: BM25 + cosine + 2-hop PageRank, RRF merge | PR-3 |
| PR-5 | Seeded 20-query benchmark vs plain vector RAG | PR-4 |
| PR-6 | ee/ pre-retrieval ACL/RBAC filter, 0% leak test | PR-4 |

PR-5 and PR-6 are independent of each other once PR-4 lands.
PR-6 is review-gated (security interaction).

## Verification contract

Every PR carries unit, live, and perf evidence:

- Unit: pytest under `tests/` (or `ee/tests/`), `mypy --strict`, `ruff`.
- Live: the real surface driven end to end with a concrete pass predicate.
- Perf: seeded reproducible numbers in `benchmarks/`. The moat claim is
  incremental re-index under 100ms; the baseline is measured before the number
  is claimed.

## Open assumptions (flagged as guesses)

- Edge semantics: rule-based entity co-occurrence edges for v1. The Google Doc
  may specify a different extraction model.
- Contradictory-update scoring in the benchmark: recall on post-update current
  facts, pending spec access.
