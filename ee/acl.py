"""Pre-retrieval document ACL/RBAC filter (TASKS.md item 4).

Fail-closed in both directions: a principal with no grant sees zero
chunks, and without a valid ``SORVEX_LICENSE_KEY`` every principal is
unauthorized — the filter denies all rather than silently allowing.
The wrapped ``AclIndex`` satisfies the core ``Index`` protocol, so
``retrieve()`` scores only chunks the principal may see; unauthorized
chunks never reach BM25, vector, or graph ranking.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from ee.license_check import has_enterprise_license
from graphrag_rt.index import Index
from graphrag_rt.models import Chunk, Edge


class AclStore:
    """Document-level grants with role indirection: principal -> doc_ids
    directly, and principal -> roles -> doc_ids via RBAC."""

    def __init__(
        self,
        grants: Mapping[str, Iterable[str]] | None = None,
        roles: Mapping[str, Iterable[str]] | None = None,
        role_grants: Mapping[str, Iterable[str]] | None = None,
    ) -> None:
        self._grants: dict[str, set[str]] = {
            p: set(docs) for p, docs in (grants or {}).items()
        }
        self._roles: dict[str, set[str]] = {
            p: set(rs) for p, rs in (roles or {}).items()
        }
        self._role_grants: dict[str, set[str]] = {
            r: set(docs) for r, docs in (role_grants or {}).items()
        }

    def grant(self, principal: str, doc_id: str) -> None:
        self._grants.setdefault(principal, set()).add(doc_id)

    def revoke(self, principal: str, doc_id: str) -> None:
        self._grants.get(principal, set()).discard(doc_id)

    def assign(self, principal: str, role: str) -> None:
        self._roles.setdefault(principal, set()).add(role)

    def unassign(self, principal: str, role: str) -> None:
        self._roles.get(principal, set()).discard(role)

    def grant_role(self, role: str, doc_id: str) -> None:
        self._role_grants.setdefault(role, set()).add(doc_id)

    def revoke_role(self, role: str, doc_id: str) -> None:
        self._role_grants.get(role, set()).discard(doc_id)

    def allowed_docs(self, principal: str) -> frozenset[str]:
        if not has_enterprise_license():
            return frozenset()
        out = set(self._grants.get(principal, ()))
        for role in self._roles.get(principal, ()):
            out |= self._role_grants.get(role, set())
        return frozenset(out)


def allowed_chunk_ids(
    index: Index, store: AclStore, principal: str
) -> frozenset[str]:
    """Chunks reachable through any document the principal may read.

    A paragraph shared between an allowed and a restricted document is
    allowed: the principal legitimately holds it via the allowed doc.
    """
    out: set[str] = set()
    for doc in store.allowed_docs(principal):
        out |= index.doc_membership(doc)
    return frozenset(out)


class AclIndex:
    """Read-restricted ``Index`` view. Everything outside ``allowed`` is
    invisible to retrieval: scoring never sees it, so it cannot leak."""

    def __init__(self, inner: Index, allowed: frozenset[str]) -> None:
        self._inner = inner
        self._allowed = allowed

    def _live(self, at: float | None = None) -> set[str]:
        return {c.sha256 for c in self._inner.chunks(at=at)} & self._allowed

    # ---- writes delegate; the filter governs reads only ----
    def upsert_chunk(self, chunk: Chunk, vector: tuple[float, ...]) -> None:
        self._inner.upsert_chunk(chunk, vector)

    def supersede_chunks(self, chunk_ids: Iterable[str], valid_to: float) -> None:
        self._inner.supersede_chunks(chunk_ids, valid_to)

    def upsert_edge(self, edge: Edge) -> None:
        self._inner.upsert_edge(edge)

    def supersede_edges(
        self, keys: Iterable[tuple[str, str, str]], valid_to: float
    ) -> None:
        self._inner.supersede_edges(keys, valid_to)

    def supersede_edges_touching(
        self, chunk_ids: Iterable[str], valid_to: float
    ) -> None:
        self._inner.supersede_edges_touching(chunk_ids, valid_to)

    def set_doc_membership(self, doc_id: str, chunk_ids: Iterable[str]) -> None:
        self._inner.set_doc_membership(doc_id, chunk_ids)

    def compact(self, before: float) -> int:
        return self._inner.compact(before)

    # ---- reads restricted to allowed ----
    def chunks(self, at: float | None = None) -> tuple[Chunk, ...]:
        return tuple(
            c for c in self._inner.chunks(at=at) if c.sha256 in self._allowed
        )

    def edges(self, at: float | None = None) -> tuple[Edge, ...]:
        return tuple(
            e
            for e in self._inner.edges(at=at)
            if e.src in self._allowed and e.dst in self._allowed
        )

    def vector(self, chunk_id: str) -> tuple[float, ...] | None:
        if chunk_id not in self._allowed:
            return None
        return self._inner.vector(chunk_id)

    def chunk_versions(self, chunk_id: str) -> tuple[Chunk, ...]:
        if chunk_id not in self._allowed:
            return ()
        return self._inner.chunk_versions(chunk_id)

    def edge_versions(self, key: tuple[str, str, str]) -> tuple[Edge, ...]:
        if key[0] not in self._allowed or key[1] not in self._allowed:
            return ()
        return self._inner.edge_versions(key)

    def postings(self, term: str) -> Mapping[str, int]:
        return {
            cid: n
            for cid, n in self._inner.postings(term).items()
            if cid in self._allowed
        }

    def chunk_len(self, chunk_id: str) -> int:
        if chunk_id not in self._allowed:
            return 0
        return self._inner.chunk_len(chunk_id)

    def avg_chunk_len(self) -> float:
        live = self._live()
        if not live:
            return 0.0
        return sum(self._inner.chunk_len(c) for c in live) / len(live)

    def doc_count(self) -> int:
        return len(self._live())

    def doc_membership(self, doc_id: str) -> frozenset[str]:
        return frozenset(self._inner.doc_membership(doc_id) & self._allowed)

    def doc_ids(self) -> frozenset[str]:
        # Enumerating a doc leaks its existence (THREAT_MODEL assets);
        # only docs with at least one allowed chunk surface.
        return frozenset(
            d
            for d in self._inner.doc_ids()
            if self._inner.doc_membership(d) & self._allowed
        )

    def referring_docs(self, chunk_id: str) -> frozenset[str]:
        if chunk_id not in self._allowed:
            return frozenset()
        # Only docs that themselves surface through the allowed set.
        return frozenset(
            d
            for d in self._inner.referring_docs(chunk_id)
            if self._inner.doc_membership(d) & self._allowed
        )


def acl_view(
    index: Index, store: AclStore, principal: str
) -> AclIndex:
    """Build the restricted index a principal is allowed to query."""
    return AclIndex(index, allowed_chunk_ids(index, store, principal))
