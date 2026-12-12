# EXP-003: HashEmbedder's cosine channel is noise-level on the synthetic suite

- **Date:** 2026-12-12 (PR-9 ablation)
- **Hypothesis:** Three-channel RRF fusion (BM25 + cosine + graph) is
  strictly better than any subset.
- **Baseline:** `evals/results.json`, `tier=synthetic`, seed=7, 20 queries.
- **Negative finding:** `bm25_graph` recall@5 = 1.0 while `full` = 0.9.
  The cosine channel contributed nothing and actively pushed 2 gold
  chunks below rank 5. `cosine_only` scored 0.55 — roughly the lexical
  floor — consistent with `HashEmbedder` being a deterministic bag-of-
  hashed-tokens stand-in, not a semantic embedder (ADR-0001 predicted
  exactly this: it exists for reproducibility, not quality).
- **Disposition:** Keep `full` as the product default. The synthetic
  tier cannot prove cosine's value; with a real `EmbeddingProvider` the
  ablation should be re-run before drawing conclusions about dense
  channels. The eval is the artifact that will show it.
- **Lesson:** An ablation suite earns its keep by making weak components
  visible rather than assumed helpful. A channel scoring below the
  lexical baseline is a signal about the component, not the fusion.
