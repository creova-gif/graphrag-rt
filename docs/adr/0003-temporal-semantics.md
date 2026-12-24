# ADR-0003: Temporal observation semantics and retention generations

## Status

Accepted.

## Context

ADR-0001 put versioning inside the records: every chunk and edge carries
`valid_from`/`valid_to`, supersession appends a closing (flip) record
instead of deleting. Two correctness questions that model left
underspecified surfaced while shipping `diff` and `compact`:

1. **Which record is visible at time `t`?** An interval-membership test
   (`valid_from <= t < valid_to or open`) lets the original open record
   (`valid_to=None`) match every `t` after a later flip record closed it
   — superseded facts leaked into post-supersede as-of queries.
2. **What may retention pruning remove?** Dropping a closed record while
   keeping the open record it closed resurrects a dead identity.

## Decision

- **Visibility is decided by observation order.** An open record is
  observed at `valid_from`; a closed record is observed at `valid_to`
  (the moment its observation was corrected). The version visible at `t`
  is the record with the latest observation `<= t`. A flip record
  therefore shadows the earlier open record it replaced for every `t`
  at or after its `valid_to`, which is what "superseded" means.
- **Compaction cuts whole generations.** `compact(before)` removes the
  prefix of each version list ending at the last record closed at or
  before `before`. A generation — an open record plus the flip that
  closed it — is pruned atomically, so compaction can destroy history
  but can never resurrect it. Fully pruned identities also drop their
  vectors, postings, and membership references.
- **Erasure is a two-step contract.** `forget` tombstones a document's
  chunks at a timestamp (shared chunks survive because other documents
  still assert them); `compact` then destroys the tombstoned history.
  Neither step alone is erasure: forget alone leaves history queryable,
  compact alone only prunes what is already dead.

## Consequences

- As-of queries are monotonic in the right direction: once a fact is
  superseded at `T`, no `t >= T` observes it. Regression-covered in
  `tests/test_index.py`.
- `compact` is irreversible by design — that is what retention means.
  The journal records the prune count so the destruction itself is
  auditable.
- `diff --from/--to` is a read-only projection over the same visibility
  rule; it adds no new state and cannot disagree with `query --at`.
