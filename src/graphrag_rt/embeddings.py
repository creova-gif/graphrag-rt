"""Embedding providers (ADR-0001).

``HashEmbedder`` is deterministic and stdlib-only so OSS tests and
benchmarks reproduce offline. Production adapters implement the same
``EmbeddingProvider`` protocol.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import urllib.error
import urllib.request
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


class OpenAICompatibleEmbedder:
    """Embeddings over any OpenAI-compatible ``/embeddings`` HTTP API.

    Stdlib-only (``urllib``) so the adapter adds zero runtime deps.
    Works against OpenAI proper and compatible endpoints — Ollama
    (``http://localhost:11434/v1``), vLLM, LiteLLM, Azure proxies — by
    changing ``base_url``/``model``. Production embedder for real
    corpora; ``HashEmbedder`` remains the deterministic offline default.
    """

    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        dim: int = 1536,
        batch_size: int = 64,
        timeout: float = 30.0,
    ) -> None:
        if not api_key:
            raise ValueError("api_key required (set OPENAI_API_KEY)")
        self._model = model
        self._key = api_key
        self._base = base_url.rstrip("/")
        self._dim = dim
        self._batch = batch_size
        self._timeout = timeout

    @classmethod
    def from_env(cls) -> OpenAICompatibleEmbedder:
        return cls(
            model=os.environ.get("GRAPHRAG_EMBED_MODEL", "text-embedding-3-small"),
            api_key=os.environ.get("OPENAI_API_KEY", ""),
            base_url=os.environ.get(
                "OPENAI_BASE_URL", "https://api.openai.com/v1"
            ),
            dim=int(os.environ.get("GRAPHRAG_EMBED_DIM", "1536")),
        )

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        out: list[tuple[float, ...]] = []
        items = list(texts)
        for i in range(0, len(items), self._batch):
            batch = items[i : i + self._batch]
            req = urllib.request.Request(
                f"{self._base}/embeddings",
                data=json.dumps({"model": self._model, "input": batch}).encode(),
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    payload = json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                body = exc.read()[:300].decode('utf-8', 'replace')
                raise RuntimeError(
                    f"embedding request failed: HTTP {exc.code} {body}"
                ) from exc
            except urllib.error.URLError as exc:
                raise RuntimeError(
                    f"embedding endpoint unreachable: {exc.reason}"
                ) from exc
            rows = sorted(payload["data"], key=lambda r: r["index"])
            if len(rows) != len(batch):
                raise RuntimeError(
                    f"embedder returned {len(rows)} vectors for {len(batch)} texts"
                )
            for row in rows:
                vec = [float(x) for x in row["embedding"]]
                if self._dim and len(vec) != self._dim:
                    raise RuntimeError(
                        f"embedder dim mismatch: expected {self._dim}, "
                        f"got {len(vec)} — set GRAPHRAG_EMBED_DIM"
                    )
                norm = math.sqrt(sum(v * v for v in vec))
                if norm > 0.0:
                    vec = [v / norm for v in vec]
                out.append(tuple(vec))
        return out
