# Product Completion Tracker — graphrag-rt

Product: real-time incremental graph-vector RAG engine (Python library + CLI).
Repo: `creova-gif/graphrag-rt` · License: MIT core + `ee/` enterprise boundary.

## Release gates

| Gate | Status | Evidence |
|---|---|---|
| Product functionality | PASS | Full CLI surface verified: sync/add/query/diff/forget/compact/history/docs/stats/audit-verify/verify |
| Architecture | PASS | `docs/adr/` (14 ADRs), `docs/PLAN.md`, `PROJECT_SPEC.md`; open-core boundary enforced in CI |
| Backend / engine | PASS | 126 tests; ingest→index→retrieve→audit verified end-to-end from PyPI install |
| Frontend / UX surface | PASS (N/A) | No UI; the CLI is the interface — verified end-to-end incl. `--json` for agent consumers |
| Brand / design system | Applied | Paper kit landed in repo: lattice-mark SVGs (light/dark/mono), 1200×630 OG card, `docs/BRAND.md` laws; README header rebranded. GitHub social-preview upload is the one manual step left (web-only setting) |
| Marketing | PARTIAL | README + PyPI page are the public surface; no standalone marketing site (library) |
| Security | PASS | `docs/THREAT_MODEL.md`, `SECURITY.md`, tamper-evident journal, fail-closed ACLs (all mutations audited, offboarding via `remove_principal`, ACL persistence), integrity-checked state |
| ISO 27001 readiness | In progress | `docs/compliance/` suite (gap analysis, SoA — 93 controls scored against artifacts, scope, risk register, draft policies, evidence index) + `docs/OPERATIONS.md`/`docs/DEPLOYMENT.md`. External gaps honest: no internal audit, mgmt review, signed policies, or operating-record history yet |
| Quality | PASS | ruff, mypy --strict, pytest 126, benchmark gate, open-core invariant — all in hosted CI |
| Performance | PASS | `benchmarks/gate.py` — reindex p95 <100ms moat bar, ~0.5ms actual |
| Accessibility | N/A | CLI product |
| Repository | PASS | README, CONTRIBUTING, SECURITY, CHANGELOG, LICENSE, PR template, CI + release workflows |
| GitHub | PASS | Repo live; all work PR-numbered commits on main; see `docs/PR_REVIEW_LOG.md` |
| Deployment | PASS | `graphrag-rt 0.2.0` + `0.2.1` live on PyPI via trusted publishing; both install-verified from clean env |
| Early traction | IN PROGRESS | Pilot program defined (`docs/DESIGN_PARTNERS.md`), Discussions enabled + seeded, outreach drafts in `docs/outreach/`. Readiness-audit P0s landed (PR-44): `--embedder openai` semantic retrieval, `JsonlSource` SaaS-export path, `acl` CLI + `query --principal`, `examples/` walkthroughs |

## Moats (docs/strategy/moat_register.yaml)

All five registered moats at **M3** (verified in hosted CI):
incremental indexing, hybrid RRF retrieval, pre-retrieval ACLs,
tamper-evident audit journal, channel-ablation advantage.

## Completed since 0.2.0

- PR-31: retrieval no longer pads top_k with zero-evidence chunks;
  hybrid recall 0.90 → 0.95.
- PR-32: moat register advanced M2 → M3 on hosted-CI evidence.
- PR-33: README CI/PyPI badges, corrected benchmark numbers.
- PyPI trusted publishing configured; `v0.2.0` published and
  install-verified.
- PR-34: PyPI install docs, completion tracker, PR log, issue templates.
- PR-35: `v0.2.1` published — retrieval evidence fix live on PyPI;
  install-verified (`graphrag-rt==0.2.1` → unsupported queries return
  no hits).

## Outstanding items / external blockers

- **M4 moat validation** — pipeline opened: `docs/DESIGN_PARTNERS.md`
  defines the pilot + evidence bar; Discussion #1 seeded; outreach
  drafts ready. Needs actual partner replies (external).
- **Standalone marketing site** — not planned; README + PyPI is the
  surface for a library product. Revisit if packaging for non-Python users.
- **Feedback channel** — GitHub Discussions enabled for pilots;
  issues for bugs.
- **Issue templates** — present (bug + feature).

## Verification commands

```bash
ruff check src tests benchmarks ee
mypy src benchmarks ee
pytest -q                          # 126 passed
PYTHONPATH=src python -m benchmarks.gate
mv ee /tmp/x && pytest tests; mv /tmp/x ee   # open-core invariant
python -m build --sdist --wheel
```
