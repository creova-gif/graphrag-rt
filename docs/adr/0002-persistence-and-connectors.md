# ADR-0002: File-backed persistence and the DocumentSource seam

## Status

Accepted.

## Context

ADR-0001 left durability open ("storage is in-memory for v1"). Shipping a
usable product requires surviving process exits, and proving the ingestion
boundary is real requires a second `DocumentSource` that is not a mounted
filesystem.

## Decision

- **Two file-backed state stores, both integrity-checked on load.**
  - Index: one JSON snapshot (`InMemoryIndex.dump`/`load`) carrying a
    checksum. A corrupted or tampered snapshot fails to load rather than
    silently serving unverified data.
  - Journal: `AuditJournal` serializes to JSONL; the hash chain is
    re-verified on load. Truncation or edit breaks verification.
- **No database dependency.** The product's tamper-evidence story depends on
  files an operator can copy, diff, and attest — a SQLite or service
  dependency would weaken portability (moat register, data-portability
  constraint). A database backend can still attach behind the same
  protocols later; nothing in this decision blocks it.
- **`DocumentSource` is the only ingestion contract.** `sync_index` consumes
  `fetch() -> Iterable[SourceDocument]` and never inspects where documents
  came from. `FilesystemSource` and `ArchiveSource` (zip/tar corpora,
  in-memory reads, member-count and byte caps) share identical semantics:
  unreadable input raises *before* the sync starts, so a failed source can
  never erase indexed state; per-document failures yield error records, not
  aborts.
- **One `graphrag-rt` CLI** owns the lifecycle: `sync`/`add`/`query`/
  `history`/`docs`/`stats`/`audit-verify`/`verify`. `sync` dispatches on
  path shape — directory → `FilesystemSource`, file → `ArchiveSource`.

## Consequences

- Every state file is self-verifying: operators can `verify` and
  `audit-verify` without trusting the writer.
- Adding a third connector (e.g. a remote object store) requires no change
  to `sync_index` or the CLI beyond source selection — the seam is proven
  by two implementations, not asserted by one.
- Whole-snapshot persistence is O(index) on every save. That is acceptable
  at the documented benchmark scale (100 docs, ~4k chunks); chunked or
  incremental snapshot layout is a future decision when corpus size
  demands it, and the file format can evolve behind `load`/`dump`.
- Archive ingestion reads members into memory under caps; path traversal in
  member names cannot write to disk because nothing is extracted.
