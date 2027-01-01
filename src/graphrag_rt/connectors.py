"""Document-source connectors and incremental sync (roadmap 90-day item).

A ``DocumentSource`` yields namespaced ``SourceDocument`` records —
``doc_id = "<source_id>:<source-local id>"`` so several sources can feed
one index without collision. ``sync_index`` diffs what the source
reports against the index:

- New and changed text flows through ``ingest_document``; the paragraph
  diff makes unchanged documents free.
- A doc the source no longer reports is superseded wholesale (ingested
  as empty), provided the fetch completed cleanly.
- Per-document failures and total source failure are recorded in the
  report, never silently swallowed — and they never trigger delete
  propagation, because a source you couldn't fully read cannot prove a
  document is gone. Ingest is idempotent, so re-running ``sync_index``
  after the failure clears converges to the same end state.

Non-goal: regional/enterprise connectors (SharePoint, S3, Drive) are
out of scope for the OSS core; ``DocumentSource`` is the seam they plug
into.
"""
from __future__ import annotations

import json
import tarfile
import time
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from graphrag_rt.audit import AuditJournal
from graphrag_rt.embeddings import EmbeddingProvider
from graphrag_rt.index import Index
from graphrag_rt.ingest import ingest_document


@dataclass(frozen=True)
class SourceDocument:
    doc_id: str
    text: str
    at: float
    error: str | None = None


class DocumentSource(Protocol):
    """Anything that can enumerate documents.

    ``source_id`` namespaces every ``doc_id`` it yields. ``fetch`` may
    yield records with ``error`` set for per-document failures, or raise
    for a total source failure (offline, unreachable).
    """

    source_id: str

    def fetch(self) -> Iterable[SourceDocument]: ...


@dataclass
class SyncReport:
    docs_seen: int = 0
    docs_changed: int = 0
    docs_removed: int = 0
    errors: list[tuple[str, str]] = field(default_factory=list)
    chunks_added: int = 0
    chunks_reused: int = 0
    chunks_superseded: int = 0


def sync_index(
    index: Index,
    embedder: EmbeddingProvider,
    source: DocumentSource,
    *,
    at: float | None = None,
    journal: AuditJournal | None = None,
) -> SyncReport:
    """Converge the index toward what ``source`` currently reports.

    Delete propagation runs only when ``fetch`` completes cleanly; a
    failed source can never erase the index. ``at`` stamps the
    supersession of removed docs and defaults to wall time.
    """
    sync_at = time.time() if at is None else at
    report = SyncReport()
    present: set[str] = set()
    errored: set[str] = set()
    fetch_complete = True
    try:
        for doc in source.fetch():
            if doc.error is not None:
                errored.add(doc.doc_id)
                report.errors.append((doc.doc_id, doc.error))
                continue
            present.add(doc.doc_id)
            report.docs_seen += 1
            try:
                rep = ingest_document(
                    index,
                    embedder,
                    doc.doc_id,
                    doc.text,
                    at=doc.at,
                    journal=journal,
                )
            except Exception as exc:  # noqa: BLE001 — report, keep syncing
                errored.add(doc.doc_id)
                report.errors.append((doc.doc_id, repr(exc)))
                continue
            report.chunks_added += rep.chunks_added
            report.chunks_reused += rep.chunks_reused
            report.chunks_superseded += rep.chunks_superseded
            if rep.chunks_added or rep.chunks_superseded:
                report.docs_changed += 1
    except Exception as exc:  # noqa: BLE001 — total source failure
        fetch_complete = False
        report.errors.append((f"<source:{source.source_id}>", repr(exc)))

    if fetch_complete:
        prefix = f"{source.source_id}:"
        owned = {d for d in index.doc_ids() if d.startswith(prefix)}
        for stale in sorted(owned - present - errored):
            ingest_document(index, embedder, stale, "", at=sync_at, journal=journal)
            report.docs_removed += 1
    return report


class FilesystemSource:
    """Reference connector: indexes ``*.md``/``*.txt`` under a root.

    A missing or non-directory root raises (treated as total source
    failure — a mounted path dropping out must not erase the index).
    Per-file read failures yield error records instead.
    """

    def __init__(
        self,
        root: str | Path,
        source_id: str = "fs",
        extensions: Iterable[str] = (".md", ".txt"),
    ) -> None:
        self._root = Path(root)
        self.source_id = source_id
        self._exts = {e.lower() for e in extensions}

    def fetch(self) -> Iterable[SourceDocument]:
        if not self._root.is_dir():
            raise FileNotFoundError(f"source root missing: {self._root}")
        paths = sorted(
            p
            for p in self._root.rglob("*")
            if p.is_file() and p.suffix.lower() in self._exts
        )
        for path in paths:
            doc_id = f"{self.source_id}:{path.relative_to(self._root).as_posix()}"
            try:
                at = path.stat().st_mtime
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                yield SourceDocument(doc_id, "", at=0.0, error=repr(exc))
                continue
            yield SourceDocument(doc_id, text, at)


_TAR_SUFFIXES = (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2")


class ArchiveSource:
    """Packaged-corpus connector: indexes members of a zip/tar archive.

    Proves the ``DocumentSource`` seam across a packaging boundary — a
    corpus shipped as a single artifact behaves identically to a mounted
    directory: member paths become ``doc_id``s, member mtimes stamp
    versions, and a corpus that shrinks between releases propagates
    deletes.

    Failure semantics mirror ``FilesystemSource``: a missing, corrupt,
    or unsupported archive raises (total source failure — never erases
    the index); an oversized member yields an error record instead of
    aborting the fetch. Members are read in memory only — nothing is
    extracted to disk, so path traversal in member names cannot write
    files. ``max_members`` and ``max_member_bytes`` bound hostile
    archives.
    """

    def __init__(
        self,
        archive: str | Path,
        source_id: str = "archive",
        extensions: Iterable[str] = (".md", ".txt"),
        *,
        max_members: int = 10_000,
        max_member_bytes: int = 10_000_000,
    ) -> None:
        self._archive = Path(archive)
        self.source_id = source_id
        self._exts = {e.lower() for e in extensions}
        self._max_members = max_members
        self._max_member_bytes = max_member_bytes

    def fetch(self) -> Iterable[SourceDocument]:
        if not self._archive.is_file():
            raise FileNotFoundError(f"archive missing: {self._archive}")
        if self._archive.suffix.lower() == ".zip":
            yield from self._fetch_zip()
        elif self._archive.name.lower().endswith(_TAR_SUFFIXES):
            yield from self._fetch_tar()
        else:
            raise ValueError(f"unsupported archive format: {self._archive}")

    def _fetch_zip(self) -> Iterable[SourceDocument]:
        with zipfile.ZipFile(self._archive) as zf:
            infos = sorted(
                (i for i in zf.infolist()
                 if not i.is_dir()
                 and Path(i.filename).suffix.lower() in self._exts),
                key=lambda i: i.filename,
            )
            self._check_count(len(infos))
            for info in infos:
                try:
                    at = datetime(*info.date_time, tzinfo=UTC).timestamp()
                except (ValueError, TypeError):
                    at = 0.0
                def _read(info: zipfile.ZipInfo = info) -> bytes:
                    return zf.read(info)

                yield self._member(info.filename, info.file_size, at, _read)

    def _fetch_tar(self) -> Iterable[SourceDocument]:
        with tarfile.open(self._archive, mode="r:*") as tf:
            members = sorted(
                (m for m in tf.getmembers()
                 if m.isfile()
                 and Path(m.name).suffix.lower() in self._exts),
                key=lambda m: m.name,
            )
            self._check_count(len(members))
            for member in members:

                def _read(member: tarfile.TarInfo = member) -> bytes:
                    f = tf.extractfile(member)
                    return f.read() if f is not None else b""

                yield self._member(
                    member.name, member.size, float(member.mtime), _read
                )

    def _check_count(self, n: int) -> None:
        if n > self._max_members:
            raise ValueError(
                f"archive {self._archive} exceeds member cap "
                f"({n} > {self._max_members})"
            )

    def _member(
        self, name: str, size: int, at: float, read: Callable[[], bytes]
    ) -> SourceDocument:
        doc_id = f"{self.source_id}:{name}"
        if size > self._max_member_bytes:
            return SourceDocument(
                doc_id, "", at=0.0,
                error=(
                    f"member exceeds byte cap "
                    f"({size} > {self._max_member_bytes})"
                ),
            )
        try:
            text = read().decode("utf-8", errors="replace")
        except (OSError, RuntimeError, EOFError) as exc:
            return SourceDocument(doc_id, "", at=0.0, error=repr(exc))
        return SourceDocument(doc_id, text, at)


class JsonlSource:
    """Generic manifest connector: indexes a JSONL file, one object per
    document: ``{"id": "...", "text": "...", "at": optional-float}``.

    This is the escape-hatch connector for systems without a shipped
    adapter — any export script (Notion API, Drive, Confluence, a
    database dump) can emit JSONL and sync through the standard seam:
    changed ``id`` re-ingests via paragraph diff, a missing ``id``
    propagates delete, malformed lines are per-document errors.

    A missing file raises (total-source failure — no delete
    propagation, same contract as ``FilesystemSource``).
    """

    def __init__(self, path: str | Path, source_id: str = "jsonl") -> None:
        self._path = Path(path)
        self.source_id = source_id

    def fetch(self) -> Iterable[SourceDocument]:
        if not self._path.is_file():
            raise FileNotFoundError(f"manifest missing: {self._path}")
        with self._path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    doc_id = f"{self.source_id}:{obj['id']}"
                    yield SourceDocument(
                        doc_id, str(obj["text"]), float(obj.get("at", 0.0))
                    )
                except (KeyError, TypeError, ValueError) as exc:
                    yield SourceDocument(
                        f"{self.source_id}:line{lineno}", "", at=0.0,
                        error=f"malformed line {lineno}: {exc}",
                    )
