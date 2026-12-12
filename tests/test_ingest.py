from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.models import EdgeKind

TEXT_V1 = "alpha beta gamma delta\n\nshared pivot sentence\n\ntail paragraph one"

TEXT_V2 = "alpha beta gamma delta\n\nshared pivot sentence\n\ntail paragraph edited"


def _setup() -> tuple[InMemoryIndex, HashEmbedder]:
    return InMemoryIndex(), HashEmbedder()


def test_first_ingest_adds_all_and_links_sequence() -> None:
    idx, emb = _setup()
    rep = ingest_document(idx, emb, "d1", TEXT_V1, at=1.0)
    assert rep.chunks_added == 3
    assert rep.chunks_reused == 0
    assert idx.doc_count() == 3
    next_edges = [e for e in idx.edges() if e.kind == EdgeKind.NEXT]
    assert len(next_edges) == 2
    assert idx.doc_membership("d1") == {c.sha256 for c in idx.chunks()}


def test_reingest_identical_is_noop() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "d1", TEXT_V1, at=1.0)
    rep = ingest_document(idx, emb, "d1", TEXT_V1, at=2.0)
    assert rep.chunks_added == 0
    assert rep.chunks_reused == 3
    assert rep.chunks_superseded == 0
    assert rep.edges_added == 0
    assert rep.edges_superseded == 0
    assert idx.doc_count() == 3


def test_edit_reindexes_only_changed_paragraph() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "d1", TEXT_V1, at=1.0)
    rep = ingest_document(idx, emb, "d1", TEXT_V2, at=2.0)
    assert rep.chunks_added == 1
    assert rep.chunks_reused == 2
    assert rep.chunks_superseded == 1
    assert idx.doc_count() == 3
    texts = {c.text for c in idx.chunks()}
    assert "tail paragraph edited" in texts
    assert "tail paragraph one" not in texts


def test_superseded_edge_gets_valid_to_and_time_travels() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "d1", TEXT_V1, at=1.0)
    before = idx.edges()
    ingest_document(idx, emb, "d1", TEXT_V2, at=2.0)
    # The NEXT edge into the deleted paragraph is superseded, not deleted.
    dead = {e.key() for e in before} - {e.key() for e in idx.edges()}
    assert dead  # at least one edge died
    # Time travel: at t=1.5 the old edge set is still visible.
    assert {e.key() for e in idx.edges(at=1.5)} == {e.key() for e in before}


def test_deleted_paragraph_leaves_no_trace_in_current() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "d1", TEXT_V1, at=1.0)
    rep = ingest_document(
        idx, emb, "d1", "alpha beta gamma delta", at=2.0
    )
    assert rep.chunks_superseded == 2
    assert idx.doc_count() == 1
    assert all(
        "shared" not in c.text and "tail" not in c.text for c in idx.chunks()
    )


def test_shared_paragraph_survives_other_docs_edit() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "A", TEXT_V1, at=1.0)
    ingest_document(idx, emb, "B", "shared pivot sentence\n\nb only para", at=2.0)
    # shared paragraph is one chunk serving both docs
    shared = next(c for c in idx.chunks() if "shared" in c.text)
    assert idx.referring_docs(shared.sha256) == {"A", "B"}
    # B removes the shared paragraph: chunk stays current for A.
    ingest_document(idx, emb, "B", "b only para", at=3.0)
    assert idx.referring_docs(shared.sha256) == {"A"}
    assert shared.sha256 in {c.sha256 for c in idx.chunks()}


def test_reorder_updates_next_edges() -> None:
    idx, emb = _setup()
    ingest_document(
        idx, emb, "d1", "para alpha one\n\npara beta two", at=1.0
    )
    ingest_document(
        idx, emb, "d1", "para beta two\n\npara alpha one", at=2.0
    )
    next_edges = [e for e in idx.edges() if e.kind == EdgeKind.NEXT]
    assert len(next_edges) == 1
    (e,) = next_edges
    src = idx.vector(e.src)  # edge endpoints are chunk ids
    assert src is not None


def test_empty_text_supersedes_entire_doc() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "d1", TEXT_V1, at=1.0)
    rep = ingest_document(idx, emb, "d1", "", at=2.0)
    assert rep.chunks_added == 0
    assert rep.chunks_superseded == 3
    assert idx.doc_count() == 0
    assert idx.doc_membership("d1") == frozenset()


def test_whitespace_only_text_is_empty() -> None:
    idx, emb = _setup()
    rep = ingest_document(idx, emb, "d1", "  \n\n \n \n\n  ", at=1.0)
    assert rep.chunks_added == 0
    assert idx.doc_count() == 0


def test_unicode_paragraphs_round_trip() -> None:
    idx, emb = _setup()
    rep = ingest_document(
        idx, emb, "d1", "héllo wörld ünïcode\n\nemoji para 🚀", at=1.0
    )
    assert rep.chunks_added == 2
    assert idx.doc_count() == 2


def test_cross_doc_cooccurrence_edge() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "A", "the quilombo treaty anchors trade", at=1.0)
    ingest_document(idx, emb, "B", "quilombo archives describe shipping", at=2.0)
    cooc = [e for e in idx.edges() if e.kind == EdgeKind.COOCCURRENCE]
    assert cooc  # shared distinctive token links chunks across docs
