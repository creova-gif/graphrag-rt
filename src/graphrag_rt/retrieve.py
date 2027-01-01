"""Hybrid retrieval: RRF fusion over BM25, dense cosine, and 2-hop
personalized PageRank (TASKS.md item 2).

Each channel produces a ranking over index chunks; reciprocal-rank fusion
combines them. ``at`` projects the index to a past point in time, so a
query can retrieve the facts that were current then. ``expand`` widens
BM25 query terms over inflectional suffix families (``fail`` →
``fails/failed/failing/…``) at half weight; cosine and graph channels
are unaffected.
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Mapping

from pydantic import BaseModel

from graphrag_rt.audit import AuditJournal
from graphrag_rt.embeddings import EmbeddingProvider
from graphrag_rt.index import Index
from graphrag_rt.models import Chunk, Edge
from graphrag_rt.text import expand_terms, tokenize

BM25_K1 = 1.5
BM25_B = 0.75
RRF_K = 60.0
PPR_DAMPING = 0.85
PPR_ITERS = 20
GRAPH_SEED_TOP = 8
GRAPH_HOPS = 2


class ScoredChunk(BaseModel, frozen=True):
    chunk: Chunk
    score: float
    channels: dict[str, float]
    # A shortest seed->hit edge path witnessing why the graph channel
    # reached this chunk. Empty unless retrieved with explain=True.
    witness_path: tuple[Edge, ...] = ()


ALL_CHANNELS: tuple[str, ...] = ("bm25", "cosine", "graph")


def retrieve(
    index: Index,
    embedder: EmbeddingProvider,
    query: str,
    *,
    top_k: int = 10,
    at: float | None = None,
    channels: tuple[str, ...] = ALL_CHANNELS,
    explain: bool = False,
    expand: bool = False,
    journal: AuditJournal | None = None,
) -> list[ScoredChunk]:
    live = index.chunks(at=at)
    live_ids = {c.sha256 for c in live}
    if not live_ids:
        _log_query(journal, query, at, [])
        return []

    scores: dict[str, dict[str, float]] = {}
    if "bm25" in channels:
        terms = tokenize(query)
        weights = (
            expand_terms(terms)
            if expand
            else {t: 1.0 for t in set(terms)}
        )
        scores["bm25"] = _bm25(index, weights, live_ids)
    if "cosine" in channels:
        scores["cosine"] = _cosine(index, embedder, query, live_ids)
    seeds: dict[str, float] = {}
    if "graph" in channels:
        seeds = _seed_set(
            scores.get("bm25", {}), scores.get("cosine", {})
        )
        scores["graph"] = _pagerank(index, seeds, live_ids, at)

    witness: dict[str, tuple[Edge, ...]] = {}
    if explain and scores.get("graph"):
        witness = _witness_paths(
            index, live_ids, {c: s for c, s in seeds.items() if s > 0}, at
        )

    fused = _rrf(scores)
    by_id = {c.sha256: c for c in live}
    ranked = sorted(fused.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
    hits = [
        ScoredChunk(
            chunk=by_id[cid],
            score=score,
            channels={name: s.get(cid, 0.0) for name, s in scores.items()},
            witness_path=witness.get(cid, ()),
        )
        for cid, score in ranked
    ]
    _log_query(journal, query, at, [h.chunk.sha256 for h in hits])
    return hits


def _log_query(
    journal: AuditJournal | None,
    query: str,
    at: float | None,
    hit_ids: list[str],
) -> None:
    if journal is None:
        return
    journal.record(
        "query",
        at if at is not None else -1.0,
        {
            "query": query,
            "as_of": "current" if at is None else str(at),
            "hits": ",".join(hit_ids),
        },
    )


def _bm25(
    index: Index, terms: Mapping[str, float], live_ids: set[str]
) -> dict[str, float]:
    n = max(len(live_ids), 1)
    avgdl = max(index.avg_chunk_len(), 1e-9)
    scores: dict[str, float] = {}
    for term, weight in terms.items():
        df = sum(1 for cid in index.postings(term) if cid in live_ids)
        if df == 0:
            continue
        idf = weight * math.log((n - df + 0.5) / (df + 0.5) + 1.0)
        for cid, tf in index.postings(term).items():
            if cid not in live_ids:
                continue
            dl = max(index.chunk_len(cid), 1)
            scores[cid] = scores.get(cid, 0.0) + idf * (
                tf * (BM25_K1 + 1)
            ) / (tf + BM25_K1 * (1 - BM25_B + BM25_B * dl / avgdl))
    return scores


def _cosine(
    index: Index,
    embedder: EmbeddingProvider,
    query: str,
    live_ids: set[str],
) -> dict[str, float]:
    (q,) = embedder.embed([query])
    out: dict[str, float] = {}
    for cid in sorted(live_ids):
        v = index.vector(cid)
        if v is None:
            continue
        if len(q) != len(v):
            raise ValueError(
                f"embedder dim {len(q)} != stored vector dim {len(v)} — "
                "re-ingest the corpus with the same embedder"
            )
        s = sum(a * b for a, b in zip(q, v, strict=True))
        if s > 0.0:
            out[cid] = s
    return out


def _seed_set(
    bm25: Mapping[str, float], vec: Mapping[str, float]
) -> dict[str, float]:
    """Top candidates from lexical+dense channels seed the graph walk."""
    merged: dict[str, float] = {}
    for source in (bm25, vec):
        ranked = sorted(
            source.items(), key=lambda kv: (-kv[1], kv[0])
        )
        for rank, (cid, s) in enumerate(ranked[:GRAPH_SEED_TOP]):
            merged[cid] = max(merged.get(cid, 0.0), s / (rank + 1))
    return merged


def _pagerank(
    index: Index,
    seeds: Mapping[str, float],
    live_ids: set[str],
    at: float | None,
) -> dict[str, float]:
    """Personalized PageRank restricted to the seeds' 2-hop neighborhood."""
    adj: dict[str, set[str]] = {cid: set() for cid in live_ids}
    for e in index.edges(at=at):
        if e.src in live_ids and e.dst in live_ids:
            adj[e.src].add(e.dst)
            adj[e.dst].add(e.src)

    seeds = {c: s for c, s in seeds.items() if c in live_ids and s > 0}
    if not seeds:
        return {}

    neigh = set(seeds)
    frontier = set(seeds)
    for _ in range(GRAPH_HOPS):
        frontier = {w for u in frontier for w in adj[u]} - neigh
        neigh |= frontier

    total = sum(seeds.values())
    teleport = {c: s / total for c, s in seeds.items()}
    rank = {c: teleport.get(c, 0.0) for c in neigh}
    for _ in range(PPR_ITERS):
        nxt = {c: (1 - PPR_DAMPING) * teleport.get(c, 0.0) for c in neigh}
        for u in sorted(neigh):
            out = adj[u] & neigh
            if not out:
                continue
            share = PPR_DAMPING * rank.get(u, 0.0) / len(out)
            for w in sorted(out):
                nxt[w] += share
        rank = nxt
    return rank


def _witness_paths(
    index: Index,
    live_ids: set[str],
    seeds: Mapping[str, float],
    at: float | None,
) -> dict[str, tuple[Edge, ...]]:
    """Shortest-edge-path witness from a seed to each graph-reached chunk.

    BFS over the same adjacency and hop bound PageRank uses, so the path
    is a witness that connectivity exists, not a claim about score
    attribution.
    """
    adj: dict[str, set[str]] = {cid: set() for cid in live_ids}
    pair_edge: dict[frozenset[str], Edge] = {}
    for e in sorted(index.edges(at=at), key=lambda e: e.key()):
        if e.src in live_ids and e.dst in live_ids:
            adj[e.src].add(e.dst)
            adj[e.dst].add(e.src)
            pair_edge.setdefault(frozenset((e.src, e.dst)), e)

    live_seeds = sorted(c for c in seeds if c in live_ids)
    parent: dict[str, str] = {}
    frontier, seen = set(live_seeds), set(live_seeds)
    for _ in range(GRAPH_HOPS):
        nxt: set[str] = set()
        for u in sorted(frontier):
            for w in sorted(adj[u] - seen):
                parent.setdefault(w, u)
                nxt.add(w)
                seen.add(w)
        frontier = nxt

    def path_to(node: str) -> list[str]:
        path = [node]
        while path[-1] in parent:
            path.append(parent[path[-1]])
        path.reverse()
        return path

    out: dict[str, tuple[Edge, ...]] = {}
    for node in sorted(seen):
        nodes = path_to(node)
        edges = tuple(
            pair_edge[frozenset((a, b))]
            for a, b in itertools.pairwise(nodes)
            if frozenset((a, b)) in pair_edge
        )
        if nodes[0] in live_seeds and (edges or node in live_seeds):
            out[node] = edges
    return out


def _rrf(channels: Mapping[str, Mapping[str, float]]) -> dict[str, float]:
    fused: dict[str, float] = {}
    for scores in channels.values():
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        for rank, (cid, _s) in enumerate(ranked, start=1):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    return fused
