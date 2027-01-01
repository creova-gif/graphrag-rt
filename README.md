<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/creova-gif/graphrag-rt/main/docs/assets/brand/logo-mark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/creova-gif/graphrag-rt/main/docs/assets/brand/logo-mark.svg">
    <img alt="graphrag-rt — lattice mark" src="docs/assets/brand/logo-mark.svg" width="88">
  </picture>
</p>

<h1 align="center">graphrag-rt</h1>

<p align="center">
  <strong>Retrieval that keeps the edges intact.</strong><br>
  Real-time incremental graph-vector RAG engine
</p>

<p align="center">
  <a href="https://github.com/creova-gif/graphrag-rt/actions/workflows/ci.yml"><img src="https://github.com/creova-gif/graphrag-rt/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/graphrag-rt/"><img src="https://img.shields.io/pypi/v/graphrag-rt" alt="PyPI"></a>
</p>

An embeddable retrieval engine for corpora that change. Edits re-index
only the paragraphs that changed, superseded facts stay queryable by
time, and every answer carries a witness path plus a hash-chained audit
entry — so provenance is a property of the index, not a logging
afterthought.

- **Paragraph-diff incremental indexing** — edits touch only changed
  chunks; superseded edges get `valid_to` (reindex p95 ~0.1–0.4ms
  on the seeded corpus; see `benchmarks/results.json`)
- **Hybrid retrieval** — RRF over BM25, dense cosine, and 2-hop graph
  PageRank. On the seeded 20-query benchmark: recall@5 **0.95** hybrid vs
  **0.5** vector-only (`tier=synthetic`)
- **Query-time provenance** — `explain=True` returns the shortest
  seed→hit witness path for graph-carried results
- **Time travel** — every edge is temporally versioned; `retrieve(at=t)`
  answers as the corpus was at `t`
- **Tamper-evident audit** — ingest and query append hash-chained
  journal entries; a forged or deleted entry breaks the chain
- **Fail-safe connectors** — `DocumentSource` seam proven by two impls:
  `FilesystemSource` (mounted dirs) and `ArchiveSource` (zip/tar
  corpora); a source that goes dark never erases its docs
- **Durability** — index snapshot/restore with integrity checksums;
  journal round-trips through JSONL with chain verification on load
- **Open-core boundary** — pre-retrieval ACL/RBAC filtering lives in
  `ee/` (fail-closed, 0% unauthorized-chunk leakage in tests). The core
  suite passes with `ee/` deleted — enforced in CI.

## Quickstart

```bash
pip install graphrag-rt
```

```python
from graphrag_rt import (
    AuditJournal, FilesystemSource, HashEmbedder,
    InMemoryIndex, ingest_document, retrieve, sync_index,
)

index, embedder, journal = InMemoryIndex(), HashEmbedder(), AuditJournal()

# Direct ingestion — paragraph-diffed, temporally versioned.
ingest_document(index, embedder, "doc-1", "para one\n\npara two", at=1.0,
                journal=journal)
ingest_document(index, embedder, "doc-1", "para one\n\npara two revised",
                at=2.0, journal=journal)

# Or sync a directory — deletes propagate, offline sources never erase.
report = sync_index(index, embedder, FilesystemSource("./docs"),
                    journal=journal)

hits = retrieve(index, embedder, "para two", top_k=5, journal=journal)
for hit in hits:
    print(hit.chunk.text, hit.score, hit.channels)

# Time travel: retrieve facts as they were at t=1.0.
old = retrieve(index, embedder, "para two", at=1.0)

# Durability: snapshot the index and journal; both verify on load.
from graphrag_rt.index import InMemoryIndex as _I
restored = _I.load(index.dump())
reloaded = AuditJournal.from_jsonl(journal.to_jsonl())  # raises if tampered
```

## CLI

State lives in two integrity-checked files — an index snapshot and a
hash-chained audit journal:

```bash
pip install graphrag-rt   # dev: pip install -e .

graphrag-rt --index idx.json --journal audit.jsonl sync ./docs
graphrag-rt --index idx.json --journal audit.jsonl sync corpus.zip   # archives work too
graphrag-rt --index idx.json query "bridge failure modes" --explain
graphrag-rt --index idx.json query "capacitor specs" --at 1700000000.0
graphrag-rt --index idx.json query "throttling" --expand   # suffix variants
graphrag-rt sync manifest.jsonl                              # any SaaS export via JSONL
GRAPHRAG_EMBEDDER=openai graphrag-rt sync ./docs             # semantic embeddings (OPENAI_API_KEY)
graphrag-rt --index idx.json --json stats                  # machine-readable
graphrag-rt --index idx.json docs                     # live/removed per doc
graphrag-rt --index idx.json diff --from <t0> --to <t1>  # churn between two times
graphrag-rt --index idx.json forget <doc-id>           # tombstone a doc
graphrag-rt --index idx.json compact --before <t>     # drop superseded history
graphrag-rt --index idx.json --journal audit.jsonl stats
graphrag-rt --index idx.json --journal audit.jsonl audit-verify
graphrag-rt --index idx.json verify   # snapshot checksum
```

A corrupted snapshot or forged journal entry aborts the command — the
CLI never serves unverified state.

## What the numbers mean

See `benchmarks/README.md` for measured baselines and `evals/README.md`
for the evaluation tiers those numbers mean — and don't mean. All
published figures are `tier=synthetic` on a seeded corpus; the
evaluation methodology in `docs/evaluation/` defines what a real-corpus
claim would require.

## Documentation

- `docs/PLAN.md` — architecture and implementation plan
- `docs/MOAT.md` — defensibility strategy; `docs/strategy/moat_register.yaml` — honest maturity gates
- `docs/THREAT_MODEL.md`, `SECURITY.md` — security posture
- `docs/evaluation/EVALUATION_METHODOLOGY.md` — benchmark tiers and claim rules
- `docs/research/RESEARCH_AGENDA.md`, `docs/roadmap/DEFENSIBILITY_ROADMAP.md` — what comes next
- `docs/adr/0001-domain-model.md` — core domain decisions
- `experiments/` — hypotheses, baselines, negative findings

## Design partners

Taking 2–3 pilots for the M4 moat gate — validation on real,
self-editing corpora. See `docs/DESIGN_PARTNERS.md` or the
[Discussions](https://github.com/creova-gif/graphrag-rt/discussions)
board.

## License

Open-core: Apache-2.0 for everything outside `ee/`; `ee/` carries its
own commercial license. Internal design docs: [spec](https://docs.google.com/document/d/1OOCnfgyVHsnyfaO1jS9IS-gl41SgoTa8jIXPS1B1mnk/edit?usp=drivesdk&ouid=110227624285917376281),
[roadmap](https://docs.google.com/document/d/1mg1C239N5HJAvd8HAl2oJxnJRkkxJv0Fdq8p9hslbyA/edit?usp=drivesdk&ouid=110227624285917376281)
(access-restricted).
