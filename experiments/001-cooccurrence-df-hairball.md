# EXP-001: Fixed co-occurrence document-frequency threshold hairballs the graph

- **Date:** 2026-12-12 (PR-5 development)
- **Hypothesis:** A co-occurrence edge between two chunks is meaningful when
  they share a "distinctive" token — one appearing in at most 50 chunks
  (`df <= 50`, a fixed absolute threshold).
- **Baseline:** Seeded benchmark corpus, `tier=synthetic`, seed=7,
  20 queries (10 multi-hop, 10 contradictory-update).
- **Negative finding:** With a fixed `df <= 50` the threshold never binds on
  a small corpus — the corpus had ~50 live chunks total, so *every* token
  qualified as distinctive. Shared template vocabulary ("connects",
  "relay", "mesh") linked the multi-hop chain docs into one hairball:
  816 co-occurrence edges. Personalized PageRank diffused into the
  template skeleton and the graph channel scored ~0 for every multi-hop
  query. Hybrid and vector-only both measured recall@5 = 0.5, hiding the
  bug behind identical baselines.
- **Fix:** Scale the threshold with corpus size — a token is distinctive
  when `df <= max(2, live_chunks / 10)` (`DISTINCTIVE_DF_RATIO` in
  `ingest.py`). Post-fix: hybrid recall@5 0.9 vs vector-only 0.55.
- **Lesson:** Any "rare/distinctive" predicate expressed as an absolute
  count silently changes meaning with corpus size. Thresholds on
  document frequency must be ratios of the live collection.
