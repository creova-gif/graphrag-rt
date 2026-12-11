from graphrag_rt.models import Chunk, Edge, EdgeKind, content_hash


def test_chunk_identity_is_normalized_text() -> None:
    a = Chunk.from_text("d1", "Hello   world\n", para_index=0, valid_from=0.0)
    b = Chunk.from_text("d2", "Hello world", para_index=3, valid_from=5.0)
    assert a.sha256 == b.sha256  # same normalized text collapses to one record


def test_distinct_text_distinct_hash() -> None:
    assert content_hash("alpha") != content_hash("beta")


def test_superseded_chunk_is_not_current() -> None:
    c = Chunk.from_text("d", "x", 0, valid_from=1.0).model_copy(
        update={"valid_to": 2.0}
    )
    assert not c.is_current()


def test_edge_key_and_supersession() -> None:
    e = Edge(src="a", dst="b", kind=EdgeKind.COOCCURRENCE, valid_from=0.0)
    assert e.key() == ("a", "b", "cooccurrence")
    assert e.is_current()
    old = e.model_copy(update={"valid_to": 9.0})
    assert not old.is_current()
