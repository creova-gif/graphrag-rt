from evals.ablation import ARMS, run_ablation


def test_ablation_runs_all_arms() -> None:
    res = run_ablation()
    assert res["tier"] == "synthetic"
    assert set(res["arms"]) == set(ARMS)
    for arm in res["arms"].values():
        assert 0.0 <= arm["recall_at_k"] <= 1.0


def test_graph_only_is_degenerate_without_seeds() -> None:
    # PageRank has no personalization vector without bm25/cosine hits.
    res = run_ablation()
    assert res["arms"]["graph_only"]["recall_at_k"] == 0.0


def test_full_pipeline_beats_single_channels() -> None:
    res = run_ablation()
    full = res["arms"]["full"]["recall_at_k"]
    assert full >= res["arms"]["cosine_only"]["recall_at_k"]
    assert full >= res["arms"]["bm25_only"]["recall_at_k"]
