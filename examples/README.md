# examples/

End-to-end walkthroughs. Run from the repo root with the package
installed (`pip install -e .` or `uv sync`).

## `quickstart.sh` — the full loop in 60 seconds

```bash
./examples/quickstart.sh
```

Syncs `corpus/`, queries it, demonstrates incremental re-sync,
temporal query (`--at`), the erasure path (`forget`), and integrity
verification — with no external services.

## `jsonl-sync.sh` — corpus from a SaaS export

```bash
./examples/jsonl-sync.sh
```

Any system that can emit `{id, text}` lines can feed the index — see
[docs/CONNECTORS.md](../docs/CONNECTORS.md) for the contract.

## `semantic-embedder.sh` — real embeddings

Needs `OPENAI_API_KEY` (or a local Ollama). The hash embedder is
lexical; this shows semantic recall on a paraphrase query.

## `acls.sh` — document-level ACLs (ee/)

Needs a source checkout (`ee/` ships in the repo, not the wheel) and
`SORVEX_LICENSE_KEY`. Grants alice one doc, bob a role for another,
then shows each principal's restricted view of the same query —
fail-closed when the key is unset.
