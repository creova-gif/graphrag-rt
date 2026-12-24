import pytest

from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.models import Chunk, Edge, EdgeKind


def _chunk(text: str, para_index: int = 0, t: float = 0.0) -> Chunk:
    return Chunk.from_text("doc", text, para_index=para_index, valid_from=t)


def _index() -> InMemoryIndex:
    return InMemoryIndex()


def test_upsert_and_current_projection() -> None:
    idx, emb = _index(), HashEmbedder()
    c = _chunk("alpha beta gamma")
    idx.upsert_chunk(c, emb.embed([c.text])[0])
    assert idx.chunks() == (c,)
    assert idx.doc_count() == 1
    assert idx.vector(c.sha256) is not None


def test_duplicate_current_chunk_rejected() -> None:
    idx, emb = _index(), HashEmbedder()
    c = _chunk("alpha")
    idx.upsert_chunk(c, emb.embed([c.text])[0])
    with pytest.raises(ValueError):
        idx.upsert_chunk(c, emb.embed([c.text])[0])


def test_supersede_preserves_history_and_time_travel() -> None:
    idx, emb = _index(), HashEmbedder()
    c = _chunk("old text", t=1.0)
    idx.upsert_chunk(c, emb.embed([c.text])[0])
    idx.supersede_chunks([c.sha256], valid_to=5.0)
    # same identity, one current version flag-flipped -> not current anymore
    assert idx.chunks() == ()
    assert idx.doc_count() == 0
    # time travel still sees it
    (past,) = idx.chunks(at=2.0)
    assert past.sha256 == c.sha256 and past.valid_to is None


def test_edge_lifecycle() -> None:
    idx = _index()
    e = Edge(src="a", dst="b", kind=EdgeKind.NEXT, valid_from=0.0)
    idx.upsert_edge(e)
    assert idx.edges() == (e,)
    idx.supersede_edges_touching(["a"], valid_to=3.0)
    assert idx.edges() == ()
    (past,) = idx.edges(at=1.0)
    assert past.src == "a"


def test_postings_and_lengths_track_current_only_via_avg() -> None:
    idx, emb = _index(), HashEmbedder()
    a = _chunk("one two three")
    b = _chunk("four five", para_index=1)
    for c in (a, b):
        idx.upsert_chunk(c, emb.embed([c.text])[0])
    assert idx.postings("two") == {a.sha256: 1}
    assert idx.chunk_len(a.sha256) == 3
    assert idx.avg_chunk_len() == 2.5
    idx.supersede_chunks([b.sha256], valid_to=1.0)
    assert idx.avg_chunk_len() == 3.0  # superseded chunk leaves the average


def test_chunk_versions_exposes_full_history() -> None:
    idx, emb = _index(), HashEmbedder()
    c = _chunk("mutable fact", t=1.0)
    idx.upsert_chunk(c, emb.embed([c.text])[0])
    idx.supersede_chunks([c.sha256], valid_to=3.0)
    history = idx.chunk_versions(c.sha256)
    assert len(history) == 2
    assert history[0].valid_to is None  # live record, supersede-flip follows
    assert history[1].valid_to == 3.0
    assert idx.chunk_versions("unknown") == ()


def test_edge_versions_exposes_full_history() -> None:
    idx = _index()
    e = Edge(src="a", dst="b", kind=EdgeKind.NEXT, valid_from=0.0)
    idx.upsert_edge(e)
    idx.supersede_edges([e.key()], valid_to=4.0)
    history = idx.edge_versions(e.key())
    assert len(history) == 2
    assert history[0].valid_to is None
    assert history[1].valid_to == 4.0
    assert idx.edge_versions(("x", "y", "NEXT")) == ()


def test_as_of_after_supersede_hides_dead_chunk() -> None:
    # Regression: a superseded chunk must not leak into as-of queries at
    # times after its valid_to — the flip record blocks the open one.
    idx = InMemoryIndex()
    ingest_document(idx, HashEmbedder(), "d", "v1 para", at=1.0)
    ingest_document(idx, HashEmbedder(), "d", "v2 para", at=2.0)
    assert [c.text for c in idx.chunks(at=1.5)] == ["v1 para"]
    assert [c.text for c in idx.chunks(at=2.5)] == ["v2 para"]
