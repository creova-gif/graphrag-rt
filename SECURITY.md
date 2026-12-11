# Security Policy — graphrag-rt

## Reporting

Report vulnerabilities privately to the maintainers before public disclosure.
Do not file exploit details in public issues.

## Scope

- `src/graphrag_rt/` — OSS core (Apache-2.0/MIT). Retrieval, indexing,
  temporal versioning.
- `ee/` — commercial governance layer. Pre-retrieval ACL/RBAC filtering and
  license gating.

## Guarantees and non-guarantees

- The `ee/` ACL filter is fail-closed: a principal with no grant sees zero
  chunks, including metadata-only results.
- The OSS core does not enforce authorization. Deployments that serve
  multiple principals MUST run the `ee/` filter or an equivalent boundary.
- Benchmark fixtures and tests use synthetic content only. Never commit real
  documents, keys, or PII.
- `SORVEX_LICENSE_KEY` is read from the environment, never logged, and never
  persisted.
