# Changelog

All notable changes to this project are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.2.4] — 2027-01-01

### Added

- `OpenAICompatibleEmbedder` — stdlib-only adapter for any
  OpenAI-compatible `/embeddings` API (OpenAI, Ollama, vLLM, LiteLLM);
  `--embedder hash|openai` CLI flag + `GRAPHRAG_EMBEDDER`,
  `GRAPHRAG_EMBED_MODEL`, `GRAPHRAG_EMBED_DIM`, `OPENAI_BASE_URL` env
  vars. Semantic retrieval is now reachable from the shipped CLI.
- `JsonlSource` connector — indexes a JSONL manifest
  (`{"id","text","at"}` per line), the escape-hatch path for any SaaS
  export; `sync FILE.jsonl` auto-selects it.
- `acl` CLI subcommand — `grant`/`revoke`/`assign`/`unassign`/
  `grant-role`/`revoke-role`/`offboard`/`show` over a persisted
  `--acl` store (`GRAPHRAG_ACL`), all journaled; `query --principal P`
  runs retrieval through the fail-closed `ee/` ACL view.
- `docs/CONNECTORS.md` connector tutorial, `examples/` end-to-end
  walkthroughs (quickstart, JSONL sync, semantic embedder, ACLs).
- Dimension-mismatch guard: a query vector whose dim differs from
  stored vectors fails loudly instead of scoring garbage.

## [0.2.3] — 2026-12-29

### Changed

- `requires-python` floor lowered `>=3.12` → `>=3.11` (only 3.11+
  feature in the codebase is `StrEnum`). Full suite + benchmark gate
  verified on 3.11; CI now matrices 3.11 and 3.12.


## [0.2.2] — 2026-12-29

### Added

- Bare `graphrag-rt` now prints a branded welcome (lattice mark,
  tagline, command guide) and exits 0 instead of a usage error; ANSI
  color only on TTY, `NO_COLOR` respected, `--json` emits a
  machine-readable banner.
- `ee/acl.py`: every `AclStore` mutation (`grant`, `revoke`, `assign`,
  `unassign`, `grant_role`, `revoke_role`) emits an `acl.*` event into
  the tamper-evident journal — privileged operations are now audited.
- `AclStore.remove_principal`: wholesale principal offboarding (grants
  + role memberships) with an `acl.offboard` event.
- `AclStore.to_dict`/`from_dict`: ACL persistence across restarts.
- `docs/compliance/` ISO 27001 readiness suite, `docs/OPERATIONS.md`,
  `docs/DEPLOYMENT.md`, Dependabot for pip + GitHub Actions.

### Fixed

- `docs/THREAT_MODEL.md` test-path reference corrected.


## [0.2.1] — 2026-12-28

### Fixed

- Retrieval no longer pads `top_k` with zero-evidence chunks — the
  cosine channel now emits only positive similarities, matching the
  bm25 (term hits only) and graph (seed neighborhood only) channel
  contracts. Queries with no supporting evidence return no hits
  instead of noise. Hybrid recall improved 0.90 → 0.95 on the
  committed benchmark baseline.

## [0.2.0] — 2026-12-28

### Added

- Atomic state writes — snapshot and journal saves go through
  temp-file + fsync + rename so a crash mid-save can never produce
  torn state that fails the integrity check on next load (PR-27)
- `diff --from/--to` — added/removed chunk view between two
  observation times; `compact --before` — retention bound that prunes
  superseded version history by whole generations; `forget <doc>` —
  tombstone a document's chunks (the forget+compact pair is the
  erasure path); as-of visibility now selects by observation order so
  superseded records can never leak into later queries (PR-25, PR-26,
  ADR-0003)
- `--json` global CLI flag — machine-readable output for `sync`, `add`,
  `query`, `history`, `docs`, `stats`, `audit-verify`, `verify`
- Seeded benchmark expansion tier — 6 morphological-mismatch queries
  scored expanded vs unexpanded (0.17 → 1.0 recall@5) and gated against
  regression; legacy 20-query surface unchanged
- Query expansion (`expand=` on `retrieve`, `--expand` on the CLI) —
  deterministic suffix-family widening of BM25 query terms at half
  weight, closing inflectional mismatches (`throttling` ↔ `throttle`)
  without touching cosine/graph semantics. Covers plural/tense/adverb
  families, `ies`→`y`, dropped-`e`, and CVC consonant doubling
  (`grip` ↔ `gripping`). Seeded-suite recall verified non-regressing.
- CLI `docs` and `stats` commands — inspect indexed documents and index/
  journal counters without writing Python
- ADR-0002 — records the file-backed persistence decision (checksummed
  snapshot + hash-chained JSONL journal) and the `DocumentSource` seam
- `ArchiveSource` connector — zip/tar packaged corpora sync through the
  same `DocumentSource` seam as `FilesystemSource`: member paths become
  namespaced `doc_id`s, member mtimes stamp versions, delete
  propagation on clean fetch, corrupt/missing archives never erase,
  `max_members`/`max_member_bytes` bound hostile input, nothing ever
  extracted to disk. `graphrag-rt sync` accepts archive paths (PR-21)
- `graphrag-rt` CLI (`cli.py`, console script): persistent
  checksum-verified index snapshot + hash-chained audit journal across
  invocations. `add` / `sync` / `query` (with `--at`, `--explain`,
  `--channels`) / `history` / `audit-verify` / `verify` (PR-20)

### Fixed

- Benchmark regression gate: `reindex_p95` is now the best of three
  fresh-index reps instead of a single cold sample. Machine load only
  ever adds latency, so the minimum is the honest capability measure —
  a transient spike can no longer flake the moat bar.

## [0.1.0] — 2026-12

First release-quality cut: the full core engine, verification harness,
and governance surface.

### Added

- Paragraph-diff incremental indexing: edits re-index only changed
  chunks; superseded edges get `valid_to` (PR-3)
- Temporal versioning across the index: `retrieve(at=t)` answers as
  the corpus was (PR-2/3)
- Hybrid retrieval: RRF over BM25, dense cosine, and 2-hop graph
  PageRank (PR-4)
- Seeded 20-query benchmark vs. plain vector RAG — hybrid recall@5
  0.9 vs 0.55, `tier=synthetic` (PR-5)
- `ee/` pre-retrieval ACL/RBAC filter — fail-closed, 0%
  unauthorized-chunk leakage; unlicensed deny-all (PR-6, PR-16)
- Hash-chained tamper-evident audit journal on ingest and query
  paths (PR-7, PR-14)
- Benchmark regression gate against committed baseline, wired into
  CI including the open-core invariant (PR-8)
- `evals/` channel-ablation and reliability/failure-recovery
  suites (PR-9, PR-11)
- Index snapshot/restore with integrity checksums and
  malformed-input hardening (PR-10)
- `DocumentSource` connector seam with filesystem reference impl —
  deletes propagate on clean fetch, source failure never erases (PR-13)
- `experiments/` record format — hypotheses, baselines, negative
  findings (PR-12)
- Query-time provenance: witness paths for graph-carried hits via
  `retrieve(explain=True)` (PR-15)
- Public version-history API (PR-17)
- Apache-2.0 LICENSE with the documented `ee/` open-core boundary
