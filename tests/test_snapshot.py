import copy

import pytest

from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve


def _populated() -> tuple[InMemoryIndex, HashEmbedder]:
    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(idx, emb, "d1", "alpha beta\n\ngamma delta", at=1.0)
    ingest_document(idx, emb, "d2", "shared token bridge\n\nsolo tail", at=2.0)
    ingest_document(idx, emb, "d1", "alpha beta\n\ngamma delta v2", at=3.0)
    return idx, emb


def test_round_trip_preserves_state_and_results() -> None:
    idx, emb = _populated()
    before = retrieve(idx, emb, "alpha beta", top_k=5)
    restored = InMemoryIndex.load(idx.dump())
    assert {c.sha256 for c in restored.chunks()} == {
        c.sha256 for c in idx.chunks()
    }
    assert {e.key() for e in restored.edges()} == {
        e.key() for e in idx.edges()
    }
    after = retrieve(restored, emb, "alpha beta", top_k=5)
    assert [h.chunk.sha256 for h in after] == [
        h.chunk.sha256 for h in before
    ]


def test_restore_preserves_version_history() -> None:
    idx, _emb = _populated()
    restored = InMemoryIndex.load(idx.dump())
    # The v1 chunk was superseded at t=3.0; time travel must still work.
    old = {c.text for c in restored.chunks(at=2.5)}
    assert "gamma delta" in old
    assert len(restored.edges(at=2.5)) == len(idx.edges(at=2.5))


def test_corrupted_snapshot_rejected() -> None:
    idx, _ = _populated()
    payload = idx.dump()
    payload["docs"]["d1"] = ["forged"]
    with pytest.raises(ValueError, match="checksum"):
        InMemoryIndex.load(payload)


def test_truncated_snapshot_rejected() -> None:
    idx, _ = _populated()
    payload = idx.dump()
    del payload["vectors"]
    with pytest.raises((ValueError, KeyError)):
        InMemoryIndex.load(payload)


def test_empty_index_round_trip() -> None:
    restored = InMemoryIndex.load(InMemoryIndex().dump())
    assert restored.chunks() == ()
    assert restored.edges() == ()


def test_dump_is_pure() -> None:
    idx, _ = _populated()
    snap = idx.dump()
    assert idx.dump() == snap  # snapshotting does not mutate
    assert copy.deepcopy(snap) == idx.dump()
