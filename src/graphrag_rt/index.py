"""Index protocol and in-memory implementation (ADR-0001).

Every record is kept as a list of versions. ``chunks()`` / ``edges()``
project a point-in-time view: ``at=None`` means *current only*, ``at=t``
means records valid at time ``t``. Supersession appends versions; nothing
is deleted.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol, runtime_checkable

from graphrag_rt.models import Chunk, Edge
from graphrag_rt.text import tokenize


@runtime_checkable
class Index(Protocol):
    """Storage boundary. Retrieval and ingestion depend only on this."""

    def upsert_chunk(self, chunk: Chunk, vector: tuple[float, ...]) -> None: ...
    def supersede_chunks(self, chunk_ids: Iterable[str], valid_to: float) -> None: ...
    def upsert_edge(self, edge: Edge) -> None: ...
    def supersede_edges(
        self, keys: Iterable[tuple[str, str, str]], valid_to: float
    ) -> None: ...
    def supersede_edges_touching(
        self, chunk_ids: Iterable[str], valid_to: float
    ) -> None: ...
    def doc_membership(self, doc_id: str) -> frozenset[str]: ...
    def doc_ids(self) -> frozenset[str]: ...
    def compact(self, before: float) -> int: ...
    def set_doc_membership(self, doc_id: str, chunk_ids: Iterable[str]) -> None: ...
    def referring_docs(self, chunk_id: str) -> frozenset[str]: ...
    def chunks(self, at: float | None = None) -> tuple[Chunk, ...]: ...
    def edges(self, at: float | None = None) -> tuple[Edge, ...]: ...
    def chunk_versions(self, chunk_id: str) -> tuple[Chunk, ...]: ...
    def edge_versions(self, key: tuple[str, str, str]) -> tuple[Edge, ...]: ...
    def vector(self, chunk_id: str) -> tuple[float, ...] | None: ...
    def postings(self, term: str) -> Mapping[str, int]: ...
    def chunk_len(self, chunk_id: str) -> int: ...
    def avg_chunk_len(self) -> float: ...
    def doc_count(self) -> int: ...


class _Versioned(Protocol):
    @property
    def valid_from(self) -> float: ...

    @property
    def valid_to(self) -> float | None: ...


def _valid_at(valid_from: float, valid_to: float | None, at: float | None) -> bool:
    if at is None:
        return valid_to is None
    return valid_from <= at and (valid_to is None or valid_to > at)


def _prune_cut(versions: Sequence[_Versioned], before: float) -> int:
    """Index where retained history starts for a version list.

    Pruning must cut whole generations: keeping an open record while
    dropping the flip record that closed it would resurrect a dead
    identity. Cutting through the last old closed record preserves
    every still-visible record and fully removes dead-and-old history.
    """
    cut = -1
    for i, v in enumerate(versions):
        if v.valid_to is not None and v.valid_to <= before:
            cut = i
    return cut + 1


class InMemoryIndex:
    """Versioned in-memory store behind the ``Index`` protocol."""

    def __init__(self) -> None:
        # Identity -> all versions, oldest first.
        self._chunk_versions: dict[str, list[Chunk]] = {}
        self._edge_versions: dict[tuple[str, str, str], list[Edge]] = {}
        self._vectors: dict[str, tuple[float, ...]] = {}
        # Content-derived stats are keyed by chunk id and never change:
        # a superseded chunk keeps identical text, so its tf stays valid.
        self._tf: dict[str, Counter[str]] = {}
        self._postings: dict[str, dict[str, int]] = {}
        self._len: dict[str, int] = {}
        # Current doc composition (not versioned; tracks live membership).
        self._doc_membership: dict[str, set[str]] = {}

    def upsert_chunk(self, chunk: Chunk, vector: tuple[float, ...]) -> None:
        versions = self._chunk_versions.setdefault(chunk.sha256, [])
        if versions and versions[-1].valid_to is None:
            raise ValueError(f"chunk {chunk.sha256[:12]} already current")
        versions.append(chunk)
        self._vectors[chunk.sha256] = vector
        if chunk.sha256 not in self._tf:
            tf = Counter(tokenize(chunk.text))
            self._tf[chunk.sha256] = tf
            for term, count in tf.items():
                self._postings.setdefault(term, {})[chunk.sha256] = count
            self._len[chunk.sha256] = sum(tf.values())

    def supersede_chunks(self, chunk_ids: Iterable[str], valid_to: float) -> None:
        for cid in chunk_ids:
            versions = self._chunk_versions.get(cid)
            if not versions or versions[-1].valid_to is not None:
                continue
            versions.append(versions[-1].model_copy(update={"valid_to": valid_to}))

    def upsert_edge(self, edge: Edge) -> None:
        versions = self._edge_versions.setdefault(edge.key(), [])
        if versions and versions[-1].valid_to is None:
            raise ValueError(f"edge {edge.key()} already current")
        versions.append(edge)

    def supersede_edges(
        self, keys: Iterable[tuple[str, str, str]], valid_to: float
    ) -> None:
        for key in keys:
            versions = self._edge_versions.get(key)
            if versions and versions[-1].valid_to is None:
                versions.append(versions[-1].model_copy(update={"valid_to": valid_to}))

    def supersede_edges_touching(
        self, chunk_ids: Iterable[str], valid_to: float
    ) -> None:
        ids = set(chunk_ids)
        for versions in self._edge_versions.values():
            last = versions[-1]
            if last.valid_to is None and (last.src in ids or last.dst in ids):
                versions.append(last.model_copy(update={"valid_to": valid_to}))

    def doc_membership(self, doc_id: str) -> frozenset[str]:
        return frozenset(self._doc_membership.get(doc_id, ()))

    def doc_ids(self) -> frozenset[str]:
        return frozenset(self._doc_membership)

    def set_doc_membership(self, doc_id: str, chunk_ids: Iterable[str]) -> None:
        self._doc_membership[doc_id] = set(chunk_ids)

    def compact(self, before: float) -> int:
        """Drop chunk/edge versions superseded at or before ``before``.

        Retention pruning: superseded-at-``before`` history is destroyed,
        so as-of queries at earlier timestamps stop seeing those records.
        Returns the number of version records removed.
        """
        removed = 0
        for cid in list(self._chunk_versions):
            kept = self._chunk_versions[cid][_prune_cut(self._chunk_versions[cid], before):]
            removed += len(self._chunk_versions[cid]) - len(kept)
            if kept:
                self._chunk_versions[cid] = kept
                continue
            del self._chunk_versions[cid]
            self._vectors.pop(cid, None)
            self._len.pop(cid, None)
            for tf in (self._tf.pop(cid, None) or {}):
                postings = self._postings.get(tf)
                if postings is not None:
                    postings.pop(cid, None)
                    if not postings:
                        del self._postings[tf]
        for key in list(self._edge_versions):
            e_kept = self._edge_versions[key][_prune_cut(self._edge_versions[key], before):]
            removed += len(self._edge_versions[key]) - len(e_kept)
            if e_kept:
                self._edge_versions[key] = e_kept
            else:
                del self._edge_versions[key]
        for ids in self._doc_membership.values():
            ids.intersection_update(self._chunk_versions)
        return removed

    def referring_docs(self, chunk_id: str) -> frozenset[str]:
        return frozenset(
            d for d, ids in self._doc_membership.items() if chunk_id in ids
        )

    def chunks(self, at: float | None = None) -> tuple[Chunk, ...]:
        if at is None:
            return tuple(
                versions[-1]
                for versions in self._chunk_versions.values()
                if versions[-1].valid_to is None
            )
        return tuple(
            versions[i]
            for versions in self._chunk_versions.values()
            if (i := self._version_index(versions, at)) is not None
        )

    @staticmethod
    def _version_index(versions: Sequence[_Versioned], at: float) -> int | None:
        """Index of the version visible at ``at``, or None.

        Each record is an observation: an open record is observed at its
        ``valid_from``; a closed (flip) record at its ``valid_to``. The
        latest observation at or before ``at`` decides visibility, so a
        flip record blocks the earlier open record it replaced —
        otherwise superseded chunks would leak into post-supersede
        as-of queries.
        """
        idx = None
        for i, v in enumerate(versions):
            obs = v.valid_from if v.valid_to is None else v.valid_to
            if obs <= at:
                idx = i
        if idx is None:
            return None
        v = versions[idx]
        return idx if _valid_at(v.valid_from, v.valid_to, at) else None

    def edges(self, at: float | None = None) -> tuple[Edge, ...]:
        if at is None:
            return tuple(
                versions[-1]
                for versions in self._edge_versions.values()
                if versions[-1].valid_to is None
            )
        return tuple(
            versions[i]
            for versions in self._edge_versions.values()
            if (i := self._version_index(versions, at)) is not None
        )

    def chunk_versions(self, chunk_id: str) -> tuple[Chunk, ...]:
        """Full version history of one chunk, oldest first.

        Includes supersede-flip records — the record a consumer audits,
        not just the current view.
        """
        return tuple(self._chunk_versions.get(chunk_id, ()))

    def edge_versions(self, key: tuple[str, str, str]) -> tuple[Edge, ...]:
        return tuple(self._edge_versions.get(key, ()))

    def vector(self, chunk_id: str) -> tuple[float, ...] | None:
        return self._vectors.get(chunk_id)

    def postings(self, term: str) -> Mapping[str, int]:
        return self._postings.get(term, {})

    def chunk_len(self, chunk_id: str) -> int:
        return self._len.get(chunk_id, 0)

    def avg_chunk_len(self) -> float:
        current = [cid for cid, vs in self._chunk_versions.items() if vs[-1].valid_to is None]
        if not current:
            return 0.0
        return sum(self._len[c] for c in current) / len(current)

    def doc_count(self) -> int:
        return sum(1 for vs in self._chunk_versions.values() if vs[-1].valid_to is None)

    # ---- snapshot / restore (failure recovery) ----

    def dump(self) -> dict[str, Any]:
        """Serialize the full versioned state plus an integrity checksum."""
        payload: dict[str, Any] = {
            "chunks": {
                cid: [c.model_dump(mode="json") for c in versions]
                for cid, versions in self._chunk_versions.items()
            },
            "edges": {
                "|".join(key): [e.model_dump(mode="json") for e in versions]
                for key, versions in self._edge_versions.items()
            },
            "vectors": {k: list(v) for k, v in self._vectors.items()},
            "docs": {d: sorted(ids) for d, ids in self._doc_membership.items()},
        }
        payload["checksum"] = _payload_checksum(payload)
        return payload

    @classmethod
    def load(cls, payload: Mapping[str, Any]) -> InMemoryIndex:
        """Rebuild an index from ``dump()`` output.

        Raises ``ValueError`` when the checksum does not match, i.e. the
        snapshot was truncated, corrupted, or tampered with.
        """
        body = {k: v for k, v in payload.items() if k != "checksum"}
        if payload.get("checksum") != _payload_checksum(body):
            raise ValueError("snapshot checksum mismatch")
        idx = cls()
        for cid, versions in payload["chunks"].items():
            parsed = [Chunk.model_validate(v) for v in versions]
            idx._chunk_versions[cid] = parsed
            tf = Counter(tokenize(parsed[0].text))
            idx._tf[cid] = tf
            for term, count in tf.items():
                idx._postings.setdefault(term, {})[cid] = count
            idx._len[cid] = sum(tf.values())
        for key, versions in payload["edges"].items():
            parsed_key = tuple(key.split("|"))
            if len(parsed_key) != 3:
                raise ValueError(f"malformed edge key {parsed_key!r}")
            idx._edge_versions[parsed_key] = [
                Edge.model_validate(e) for e in versions
            ]
        idx._vectors = {
            k: tuple(float(x) for x in v)
            for k, v in payload["vectors"].items()
        }
        idx._doc_membership = {
            d: set(ids) for d, ids in payload["docs"].items()
        }
        return idx


def _payload_checksum(payload: Mapping[str, Any]) -> str:
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()
