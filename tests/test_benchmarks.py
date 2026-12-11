from benchmarks.run_benchmark import run_benchmark


def test_benchmark_runs_and_tags_synthetic_tier() -> None:
    res = run_benchmark()
    assert res["tier"] == "synthetic"
    assert res["queries"] == 20
    assert 0.0 <= res["hybrid"]["recall_at_k"] <= 1.0


def test_hybrid_beats_or_matches_vector_only_on_seeded_suite() -> None:
    res = run_benchmark()
    assert res["hybrid"]["recall_at_k"] >= res["vector_only"]["recall_at_k"]


def test_incremental_reindex_under_moat_threshold() -> None:
    res = run_benchmark()
    # MOAT-1 claim: sub-100ms paragraph-diff re-indexing.
    assert res["latency_ms"]["reindex_p95"] < 100.0
