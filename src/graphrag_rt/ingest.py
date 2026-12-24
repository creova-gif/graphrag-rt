"""Paragraph-diff incremental ingestion (TASKS.md item 1).

Re-ingesting a document reuses every unchanged paragraph verbatim: same
SHA-256, same index record, no re-embedding. Removed paragraphs get
``valid_to`` on their chunk and on every edge inside this document's
scope. Chunks shared with other documents are never superseded out from
under those documents.

Edge model (v1, ADR-0001):
- ``NEXT``: consecutive paragraphs inside one document, directed.
- ``COOCCURRENCE``: undirected pair sharing a distinctive token
  (length >= 4, appears in at most ~10% of live chunks).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import combinations, pairwise

from graphrag_rt.audit import AuditJournal
from graphrag_rt.embeddings import EmbeddingProvider
from graphrag_rt.index import Index
from graphrag_rt.models import Chunk, Edge, EdgeKind
from graphrag_rt.text import tokenize

MIN_TOKEN_LEN = 4
# A token is "distinctive" when it appears in at most 10% of live chunks
# (floor of 2), so template vocabulary never links chunks.
DISTINCTIVE_DF_RATIO = 10

_PARA_SPLIT = re.compile(r"\n\s*\n")


@dataclass(frozen=True)
class IngestReport:
    doc_id: str
    chunks_added: int
    chunks_reused: int
    chunks_superseded: int
    edges_added: int
    edges_superseded: int


def split_paragraphs(text: str) -> list[str]:
    return [p for p in (b.strip() for b in _PARA_SPLIT.split(text)) if p]


def forget_document(
    index: Index,
    doc_id: str,
    at: float,
    journal: AuditJournal | None = None,
) -> int:
    """Tombstone every chunk ``doc_id`` contributes at ``at``.

    Shared chunks survive (other documents still assert them); every
    edge internal to the document's membership dies with it. Superseded
    history stays queryable via ``--at`` until ``compact`` destroys it —
    together they form the erasure path: forget, then compact.
    """
    members = set(index.doc_membership(doc_id))
    if not members:
        return 0
    orphans = {
        cid for cid in members if not (index.referring_docs(cid) - {doc_id})
    }
    index.supersede_chunks(orphans, at)
    index.supersede_edges_touching(orphans, at)
    doomed = [
        e.key() for e in index.edges()
        if e.src in members and e.dst in members
    ]
    index.supersede_edges(doomed, at)
    index.set_doc_membership(doc_id, ())
    if journal is not None:
        journal.record(
            "forget",
            at,
            {"doc_id": doc_id, "superseded": str(len(orphans))},
        )
    return len(orphans)


def ingest_document(
    index: Index,
    embedder: EmbeddingProvider,
    doc_id: str,
    text: str,
    at: float,
    journal: AuditJournal | None = None,
) -> IngestReport:
    paragraphs = split_paragraphs(text)
    desired = [
        Chunk.from_text(doc_id, p, para_index=i, valid_from=at)
        for i, p in enumerate(paragraphs)
    ]
    desired_ids = [c.sha256 for c in desired]
    desired_set = set(desired_ids)

    existing = set(index.doc_membership(doc_id))
    current_ids = {c.sha256 for c in index.chunks()}

    removed = existing - desired_set
    orphans = {
        cid for cid in removed if not (index.referring_docs(cid) - {doc_id})
    }
    index.supersede_chunks(orphans, at)
    # Orphan chunks leave the index entirely; every edge they had dies too.
    index.supersede_edges_touching(orphans, at)

    new_chunks = [c for c in desired if c.sha256 not in current_ids]
    for chunk, vec in zip(
        new_chunks,
        embedder.embed([c.text for c in new_chunks]),
        strict=True,
    ):
        index.upsert_chunk(chunk, vec)

    scope = existing | desired_set
    edges_before = {e.key() for e in index.edges()}
    current_keys = set(edges_before)

    desired_next: set[tuple[str, str, str]] = set()
    for prev, nxt in pairwise(desired_ids):
        desired_next.add((prev, nxt, EdgeKind.NEXT.value))

    doomed = [
        e.key()
        for e in index.edges()
        if e.src in scope
        and e.dst in scope
        and (
            (e.kind == EdgeKind.NEXT and e.key() not in desired_next)
            or (
                e.kind == EdgeKind.COOCCURRENCE
                and (e.src in removed or e.dst in removed)
            )
        )
    ]
    index.supersede_edges(doomed, at)

    def add_edge(src: str, dst: str, kind: EdgeKind) -> bool:
        key = (src, dst, kind.value)
        if key in current_keys:
            return False
        index.upsert_edge(Edge(src=src, dst=dst, kind=kind, valid_from=at))
        current_keys.add(key)
        return True

    for src, dst, kind in desired_next:
        add_edge(src, dst, EdgeKind(kind))

    distinctive = {c.sha256: _distinctive_tokens(index, c) for c in desired}
    for a, b in combinations(sorted(desired_set), 2):
        if distinctive[a] & distinctive[b]:
            add_edge(a, b, EdgeKind.COOCCURRENCE)

    # New chunks also link to chunks in other documents via shared tokens.
    for chunk in new_chunks:
        for token in distinctive[chunk.sha256]:
            for cand in index.postings(token):
                if cand in current_ids and cand != chunk.sha256:
                    src, dst = sorted((chunk.sha256, cand))
                    add_edge(src, dst, EdgeKind.COOCCURRENCE)

    index.set_doc_membership(doc_id, desired_set)

    edges_after = {e.key() for e in index.edges()}
    report = IngestReport(
        doc_id=doc_id,
        chunks_added=len(new_chunks),
        chunks_reused=len(desired_set & current_ids),
        chunks_superseded=len(orphans),
        edges_added=len(edges_after - edges_before),
        edges_superseded=len(edges_before - edges_after),
    )
    if journal is not None:
        journal.record(
            "ingest",
            at,
            {
                "doc_id": doc_id,
                "added": str(report.chunks_added),
                "reused": str(report.chunks_reused),
                "superseded": str(report.chunks_superseded),
            },
        )
    return report


def _distinctive_tokens(index: Index, chunk: Chunk) -> set[str]:
    max_df = max(2, index.doc_count() // DISTINCTIVE_DF_RATIO)
    return {
        t
        for t in set(tokenize(chunk.text))
        if len(t) >= MIN_TOKEN_LEN and len(index.postings(t)) <= max_df
    }
