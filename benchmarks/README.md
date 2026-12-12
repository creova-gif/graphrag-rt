# Benchmarks — graphrag-rt

Seeded, reproducible benchmark harness per
`docs/evaluation/EVALUATION_METHODOLOGY.md`.

## What runs

| Command | Output | Purpose |
|---------|--------|---------|
| `python -m benchmarks.run_benchmark` | `benchmarks/results.json` | hybrid vs vector-only recall@5 + MRR, re-index p95 |
| `python -m benchmarks.gate` | exit 0/1 | fails on recall/MRR regression vs committed baseline or 100ms moat-bar breach |

Both need `PYTHONPATH=src` when the package isn't installed.

## Methodology

- **Corpus:** `benchmarks/corpus.py`, `build_corpus(seed=7)`. 50 docs,
  20 queries — 10 multi-hop (lexically unreachable gold, graph must
  carry) and 10 contradictory-update (5 current-state, 5 as-of).
- **Tier:** `synthetic`. Every results file tags its tier per
  EVALUATION_METHODOLOGY §3. Synthetic numbers are never pilot or
  production evidence.
- **Latency gating:** p95 is gated against the absolute 100ms moat bar,
  not the committed baseline — wall-clock is not portable across
  machines. recall/MRR are gated against `results.json`, which is
  deterministic (see `experiments/002`).
- **Determinism:** `HashEmbedder` is a stdlib-only deterministic
  embedder. Two runs at the same seed produce identical scores. A run
  that doesn't reproduce `results.json` is a regression, not noise.

## What is not measured here

- Foundation-model, vendor, or manual-workflow baselines — see
  `evals/README.md` for the tier each requires.
