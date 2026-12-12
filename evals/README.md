# Evaluation Suites — graphrag-rt

Reproducible evals per `docs/evaluation/EVALUATION_METHODOLOGY.md`.
Every results file carries an environment tier (`synthetic`,
`laboratory`, `pilot`, `production`). Nothing here is production proof.

## What exists

| Suite | File | What it measures |
|-------|------|------------------|
| Seeded benchmark | `benchmarks/run_benchmark.py` | hybrid vs vector-only, recall@5 + MRR, re-index p95 |
| Regression gate | `benchmarks/gate.py` | fails on recall/MRR regression vs committed baseline or moat-bar breach |
| Channel ablation | `evals/ablation.py` | per-channel attribution on the same seeded 20-query suite |
| Reliability | `evals/reliability.py` | crash-restore fidelity, snapshot-corruption rejection, malformed-ingest handling, retry idempotency, audit-chain tamper detection |

## Baselines covered (methodology §1)

- *Previous versions* — the gate compares every run to the committed
  baseline in `benchmarks/results.json`.
- *Internal ablations* — single and paired channels isolate each
  channel's contribution.

## Baselines not yet covered

- *Manual customer workflows* — needs a pilot-tier study with real
  operators.
- *Generic foundation-model wrappers* — needs live model access; would
  run at `laboratory` tier.
- *Open-source alternatives / vendors* — needs their runtimes; same
  tier rules apply.

Running an eval below its tier, or presenting synthetic numbers as
production evidence, violates the methodology. Do not do it.
