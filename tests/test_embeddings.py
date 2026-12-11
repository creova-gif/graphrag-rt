import math

from graphrag_rt.embeddings import HashEmbedder


def test_deterministic() -> None:
    e = HashEmbedder(dim=64)
    assert e.embed(["alpha beta"]) == e.embed(["alpha beta"])


def test_normalized() -> None:
    (v,) = HashEmbedder(dim=64).embed(["the quick brown fox"])
    assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0, rel_tol=1e-9)


def test_related_texts_closer_than_unrelated() -> None:
    e = HashEmbedder(dim=512)
    a, b, c = e.embed(
        ["graph retrieval augmented", "graph retrieval engine", "zebra quilt yarn"]
    )
    sim_ab = sum(x * y for x, y in zip(a, b, strict=True))
    sim_ac = sum(x * y for x, y in zip(a, c, strict=True))
    assert sim_ab > sim_ac


def test_dim_validation() -> None:
    import pytest

    with pytest.raises(ValueError):
        HashEmbedder(dim=0)
