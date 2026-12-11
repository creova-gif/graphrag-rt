from graphrag_rt.audit import GENESIS, AuditJournal
from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve


def test_chain_links_and_verifies() -> None:
    j = AuditJournal()
    e1 = j.record("ingest", 1.0, {"doc_id": "d1"})
    e2 = j.record("ingest", 2.0, {"doc_id": "d2"})
    assert e1.prev_hash == GENESIS
    assert e2.prev_hash == e1.digest
    assert j.verify()


def test_tampered_event_breaks_verification() -> None:
    j = AuditJournal()
    j.record("ingest", 1.0, {"doc_id": "d1"})
    j.record("ingest", 2.0, {"doc_id": "d2"})
    j._events[0] = j._events[0].model_copy(
        update={"detail": {"doc_id": "forged"}}
    )
    assert not j.verify()


def test_deleted_event_breaks_chain() -> None:
    j = AuditJournal()
    for i in range(3):
        j.record("ingest", float(i), {"doc_id": f"d{i}"})
    del j._events[1]
    assert not j.verify()


def test_reordered_events_break_chain() -> None:
    j = AuditJournal()
    j.record("a", 1.0, {})
    j.record("b", 2.0, {})
    j._events.reverse()
    assert not j.verify()


def test_ingest_writes_audit_event() -> None:
    idx, emb, j = InMemoryIndex(), HashEmbedder(), AuditJournal()
    ingest_document(idx, emb, "d1", "alpha beta\n\ngamma", at=1.0, journal=j)
    (e,) = j.events()
    assert e.kind == "ingest"
    assert e.detail["doc_id"] == "d1"
    assert e.detail["added"] == "2"
    ingest_document(idx, emb, "d1", "alpha beta\n\ngamma edited", at=2.0, journal=j)
    assert j.events()[1].detail["superseded"] == "1"
    assert j.verify()


def test_retrieve_writes_query_event() -> None:
    idx, emb, j = InMemoryIndex(), HashEmbedder(), AuditJournal()
    ingest_document(idx, emb, "d1", "zebra meridian quartz", at=1.0)
    hits = retrieve(idx, emb, "zebra", journal=j)
    (e,) = j.events()
    assert e.kind == "query"
    assert e.detail["query"] == "zebra"
    assert e.detail["hits"] == hits[0].chunk.sha256


def test_jsonl_roundtrips_events() -> None:
    j = AuditJournal()
    j.record("ingest", 1.0, {"doc_id": "d1"})
    assert '"kind": "ingest"' in j.to_jsonl()
