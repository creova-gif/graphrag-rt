"""Benchmark regression gate (EVALUATION_METHODOLOGY §1.4).

Compares a fresh ``run_benchmark()`` against the committed baseline in
``benchmarks/results.json``. Fails on any recall/MRR regression, loss of
the hybrid-over-vector advantage, or incremental re-indexing breaching
the documented moat bar. Query latency is reported, not gated — wall
clock is not comparable across machines.

Usage::

    python -m benchmarks.gate           # check, exit 0/1
    python -m benchmarks.gate --update  # accept current as new baseline
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from benchmarks.run_benchmark import RESULTS_PATH, run_benchmark

REINDEX_MOAT_MS = 100.0


def check(current: dict[str, Any], baseline: dict[str, Any]) -> list[str]:
    """Return a list of failure messages; empty means the gate passes."""
    failures: list[str] = []
    h, b = current["hybrid"], baseline["hybrid"]
    if current["seed"] != baseline["seed"]:
        failures.append(
            f"seed changed {baseline['seed']} -> {current['seed']}"
        )
    if current["tier"] != "synthetic":
        failures.append("missing required tier=synthetic tag")
    if h["recall_at_k"] < b["recall_at_k"]:
        failures.append(
            f"hybrid recall regressed {b['recall_at_k']} -> {h['recall_at_k']}"
        )
    if h["mrr"] < b["mrr"]:
        failures.append(f"hybrid MRR regressed {b['mrr']} -> {h['mrr']}")
    if h["recall_at_k"] < current["vector_only"]["recall_at_k"]:
        failures.append("hybrid no longer beats vector-only baseline")
    if "expansion" in baseline:
        e, eb = current["expansion"], baseline["expansion"]
        if e["recall_at_k"] < eb["recall_at_k"]:
            failures.append(
                f"expansion recall regressed "
                f"{eb['recall_at_k']} -> {e['recall_at_k']}"
            )
    lat = current["latency_ms"]
    if lat["reindex_p95"] > REINDEX_MOAT_MS:
        failures.append(
            f"reindex p95 {lat['reindex_p95']:.1f}ms breaches {REINDEX_MOAT_MS}ms moat bar"
        )
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()

    current = run_benchmark()
    if args.update:
        RESULTS_PATH.write_text(json.dumps(current, indent=2) + "\n")
        print(f"baseline updated -> {RESULTS_PATH}")
        return 0
    if not RESULTS_PATH.exists():
        print(f"no baseline at {RESULTS_PATH}; run with --update")
        return 1
    baseline = json.loads(RESULTS_PATH.read_text())
    failures = check(current, baseline)
    if failures:
        for f in failures:
            print(f"FAIL {f}")
        return 1
    print(
        f"gate ok: recall {current['hybrid']['recall_at_k']} >= "
        f"{baseline['hybrid']['recall_at_k']}, reindex "
        f"{current['latency_ms']['reindex_p95']:.2f}ms < {REINDEX_MOAT_MS}ms"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
