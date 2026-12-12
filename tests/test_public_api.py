import json

import pytest

import graphrag_rt
from graphrag_rt import (
    AuditJournal,
    FilesystemSource,
    HashEmbedder,
    InMemoryIndex,
    ingest_document,
    retrieve,
    sync_index,
)


def test_public_surface_exports() -> None:
    missing = [n for n in graphrag_rt.__all__ if not hasattr(graphrag_rt, n)]
    assert missing == []
    assert isinstance(graphrag_rt.__version__, str)


def test_end_to_end_via_public_api() -> None:
    idx, journal = InMemoryIndex(), AuditJournal()
    emb = HashEmbedder()
    ingest_document(
        idx, emb, "d1", "alpha beacon\n\nbeta relay", at=1.0, journal=journal
    )
    hits = retrieve(idx, emb, "alpha", top_k=2, journal=journal)
    assert hits[0].chunk.text == "alpha beacon"
    assert journal.verify()


def test_journal_round_trip_and_tamper_rejection() -> None:
    journal = AuditJournal()
    journal.record("ingest", 1.0, {"doc_id": "d"})
    journal.record("query", 2.0, {"query": "q", "hits": "x"})
    loaded = AuditJournal.from_jsonl(journal.to_jsonl())
    assert loaded.events() == journal.events()

    lines = journal.to_jsonl().splitlines()
    forged = json.loads(lines[0])
    forged["kind"] = "forged"
    forged_lines = [json.dumps(forged, sort_keys=True), *lines[1:]]
    with pytest.raises(ValueError, match="verification"):
        AuditJournal.from_jsonl("\n".join(forged_lines))

    truncated = AuditJournal.from_jsonl(lines[0])
    assert len(truncated.events()) == 1


def test_empty_journal_round_trip() -> None:
    assert AuditJournal.from_jsonl("").events() == ()


def test_filesystem_source_importable(tmp_path) -> None:
    (tmp_path / "a.md").write_text("x para")
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(idx, emb, FilesystemSource(tmp_path))
    assert rep.docs_seen == 1
