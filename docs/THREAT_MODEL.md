# Threat Model — graphrag-rt

## Assets

- **Indexed document content.** Chunks of source documents, including content
  the querying principal is not authorized to see.
- **Temporal fact history.** Superseded chunks and edges (`valid_to` set).
  Stale facts must be retrievable for audit but must not be served as current.
- **ACL / role metadata.** Document-to-principal mappings inside `ee/`. Leaking
  the existence of a restricted document is itself a leak.
- **License state.** `SORVEX_LICENSE_KEY` gates `ee/` features. The OSS core
  must run correctly with the variable unset.

## Adversaries

1. An authenticated but under-privileged principal attempting to retrieve
   chunks from documents outside its ACL.
2. A malicious document author injecting content crafted to poison retrieval
   (keyword stuffing, edge spam) or to exfiltrate via prompt injection in
   downstream consumers.
3. An operator misconfiguring ACLs so that a silent deny-all or allow-all
   results.

## Trust boundaries

- **Ingestion boundary.** Arbitrary text enters `ingest/` via
  `DocumentSource` implementations. Chunking and hashing are pure; no
  content is trusted beyond byte identity. `ArchiveSource` reads zip/tar
  members in memory only — member names are never used as filesystem
  paths, so archive path traversal cannot write files — and enforces
  member-count and decompressed-byte caps to bound hostile or malformed
  archives.
- **State-file boundary.** The CLI loads index snapshots and audit
  journals from operator-supplied paths. Both are integrity-checked on
  load (snapshot checksum, journal hash chain); tampered state aborts
  the command rather than serving unverified data. Writes are atomic —
  temp file, fsync, rename — so a crash mid-save leaves the last complete
  state intact instead of a torn file the checksum would reject.
- **Retrieval boundary.** The ACL filter is applied *before* scoring, inside
  `ee/`, so unauthorized chunks never reach BM25/vector/graph scoring or the
  result set. Fail-closed: a principal with no matching ACL sees nothing.
- **License boundary.** `ee/license_check.py` guards enterprise features. Any
  `ee/` import path must degrade gracefully, never error, in OSS mode.

## Invariants

- 0% unauthorized chunk leakage, verified by `tests/test_ee_acl.py` including
  an adversarial case where a restricted chunk outranks all allowed chunks on
  every scoring channel.
- Core test suite passes with `ee/` deleted (`AGENTS.md` invariant 1).
- Superseded chunks are never returned for current-state queries; they are
  reachable only through explicit as-of queries.
- No secrets, PII, or document content in logs, benchmarks, or test fixtures.
