from collections.abc import Iterable
from pathlib import Path

from graphrag_rt.connectors import (
    ArchiveSource,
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


def _write_zip(path: Path, members: dict[str, str]) -> None:
    import zipfile

    with zipfile.ZipFile(path, "w") as zf:
        for name, body in members.items():
            zf.writestr(name, body)


def _write_tar_gz(path: Path, members: dict[str, str]) -> None:
    import io
    import tarfile

    with tarfile.open(path, "w:gz") as tf:
        for name, body in members.items():
            data = body.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 1_700_000_000
            tf.addfile(info, io.BytesIO(data))


def test_archive_zip_syncs_members(tmp_path: Path) -> None:
    _write_zip(
        tmp_path / "corpus.zip",
        {"docs/a.txt": "alpha content", "docs/b.md": "beta content",
         "bin/skip.so": "not indexed"},
    )
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(idx, emb, ArchiveSource(tmp_path / "corpus.zip"))
    assert rep.errors == []
    assert idx.doc_ids() == {"archive:docs/a.txt", "archive:docs/b.md"}


def test_archive_tar_gz_syncs_members(tmp_path: Path) -> None:
    _write_tar_gz(
        tmp_path / "corpus.tar.gz",
        {"t/c.txt": "gamma content", "t/d.md": "delta content"},
    )
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(idx, emb, ArchiveSource(tmp_path / "corpus.tar.gz"))
    assert rep.errors == []
    assert idx.doc_ids() == {"archive:t/c.txt", "archive:t/d.md"}


def test_archive_delete_propagates_on_clean_fetch(tmp_path: Path) -> None:
    zp = tmp_path / "corpus.zip"
    _write_zip(zp, {"a.txt": "first", "b.txt": "second"})
    idx, emb = InMemoryIndex(), HashEmbedder()
    sync_index(idx, emb, ArchiveSource(zp))
    _write_zip(zp, {"a.txt": "first"})
    rep = sync_index(idx, emb, ArchiveSource(zp))
    assert rep.docs_removed == 1
    assert idx.doc_count() == 1
    assert idx.doc_membership("archive:b.txt") == frozenset()


def test_missing_archive_never_erases(tmp_path: Path) -> None:
    _write_zip(tmp_path / "corpus.zip", {"a.txt": "keep me"})
    idx, emb = InMemoryIndex(), HashEmbedder()
    sync_index(idx, emb, ArchiveSource(tmp_path / "corpus.zip"))
    rep = sync_index(idx, emb, ArchiveSource(tmp_path / "gone.zip"))
    assert rep.errors
    assert idx.doc_ids() == {"archive:a.txt"}


def test_corrupt_archive_never_erases(tmp_path: Path) -> None:
    _write_zip(tmp_path / "corpus.zip", {"a.txt": "keep me"})
    idx, emb = InMemoryIndex(), HashEmbedder()
    sync_index(idx, emb, ArchiveSource(tmp_path / "corpus.zip"))
    bad = tmp_path / "corrupt.zip"
    bad.write_bytes(b"not a zip at all")
    rep = sync_index(idx, emb, ArchiveSource(bad))
    assert rep.errors
    assert idx.doc_ids() == {"archive:a.txt"}


def test_oversized_member_is_error_record(tmp_path: Path) -> None:
    _write_zip(tmp_path / "corpus.zip",
               {"big.txt": "x" * 100, "ok.txt": "small"})
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(
        idx, emb,
        ArchiveSource(tmp_path / "corpus.zip", max_member_bytes=10),
    )
    assert idx.doc_ids() == {"archive:ok.txt"}
    assert any("byte cap" in err for _, err in rep.errors)


def test_member_cap_raises_total_failure(tmp_path: Path) -> None:
    _write_zip(tmp_path / "corpus.zip",
               {"a.txt": "1", "b.txt": "2", "c.txt": "3"})
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(
        idx, emb,
        ArchiveSource(tmp_path / "corpus.zip", max_members=2),
    )
    assert rep.errors
    assert idx.doc_ids() == set()


def test_unsupported_format_raises(tmp_path: Path) -> None:
    src = ArchiveSource(tmp_path / "corpus.rar")
    (tmp_path / "corpus.rar").write_bytes(b"x")
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(idx, emb, src)
    assert rep.errors


def test_archive_namespaced_like_fs(tmp_path: Path) -> None:
    _write_zip(tmp_path / "c.zip", {"sub/d.txt": "nested"})
    src = ArchiveSource(tmp_path / "c.zip", source_id="release-2026-12")
    docs = list(src.fetch())
    assert docs[0].doc_id == "release-2026-12:sub/d.txt"
    assert docs[0].at > 0  # zip member mtime is real


def test_jsonl_source_manifest(tmp_path: Path) -> None:
    from graphrag_rt.connectors import JsonlSource

    manifest = tmp_path / "export.jsonl"
    manifest.write_text(
        '{"id": "t1", "text": "alpha runbook"}\n'
        '{"id": "t2", "text": "beta runbook", "at": 5.0}\n'
        "garbage line\n"
    )
    docs = list(JsonlSource(manifest).fetch())
    assert docs[0].doc_id == "jsonl:t1" and docs[0].text == "alpha runbook"
    assert docs[1].at == 5.0
    assert docs[2].error is not None and "line 3" in docs[2].error


def test_jsonl_source_missing_file_is_total_failure(tmp_path: Path) -> None:
    import pytest

    from graphrag_rt.connectors import JsonlSource

    with pytest.raises(FileNotFoundError):
        list(JsonlSource(tmp_path / "nope.jsonl").fetch())


def test_sync_jsonl_end_to_end(tmp_path: Path) -> None:
    from graphrag_rt.connectors import JsonlSource

    manifest = tmp_path / "export.jsonl"
    manifest.write_text('{"id": "t1", "text": "alpha beacon para"}\n')
    idx, emb = InMemoryIndex(), HashEmbedder()
    rep = sync_index(idx, emb, JsonlSource(manifest))
    assert rep.docs_seen == 1 and rep.chunks_added == 1
    assert idx.doc_ids() == {"jsonl:t1"}
