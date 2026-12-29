# Risk Register — graphrag-rt

Seeded from `docs/THREAT_MODEL.md`. Scale 1–5 for Likelihood (L) and
Impact (I); Score = L×I. Treatment: accept / mitigate / transfer / avoid.
Reviewed: at each release and after any incident (no reviews yet —
register created this cycle; accrual is an external gap).

| ID | Risk | T(MAP ref) | L | I | Score | Treatment | Control / Evidence | Residual |
|---|---|---|---|---|---|---|---|---|
| R-01 | Denied user retrieves restricted doc (confidentiality breach) | MAP-01 | 2 | 5 | 10 | Mitigate | `ee/acl.py` fail-closed `AclIndex`, adversarial tests `tests/test_ee_acl.py` | Low |
| R-02 | ACL config drift / stale grants leak access after offboarding | MAP-01 | 3 | 4 | 12 | Mitigate | `remove_principal` + `acl.offboard` event; grant/revoke audited (this PR) | Low–Med |
| R-03 | Audit journal tampered to hide actions | MAP-02 | 2 | 4 | 8 | Mitigate | Hash-chained JSONL + `audit-verify`; chain checked on load | Low |
| R-04 | Snapshot tampered / rolled back | MAP-03 | 2 | 4 | 8 | Mitigate | SHA-256 checksum verified on load; atomic writes | Low |
| R-05 | Poisoned corpus silently steers answers | MAP-01/02 | 3 | 3 | 9 | Accept | Source trust is integrator-side; sync provenance + as-of queries aid forensics | Med |
| R-06 | `forget` without `compact` leaves tombstoned data recoverable (incomplete erasure) | — | 3 | 3 | 9 | Mitigate | Erasure path = forget→compact, documented in OPERATIONS.md; compact is destructive & journaled | Low |
| R-07 | License key leaked via logs/config | — | 1 | 4 | 4 | Mitigate | env-only, `startswith`/`len` check only, never logged or persisted (`ee/license_check.py`) | Low |
| R-08 | Supply-chain compromise via dependency or CI | MAP-03 | 2 | 5 | 10 | Mitigate | Single runtime dep (`pydantic`), Dependabot, OIDC trusted publishing (no stored PyPI creds), CI from fixed workflow | Low–Med |
| R-09 | Solo-maintainer continuity (bus factor): repo/package stranded | — | 2 | 4 | 8 | Accept | Public code + reproducible release workflow; no succession plan exists | Med |
| R-10 | Operator misconfigures state-file storage (world-readable, no backup) | — | 3 | 3 | 9 | Mitigate | DEPLOYMENT.md/OPERATIONS.md document backup + verification duties | Low–Med |
| R-11 | Connector delete-propagation abused to wipe index | — | 1 | 4 | 4 | Mitigate | Fail-safe: dark source never deletes; sync is journaled | Low |
| R-12 | Compliance docs claim more than shipped (audit failure by overclaiming) | — | 2 | 4 | 8 | Mitigate | SoA statuses cite artifacts only; draft policies marked DRAFT | Low |

## Method notes

- L and I are qualitative (1–5) per the matrix in POLICIES.md §Risk
  management; scores ≥12 escalate to founder review, ≥16 require a
  treatment plan with dates.
- "Residual" is judgmental until the first internal audit (external gap
  #1) produces evidence.
