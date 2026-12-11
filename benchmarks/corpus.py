"""Seeded synthetic benchmark corpus.

Tier: ``synthetic`` per EVALUATION_METHODOLOGY §3. All documents and gold
labels are generated deterministically from ``seed``.
"""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class BenchDoc:
    doc_id: str
    text: str
    edits: tuple[tuple[float, str], ...] = ()


@dataclass(frozen=True)
class BenchQuery:
    query: str
    gold_substring: str
    at: float | None = None


def build_corpus(seed: int = 7) -> tuple[list[BenchDoc], list[BenchQuery]]:
    """20 queries: 10 multi-hop + 10 contradictory-update (5 current, 5 as-of)."""
    rng = random.Random(seed)
    docs: list[BenchDoc] = []
    queries: list[BenchQuery] = []

    # Multi-hop chains: head -> relay -> tail via NEXT + co-occurrence edges.
    # Entity names are single tokens and unique per chain, so the gold tail
    # paragraph shares no tokens with the query: lexical and dense channels
    # alone cannot rank it; the graph channel must carry it.
    for i in range(10):
        head = f"alfanode{i:03d}"
        relay = f"relaynode{i:03d}"
        tail = f"targetnode{i:03d}"
        docs.append(
            BenchDoc(
                doc_id=f"chain-{i:03d}",
                text=(
                    f"{head} connects to {relay} through the relay mesh\n\n"
                    f"{relay} forwards sealed packets toward {tail}\n\n"
                    f"{tail} terminates the chain and signs the ledger"
                ),
            )
        )
        queries.append(BenchQuery(query=head, gold_substring=f"{tail} terminates"))

    # Contradictory updates: v1 superseded by v2. Even indices ask for the
    # current fact; odd indices ask for the fact as-of the earlier time.
    for i in range(10):
        thing = f"morphex-{i:03d}"
        v1 = f"the {thing} valve rating is {400 + i} psi under load"
        v2 = f"the {thing} valve rating is {900 + i} psi under load"
        docs.append(
            BenchDoc(doc_id=f"fact-{i:03d}", text=v1, edits=((2.0, v2),))
        )
        if i % 2 == 0:
            queries.append(
                BenchQuery(f"{thing} valve rating", f"{900 + i} psi")
            )
        else:
            queries.append(
                BenchQuery(f"{thing} valve rating", f"{400 + i} psi", at=1.5)
            )

    # Filler widens the ranking field so vector-only top-5 is not free.
    filler_vocab = [
        "quilt", "harbor", "lantern", "meadow", "cobalt",
        "prism", "willow", "granite", "saffron", "tundra",
    ]
    for i in range(30):
        w = rng.sample(filler_vocab, 3)
        docs.append(
            BenchDoc(
                doc_id=f"filler-{i:03d}",
                text=f"the {w[0]} {w[1]} rests near the {w[2]} estuary",
            )
        )
    return docs, queries
