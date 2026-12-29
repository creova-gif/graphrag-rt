# Evidence Index — auditor request → artifact

Every entry resolves to a file, command, or live check an auditor can
run. Commands assume a synced index `IDX` + journal `JRN`.

| Auditor request | Artifact / command |
|---|---|
| ISMS scope & asset inventory | `docs/compliance/ISMS_SCOPE.md` |
| Applicable controls & justifications | `docs/compliance/STATEMENT_OF_APPLICABILITY.md` |
| Risk register & method | `docs/compliance/RISK_REGISTER.md` + POLICIES §10 |
| Threat model | `docs/THREAT_MODEL.md` |
| Security reporting channel | `SECURITY.md` |
| Access control implementation | `ee/acl.py` (`AclStore`, `AclIndex` fail-closed) |
| Access control tests incl. adversarial | `tests/test_ee_acl.py` |
| Audit log implementation | `src/graphrag_rt/audit.py` (hash-chained JSONL) |
| Audit log verification | `graphrag-rt --index IDX --journal JRN audit-verify` |
| Tamper detection on storage | `graphrag-rt verify` (SHA-256 checksum on snapshot) |
| Privileged-operation logging | `acl.grant`/`revoke`/`assign`/`unassign`/`role_grant`/`role_revoke`/`offboard` events in `ee/acl.py` + tests |
| Offboarding / deletion path | `AclStore.remove_principal`; `forget` + `compact` in `src/graphrag_rt/ingest.py`, `index.py` |
| Erasure (right to be forgotten) | forget→compact runbook in `docs/OPERATIONS.md` |
| Secrets handling | `ee/license_check.py` (env-only, never logged) |
| Data at rest integrity | atomic writes + checksum in `cli.py`, `index.py` |
| Secure SDLC | `.github/workflows/ci.yml` (ruff, mypy strict, pytest, benchmark gate, open-core invariant, build) |
| Change management | `docs/PR_REVIEW_LOG.md`, PR-numbered commits, `git log` |
| Release integrity | `.github/workflows/release.yml` — OIDC trusted publishing, no stored creds |
| Dependency management | `pyproject.toml` (single runtime dep), `.github/dependabot.yml` |
| Performance/capacity evidence | `benchmarks/results.json`, `evals/results.json`, `benchmarks/gate.py` |
| Backup/restore procedure | `docs/OPERATIONS.md` |
| Deployment boundary | `docs/DEPLOYMENT.md` |
| Engineering standards | `AGENTS.md`, `CONTRIBUTING.md` |
| Architecture decisions | `docs/adr/` |
| License/IP | `LICENSE`, `pyproject.toml` classifiers |
| Policy set | `docs/compliance/POLICIES.md` (**DRAFT** — cite as intent only) |
| Gap analysis (clauses 4–10) | `docs/compliance/GAP_ANALYSIS.md` |

## Not yet available (honest gaps)

- Signed policies — pending founder signature
- Internal audit report, management review minutes, corrective-action log
- Any operating records (risk reviews, incident logs) — first cycle not yet run
- Certification-body stage-1/stage-2 reports
