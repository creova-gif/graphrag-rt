import json
from pathlib import Path

from benchmarks.gate import check
from benchmarks.run_benchmark import RESULTS_PATH, run_benchmark


def test_gate_passes_against_committed_baseline() -> None:
    baseline = json.loads(Path(RESULTS_PATH).read_text())
    assert check(run_benchmark(), baseline) == []


def test_gate_flags_recall_regression() -> None:
    baseline = json.loads(Path(RESULTS_PATH).read_text())
    current = run_benchmark()
    current["hybrid"]["recall_at_k"] = 0.0
    assert any("recall regressed" in f for f in check(current, baseline))


def test_gate_flags_moat_breach() -> None:
    baseline = json.loads(Path(RESULTS_PATH).read_text())
    current = run_benchmark()
    current["latency_ms"]["reindex_p95"] = 500.0
    assert any("moat" in f for f in check(current, baseline))
