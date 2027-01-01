import math
from typing import Self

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


class _FakeResp:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def read(self) -> bytes:
        import json

        return json.dumps(self._payload).encode()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_openai_embedder_batches_and_normalizes(monkeypatch) -> None:
    import urllib.request

    from graphrag_rt.embeddings import OpenAICompatibleEmbedder

    calls: list[dict] = []

    def fake_urlopen(req, timeout=0.0):
        import json

        calls.append(json.loads(req.data))
        # return rows shuffled to prove index ordering is honored
        data = [
            {"index": i, "embedding": [3.0, 4.0]}
            for i in range(len(calls[-1]["input"]))
        ]
        return _FakeResp({"data": list(reversed(data))})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    e = OpenAICompatibleEmbedder(
        model="m", api_key="k", base_url="http://x", dim=2, batch_size=2
    )
    vecs = e.embed(["a", "b", "c"])
    assert len(calls) == 2  # batched 2 + 1
    assert len(vecs) == 3
    assert math.isclose(sum(v * v for v in vecs[0]), 1.0, rel_tol=1e-9)


def test_openai_embedder_sends_auth_and_model(monkeypatch) -> None:
    import urllib.request

    from graphrag_rt.embeddings import OpenAICompatibleEmbedder

    seen: dict = {}

    def fake_urlopen(req, timeout=0.0):
        seen["auth"] = req.headers["Authorization"]
        seen["url"] = req.full_url
        return _FakeResp({"data": [{"index": 0, "embedding": [1.0]}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    OpenAICompatibleEmbedder(
        model="text-embedding-3-small",
        api_key="sk-test",
        base_url="http://localhost:11434/v1/",
        dim=1,
    ).embed(["x"])
    assert seen["auth"] == "Bearer sk-test"
    assert seen["url"] == "http://localhost:11434/v1/embeddings"


def test_openai_embedder_errors(monkeypatch) -> None:
    import urllib.error
    import urllib.request

    import pytest

    from graphrag_rt.embeddings import OpenAICompatibleEmbedder

    with pytest.raises(ValueError, match="api_key"):
        OpenAICompatibleEmbedder(model="m", api_key="")

    def boom(req, timeout=0.0):
        raise urllib.error.HTTPError(
            req.full_url, 401, "unauthorized", {}, None
        )

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    e = OpenAICompatibleEmbedder(model="m", api_key="k", dim=1)
    with pytest.raises(RuntimeError, match="HTTP 401"):
        e.embed(["x"])

    def wrong_dim(req, timeout=0.0):
        return _FakeResp(
            {"data": [{"index": 0, "embedding": [1.0, 2.0, 3.0]}]}
        )

    monkeypatch.setattr(urllib.request, "urlopen", wrong_dim)
    with pytest.raises(RuntimeError, match="dim mismatch"):
        e.embed(["x"])
