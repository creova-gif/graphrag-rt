from collections.abc import Iterable
from pathlib import Path

from graphrag_rt.connectors import (
    FilesystemSource,
    SourceDocument,
    sync_index,
)
from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_sync_indexes_tree(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "alpha beacon para\n\nbeta para two")
    _write(tmp_path, "sub/b.txt", "gamma hidden in subdir")
    _write(tmp_path, "skip.bin", "not indexed")
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(idx, emb, FilesystemSource(tmp_path, "docs"))
    assert rep.docs_seen == 2
    assert rep.chunks_added == 3
    assert idx.doc_ids() == {"docs:a.md", "docs:sub/b.txt"}
    hits = retrieve(idx, emb, "gamma hidden", top_k=3)
    assert hits and hits[0].chunk.doc_id == "docs:sub/b.txt"


def test_resync_unchanged_is_noop(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "para one\n\npara two")
    idx, emb = InMemoryIndex(), HashEmbedder()
    src = FilesystemSource(tmp_path)
    sync_index(idx, emb, src)
    rep = sync_index(idx, emb, src)
    assert rep.chunks_added == 0 and rep.chunks_superseded == 0
    assert rep.docs_removed == 0 and rep.docs_changed == 0


def test_edit_resyncs_only_changed_doc(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "stable para")
    _write(tmp_path, "b.md", "mutable para v1\n\nmutable tail")
    idx, emb = InMemoryIndex(), HashEmbedder()
    src = FilesystemSource(tmp_path)
    sync_index(idx, emb, src)
    _write(tmp_path, "b.md", "mutable para v2\n\nmutable tail")
    rep = sync_index(idx, emb, src)
    assert rep.docs_changed == 1
    assert rep.chunks_added == 1
    assert rep.chunks_superseded == 1


def test_deleted_file_supersedes_its_chunks(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "stays")
    _write(tmp_path, "gone.md", "doomed content")
    idx, emb = InMemoryIndex(), HashEmbedder()
    src = FilesystemSource(tmp_path)
    sync_index(idx, emb, src)
    (tmp_path / "gone.md").unlink()
    rep = sync_index(idx, emb, src)
    assert rep.docs_removed == 1
    assert "gone" not in {c.text for c in idx.chunks()}


def test_source_failure_never_erases_index(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "precious para")
    idx, emb = InMemoryIndex(), HashEmbedder()
    sync_index(idx, emb, FilesystemSource(tmp_path))
    rep = sync_index(idx, emb, FilesystemSource(tmp_path / "missing"))
    assert rep.docs_removed == 0
    assert rep.errors
    assert idx.doc_count() == 1


def test_per_doc_error_blocks_removal_and_records(tmp_path: Path) -> None:
    class FlakySource:
        source_id = "flaky"

        def fetch(self) -> Iterable[SourceDocument]:
            yield SourceDocument("flaky:ok", "fine para", at=1.0)
            yield SourceDocument(
                "flaky:bad", "", at=0.0, error="PermissionError"
            )

    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(idx, emb, "flaky:bad", "earlier good text", at=0.5)
    rep = sync_index(idx, emb, FlakySource())
    assert rep.errors == [("flaky:bad", "PermissionError")]
    assert rep.docs_removed == 0
    # The unreadable doc's earlier content is preserved, not tombstoned.
    assert any(c.text == "earlier good text" for c in idx.chunks())


def test_retry_after_failure_converges(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "converged para")
    idx, emb = InMemoryIndex(), HashEmbedder()
    src = FilesystemSource(tmp_path)
    fail = sync_index(idx, emb, FilesystemSource(tmp_path / "gone"))
    assert fail.errors
    rep = sync_index(idx, emb, src)
    assert rep.errors == [] and rep.docs_seen == 1
    assert idx.doc_ids() == {"fs:a.md"}


def test_foreign_docs_untouched(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "mine")
    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(idx, emb, "manual:other", "not this source's doc", at=1.0)
    sync_index(idx, emb, FilesystemSource(tmp_path))
    assert "manual:other" in idx.doc_ids()
    assert any(c.text == "not this source's doc" for c in idx.chunks())


def test_empty_root_removes_all_owned(tmp_path: Path) -> None:
    _write(tmp_path, "a.md", "was there")
    idx, emb = InMemoryIndex(), HashEmbedder()
    sync_index(idx, emb, FilesystemSource(tmp_path))
    (tmp_path / "a.md").unlink()
    rep = sync_index(idx, emb, FilesystemSource(tmp_path))
    assert rep.docs_removed == 1
    assert idx.doc_count() == 0
