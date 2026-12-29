# Operations Runbook — graphrag-rt

Operating model: graphrag-rt is an embeddable library + CLI. The operator
is whoever runs the CLI or hosts the library. Persistent state is exactly
two files; everything below follows from that.

## State files

| File | Contents | Integrity |
|---|---|---|
| index snapshot (`--index`, default `index.snapshot.json`) | full versioned corpus: chunks, edges, vectors, doc membership | SHA-256 checksum verified on every load |
| audit journal (`--journal`, default `audit.jsonl`) | append-only hash-chained event log (ingest, forget, compact, query, acl.*) | chain verified on every load; `audit-verify` on demand |

Both writes are atomic (temp file → fsync → rename). A torn write is
impossible; the worst case is the previous complete state.

## Backup

- Back up **both** files together — a journal without its index (or vice
  versa) is an incomplete audit trail.
- Any filesystem-level backup works; the files are plain JSON/JSONL.
- Restore = place the files back and run `graphrag-rt verify` +
  `graphrag-rt audit-verify`. Refuse to operate on files that fail
  either check — that is the tamper signal working as designed.

## Routine verification

```bash
graphrag-rt --index IDX --journal JRN verify        # snapshot checksum
graphrag-rt --index IDX --journal JRN audit-verify  # hash chain
graphrag-rt --index IDX --journal JRN stats         # counters
```

Run `audit-verify` on a schedule matching your change cadence; a broken
chain means someone edited or deleted events — treat as a security event.

## Retention and erasure

- `forget <doc-id>` tombstones a document's chunks (as-of queries still
  see history).
- `compact --before <ts>` **destroys** superseded history before `ts`.
  This is the erasure path: forget, then compact. Compact is
  irreversible — snapshot first if in doubt.
- `remove_principal` (ee `AclStore`) strips a principal's grants and
  role memberships and records `acl.offboard`.

## Secrets

- `SORVEX_LICENSE_KEY` is read from the environment only, never logged,
  never persisted. Inject it via your secret store (env var, CI secret);
  never commit it.
- No other credentials exist in the product. Connector credentials are
  the integrator's concern via the `DocumentSource` seam.

## Incident notes

- **Broken journal chain**: stop writes, preserve both files, diff
  against last-known-good backup, file an issue per SECURITY.md.
- **Source went dark**: `sync` records the failure and does NOT delete —
  re-run after the source recovers; state converges idempotently.
- **Tampered snapshot**: `verify` fails; restore from backup.

## Capacity

In-memory index: memory scales with corpus size × retained versions.
`compact` bounds version growth; benchmarks publish seeded numbers
(`benchmarks/results.json`, `evals/results.json`).
