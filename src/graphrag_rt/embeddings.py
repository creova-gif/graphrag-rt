"""Embedding providers (ADR-0001).

``HashEmbedder`` is deterministic and stdlib-only so OSS tests and
benchmarks reproduce offline. Production adapters implement the same
``EmbeddingProvider`` protocol.
"""
from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from graphrag_rt.text import tokenize


@runtime_checkable
class EmbeddingProvider(Protocol):
    @property
    def dim(self) -> int: ...

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        """Return one L2-normalized vector per input text."""
        ...


class HashEmbedder:
    """Signed feature-hashing embedder. Deterministic, no dependencies."""

    def __init__(self, dim: int = 256) -> None:
        if dim <= 0:
            raise ValueError("dim must be positive")
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        out: list[tuple[float, ...]] = []
        for text in texts:
            vec = [0.0] * self._dim
            for tok in tokenize(text):
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4]) % self._dim
                vec[idx] += 1.0 if digest[4] & 1 else -1.0
            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0.0:
                vec = [v / norm for v in vec]
            out.append(tuple(vec))
        return out
