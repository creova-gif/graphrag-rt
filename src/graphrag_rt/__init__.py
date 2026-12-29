"""graphrag-rt — real-time incremental graph-vector RAG engine.

Public surface. Everything importable here is covered by the semver
contract; submodules may grow internals that are not.
"""
from __future__ import annotations

from graphrag_rt.audit import AuditEvent, AuditJournal
from graphrag_rt.connectors import (
    ArchiveSource,
    DocumentSource,
    FilesystemSource,
    SourceDocument,
    SyncReport,
    sync_index,
)
from graphrag_rt.embeddings import EmbeddingProvider, HashEmbedder
from graphrag_rt.index import Index, InMemoryIndex
from graphrag_rt.ingest import IngestReport, ingest_document
from graphrag_rt.models import Chunk, Edge, EdgeKind
from graphrag_rt.retrieve import ALL_CHANNELS, ScoredChunk, retrieve

__version__ = "0.2.3"

__all__ = [
    "ALL_CHANNELS",
    "ArchiveSource",
    "AuditEvent",
    "AuditJournal",
    "Chunk",
    "DocumentSource",
    "Edge",
    "EdgeKind",
    "EmbeddingProvider",
    "FilesystemSource",
    "HashEmbedder",
    "InMemoryIndex",
    "Index",
    "IngestReport",
    "ScoredChunk",
    "SourceDocument",
    "SyncReport",
    "healthcheck",
    "ingest_document",
    "retrieve",
    "sync_index",
]


def healthcheck() -> str:
    return "ok"
