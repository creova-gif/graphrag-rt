# Contributing

## Setup

```bash
pip install -e .   # or: pip install pytest ruff mypy pydantic
```

Requires Python 3.12+.

## Verification gates

Every change must pass all four gates before landing:

```bash
ruff check src tests benchmarks ee
mypy --strict src benchmarks ee
pytest
mv ee /tmp/ee-check && pytest tests; code=$?; mv /tmp/ee-check ee; exit $code
```

The last gate is the **open-core invariant**: the core suite must pass
with `ee/` deleted. Never import `ee.*` unconditionally from `src/`.

## Benchmark & eval discipline

- `python -m benchmarks.gate` compares a fresh run against the
  committed `benchmarks/results.json` baseline. If you intentionally
  change measured behavior, regenerate with `--update` and say why in
  the commit message.
- All published numbers must carry an evaluation tier
  (`docs/evaluation/EVALUATION_METHODOLOGY.md`). `tier=synthetic`
  results may not be presented as real-corpus claims.
- Record negative findings in `experiments/` — they are evidence, not
  waste.

## Moat register

`docs/strategy/moat_register.yaml` is the honest ledger of
defensibility claims and maturity gates (M0–M6). Update it when a
capability, benchmark, or gate advances. Never classify a documented
plan as an implemented moat.

## Design decisions

Non-trivial architectural choices get an ADR in `docs/adr/` — follow
the structure of `0001-domain-model.md`.

## Release

1. Move the completed `CHANGELOG.md` entries from `Unreleased` into a
   dated version section.
2. Keep `pyproject.toml` and `graphrag_rt.__version__` on the same
   version.
3. Verify the full gates, then build `python -m build --sdist --wheel`.
4. Commit the release metadata and tag it `vX.Y.Z`.
5. Pushing a `v*` tag runs `.github/workflows/release.yml`: it builds
   the artifacts and publishes through PyPI Trusted Publishing from the
   `pypi` GitHub environment. External setup still required before the
   first publish: a GitHub remote, a PyPI project/trusted publisher for
   this workflow, and the protected `pypi` environment.
