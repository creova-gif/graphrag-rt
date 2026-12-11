"""Core domain records (ADR-0001).

Temporal versioning lives in the records: ``valid_to=None`` means current,
and supersession writes a new version instead of deleting.
"""
from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel

from graphrag_rt.text import normalize_text


def content_hash(text: str) -> str:
    """SHA-256 of normalized text. This is the chunk's identity."""
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


class Chunk(BaseModel, frozen=True):
    """One indexed paragraph. Identity is ``sha256`` of normalized text."""

    doc_id: str
    text: str
    sha256: str
    para_index: int
    valid_from: float
    valid_to: float | None = None

    @classmethod
    def from_text(
        cls, doc_id: str, text: str, para_index: int, valid_from: float
    ) -> Chunk:
        normalized = normalize_text(text)
        return cls(
            doc_id=doc_id,
            text=normalized,
            sha256=hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
            para_index=para_index,
            valid_from=valid_from,
        )

    def is_current(self) -> bool:
        return self.valid_to is None


class EdgeKind(StrEnum):
    """How two chunks relate. v1 uses paragraph adjacency plus co-occurrence
    of rare tokens (see ingest.py); the enum leaves room to grow."""

    NEXT = "next"
    COOCCURRENCE = "cooccurrence"


class Edge(BaseModel, frozen=True):
    """A typed, temporally versioned link between two chunk hashes."""

    src: str
    dst: str
    kind: EdgeKind
    valid_from: float
    valid_to: float | None = None

    def key(self) -> tuple[str, str, str]:
        return (self.src, self.dst, self.kind.value)

    def is_current(self) -> bool:
        return self.valid_to is None
