# EXP-002: Set iteration order leaks hash randomization into rankings

- **Date:** 2026-12-12 (PR-8 gate development)
- **Hypothesis:** Retrieval scoring is deterministic — same corpus, same
  query, same ranking — because every computation is pure.
- **Baseline:** `benchmarks/results.json`, `tier=synthetic`, seed=7.
- **Negative finding:** MRR differed across processes (0.75 vs 0.707)
  while recall stayed identical. Cause: `set` iteration order in CPython
  depends on `PYTHONHASHSEED`, and the ranking path iterated sets —
  PageRank accumulated graph scores over unordered neighbor sets and RRF
  walked unordered channel sets. Float addition is not associative, so
  order-dependent accumulation produced different near-tie scores, which
  flipped gold ranks 5↔6↔7 between processes. Recall was unaffected
  because the flips stayed inside top-5.
- **Fix:** Sort every set-driven iteration in `retrieve.py` before
  scoring (neighbors, personalization seeds, RRF candidate sets).
- **Lesson:** Deterministic-by-purity fails the moment iteration order
  is input-dependent. Any score accumulated over an unordered collection
  is a latent flake — sort the iteration or use ordered containers.
  Verified: two fresh-process runs now produce byte-identical results.
