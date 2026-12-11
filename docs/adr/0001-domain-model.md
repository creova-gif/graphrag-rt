# ADR-0001: Core domain model and storage

## Status

Accepted.

## Context

The spec requires paragraph-level diffing, temporal fact versioning, and
hybrid retrieval over BM25, dense vectors, and a chunk graph. We need a data
shape that makes temporal supersession and incremental indexing natural
rather than bolted on.

## Decision

- `Chunk` is addressed by the SHA-256 of its normalized text. Identical
  paragraphs across edits collapse to one record; unchanged chunks are reused
  wholesale on re-ingest.
- `Edge` carries `valid_from`/`valid_to`. Supersession sets `valid_to` on the
  old record; nothing is deleted, so as-of queries and audits stay possible.
- One `Index` protocol fronts three stores: inverted index (BM25), vector
  store (cosine), adjacency map (PageRank). Stores share chunk identity.
- `EmbeddingProvider` is a protocol. OSS ships `HashEmbedder`, a deterministic
  stdlib embedder, so tests and benchmarks are reproducible offline. Real
  model adapters plug in behind the same protocol later.
- Storage is in-memory for v1. Durability is a later ADR; the protocol
  boundary is where a persistent store would attach.

## Consequences

- Illegal states become unrepresentable: a superseded edge cannot masquerade
  as current because queries filter on `valid_to is None` at the store level.
- Benchmarks run offline and deterministically (seeded corpus, hash
  embeddings), satisfying AGENTS.md rule 2.
- Vector quality of `HashEmbedder` is weak by design; the benchmark measures
  the *relative* delta of hybrid vs vector-only on the same embedder, so the
  comparison stays honest.
