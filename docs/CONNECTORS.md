# Connectors

A connector is anything that yields `SourceDocument` records —
`doc_id`, `text`, `at`, optional `error`. `sync_index` diffs what the
source reports against the index, so the connector's only real job is
*faithfully reporting the current corpus*.

## Shipped connectors

| Source | Input | Notes |
|---|---|---|
| `FilesystemSource` | a directory | `*.md`, `*.txt` (extensions configurable); `doc_id = fs:<relpath>` |
| `ArchiveSource` | `.zip` / `.tar*` file | same extension filter inside the archive |
| `JsonlSource` | a `.jsonl` manifest | escape hatch — see below |

`graphrag-rt sync PATH` auto-selects: a `.jsonl` file → `JsonlSource`,
any other file → `ArchiveSource`, a directory → `FilesystemSource`.

## The escape hatch: JSONL manifests

Real corpora live in systems we don't ship adapters for (Notion,
Drive, Confluence, a database). The path in is a tiny export script:

```jsonl
{"id": "notion-page-abc", "text": "On-call runbook…", "at": 1730000000.0}
{"id": "drive-doc-123",   "text": "Refund policy v3…"}
```

```bash
python export_notion.py > corpus.jsonl          # your script
graphrag-rt sync corpus.jsonl                    # incremental from here
```

Semantics (same as every source):

- **`id` stable, `text` changed** → paragraph-level re-ingest; old
  facts superseded, not deleted (`query --at` still answers history).
- **`id` disappears** → delete propagates *only on a clean fetch*.
- **malformed line** → per-document error in the report, never fatal.
- **file missing** → total-source failure: `sync` aborts rather than
  erasing the corpus it can't prove is gone.

## Writing a real connector

```python
from collections.abc import Iterable
from graphrag_rt.connectors import SourceDocument, sync_index

class NotionSource:
    def __init__(self, token: str, database_id: str) -> None:
        ...

    def fetch(self) -> Iterable[SourceDocument]:
        for page in self._pages():          # your API calls
            yield SourceDocument(
                doc_id=f"notion:{page.id}",
                text=page.as_markdown(),
                at=page.last_edited_ts,
            )

report = sync_index(index, embedder, NotionSource(token, db),
                    journal=journal)
```

Contract — the properties `sync_index` relies on:

1. **Yield every live document.** An omitted `doc_id` is a delete.
2. **Fail loudly or not at all.** If the upstream read fails
   partway, raise — don't yield a partial corpus (it would propagate
   deletes for docs you never saw). Per-document problems belong in
   `SourceDocument.error`, which excludes that doc from delete
   propagation.
3. **Namespace your `doc_id`s** (`"notion:<id>"`) so several sources
   can feed one index without colliding.

## Choosing the embedder

`--embedder hash` (default) is deterministic, offline, stdlib-only —
right for tests, CI, and evaluating the mechanics. It is **lexical**:
it matches vocabulary, not meaning.

`--embedder openai` (or `GRAPHRAG_EMBEDDER=openai`) sends text to any
OpenAI-compatible `/embeddings` API — OpenAI proper, Ollama
(`OPENAI_BASE_URL=http://localhost:11434/v1`), vLLM, LiteLLM:

```bash
export OPENAI_API_KEY=sk-…
export GRAPHRAG_EMBEDDER=openai
export GRAPHRAG_EMBED_MODEL=text-embedding-3-small   # default
export GRAPHRAG_EMBED_DIM=1536                       # default
graphrag-rt sync ./docs
```

**One index, one embedder.** Vectors are stored at ingest; a query
vector whose dim differs from the stored dims now fails loudly rather
than scoring garbage. Switching embedders means a fresh index
(re-`sync`), not a migration.
