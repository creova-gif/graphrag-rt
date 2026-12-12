# GraphRAG-RT: Real-Time Incremental Graph-Vector RAG Engine

- **Spec Doc:** [GraphRAG-RT: Real-Time Incremental Graph-Vector RAG Engine](https://docs.google.com/document/d/1OOCnfgyVHsnyfaO1jS9IS-gl41SgoTa8jIXPS1B1mnk/edit?usp=drivesdk&ouid=110227624285917376281)
- **Roadmap:** [00 - Sorvex Labs](https://docs.google.com/document/d/1mg1C239N5HJAvd8HAl2oJxnJRkkxJv0Fdq8p9hslbyA/edit?usp=drivesdk&ouid=110227624285917376281)
- **License:** Open-Core (Apache-2.0/MIT outside `ee/`; commercial `ee/LICENSE` inside `ee/`).

## Quickstart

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

See `benchmarks/README.md` for measured baselines and `evals/README.md`
for the evaluation tiers those numbers mean — and don't mean.
