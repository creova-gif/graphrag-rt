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

import time
from collections.abc import Iterable
from dataclasses import dataclass, field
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
