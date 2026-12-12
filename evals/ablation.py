"""Channel-ablation eval on the seeded 20-query suite.

Runs the same corpus and queries through each retrieval-channel subset
so the contribution of BM25, dense cosine, and graph PageRank is
measurable rather than asserted. Results are tagged ``tier=synthetic``
per EVALUATION_METHODOLOGY §3 and written to ``evals/results.json``.

Usage::

    python -m evals.ablation
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from benchmarks.corpus import build_corpus
from benchmarks.run_benchmark import _gold_rank, _recall_and_mrr
from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve

RESULTS_PATH = Path(__file__).with_name("results.json")
TOP_K = 5

ARMS: dict[str, tuple[str, ...]] = {
    "bm25_only": ("bm25",),
    "cosine_only": ("cosine",),
    "graph_only": ("graph",),
    "bm25_cosine": ("bm25", "cosine"),
    "bm25_graph": ("bm25", "graph"),
    "full": ("bm25", "cosine", "graph"),
}


def run_ablation(seed: int = 7) -> dict[str, Any]:
    index = InMemoryIndex()
    embedder = HashEmbedder()
    docs, queries = build_corpus(seed)
    for doc in docs:
        ingest_document(index, embedder, doc.doc_id, doc.text, at=1.0)
        for at, text in doc.edits:
            ingest_document(index, embedder, doc.doc_id, text, at=at)

    arms: dict[str, dict[str, float]] = {}
    for name, channels in ARMS.items():
        ranks: list[int | None] = []
        for q in queries:
            hits = retrieve(
                index,
                embedder,
                q.query,
                top_k=TOP_K,
                at=q.at,
                channels=channels,
            )
            ranks.append(_gold_rank(hits, q.gold_substring))
        recall, mrr = _recall_and_mrr(ranks)
        arms[name] = {"recall_at_k": recall, "mrr": mrr}

    return {
        "tier": "synthetic",
        "seed": seed,
        "queries": len(queries),
        "top_k": TOP_K,
        "arms": arms,
    }


def main() -> int:
    results = run_ablation()
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
