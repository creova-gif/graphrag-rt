"""Reliability and failure-recovery eval on the seeded corpus.

EVALUATION_METHODOLOGY §2 names "Reliability & Failure Recovery" a core
metric axis: behavior under malformed inputs and offline/retry
scenarios. Each scenario below is a deterministic pass/fail check; the
suite reports the fraction passing per scenario. Results are tagged
``tier=synthetic`` per §3 and written to
``evals/reliability_results.json``.

Usage::

    python -m evals.reliability
"""
from __future__ import annotations

import copy
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from benchmarks.corpus import build_corpus
from graphrag_rt.audit import AuditJournal
from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve

RESULTS_PATH = Path(__file__).with_name("reliability_results.json")


def _corpus_index(seed: int = 7) -> tuple[InMemoryIndex, HashEmbedder]:
    index = InMemoryIndex()
    embedder = HashEmbedder()
    docs, _ = build_corpus(seed)
    for doc in docs:
        ingest_document(index, embedder, doc.doc_id, doc.text, at=1.0)
        for at, text in doc.edits:
            ingest_document(index, embedder, doc.doc_id, text, at=at)
    return index, embedder


def _crash_restore_fidelity() -> int:
    """Post-snapshot writes are lost on crash; restore must reproduce the
    snapshot state exactly, byte for byte."""
    index, emb = _corpus_index()
    snap = index.dump()
    ingest_document(index, emb, "post-crash-write", "volatile data", at=9.0)
    restored = InMemoryIndex.load(snap)
    return int(restored.dump() == snap)


def _corruption_rejection() -> int:
    index, _ = _corpus_index()
    snap = index.dump()
    mutants = []
    mutators: tuple[Callable[[dict[str, Any]], object], ...] = (
        lambda p: p["docs"].update({"forged": ["x"]}),
        lambda p: p["vectors"].clear(),
        lambda p: p["edges"].clear(),
        lambda p: p["chunks"].popitem(),
        lambda p: p.pop("checksum"),
        lambda p: p.update({"checksum": "0" * 64}),
    )
    for mutate in mutators:
        mutant = copy.deepcopy(snap)
        mutate(mutant)
        mutants.append(mutant)
    rejected = 0
    for m in mutants:
        try:
            InMemoryIndex.load(m)
        except (ValueError, KeyError):
            rejected += 1
    return rejected


def _malformed_ingest() -> int:
    cases = [
        "",
        "   ",
        "\n\n\n\n",
        " \n \n\n \n ",
        "héllo wörld ünïcode\n\nemoji para 🚀",
        "x" * 100_000,
        "single line no breaks",
        "\t tabs \t and \t spaces \n\n second para",
    ]
    handled = 0
    for i, text in enumerate(cases):
        index, emb = InMemoryIndex(), HashEmbedder()
        try:
            report = ingest_document(index, emb, f"mal-{i}", text, at=1.0)
            assert index.doc_count() == report.chunks_added
            handled += 1
        except Exception as exc:  # noqa: BLE001 — eval counts, doesn't raise
            print(f"malformed case {i} raised {exc!r}", file=sys.stderr)
    return handled


def _retry_idempotent() -> int:
    index, emb = InMemoryIndex(), HashEmbedder()
    text = "alpha one\n\nbeta two\n\ngamma three"
    ingest_document(index, emb, "d", text, at=1.0)
    baseline = index.dump()
    rep_same = ingest_document(index, emb, "d", text, at=1.0)
    rep_later = ingest_document(index, emb, "d", text, at=5.0)
    stable = index.dump() == baseline
    no_ops = (
        rep_same.chunks_added == rep_same.chunks_superseded == rep_same.edges_added == rep_same.edges_superseded == 0
        and rep_later.chunks_added == rep_later.chunks_superseded == rep_later.edges_added == rep_later.edges_superseded == 0
    )
    return int(stable and no_ops)


def _audit_chain_integrity() -> int:
    journal = AuditJournal()
    index, emb = InMemoryIndex(), HashEmbedder()
    for i in range(5):
        ingest_document(
            index, emb, f"d{i}", f"para {i} a\n\npara {i} b", at=float(i),
            journal=journal,
        )
    retrieve(index, emb, "para 1", top_k=3)
    intact = journal.verify()
    forged = journal._events[2].model_copy(update={"kind": "forged"})
    journal._events[2] = forged
    detected = not journal.verify()
    return int(intact and detected)


SCENARIOS: dict[str, tuple[str, Any, int]] = {
    "crash_restore_fidelity": ("binary", _crash_restore_fidelity, 1),
    "corruption_rejection": ("count", _corruption_rejection, 6),
    "malformed_ingest": ("count", _malformed_ingest, 8),
    "retry_idempotent": ("binary", _retry_idempotent, 1),
    "audit_chain_integrity": ("binary", _audit_chain_integrity, 1),
}


def run_reliability(seed: int = 7) -> dict[str, Any]:
    scenarios: dict[str, dict[str, Any]] = {}
    for name, (kind, fn, total) in SCENARIOS.items():
        passed = fn()
        scenarios[name] = {
            "checks": total,
            "passed": passed,
            "rate": passed / total,
        }
    return {
        "tier": "synthetic",
        "seed": seed,
        "all_passed": all(s["passed"] == s["checks"] for s in scenarios.values()),
        "scenarios": scenarios,
    }


def main() -> int:
    results = run_reliability()
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
