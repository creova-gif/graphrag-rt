# ISO 27001:2022 Gap Analysis — graphrag-rt

Method: each clause scored against artifacts in the repo, not intent.
Companion: `STATEMENT_OF_APPLICABILITY.md` (control-level detail).

## Clauses 4–10

| Clause | Requirement | Status | Evidence / Gap |
|---|---|---|---|
| 4 Context | Org context, interested parties, ISMS scope | ◐ | `ISMS_SCOPE.md` defines scope + assets; no documented interested-party analysis beyond threat model |
| 5 Leadership | Commitment, policy, roles | ◐ | Founder = all roles; policies DRAFT unsigned — leadership commitment exists in practice (CI gates, PR log) but not formally asserted |
| 6 Planning | Risk process, objectives | ◐ | `RISK_REGISTER.md` + method exist; no security objectives with measurable targets yet |
| 7 Support | Resources, competence, awareness, comms, documented info | ◐ | Documented info well-controlled (docs tree, ADRs); competence = sole founder; no awareness program (N/A single member) |
| 8 Operation | Risk treatment, control operation | ◐ | Controls implemented per SoA; no treatment-plan tracking artifact (register has treatments, no dates/owners) |
| 9 Performance evaluation | Monitoring, internal audit, mgmt review | ○ | **No internal audit, no management review, no measurement program** — biggest clause gap |
| 10 Improvement | Nonconformity, corrective action, continual improvement | ○ | No corrective-action log or improvement loop beyond PR log |

## Annex A summary (from SoA)

| Domain | ✅ | ◐ | ○ | N/A | Total |
|---|---|---|---|---|---|
| A.5 Organizational | 11 | 18 | 7 | 1 | 37 |
| A.6 People | 0 | 1 | 0 | 7 | 8 |
| A.7 Physical | 0 | 5 | 0 | 9 | 14 |
| A.8 Technological | 18 | 10 | 0 | 6 | 34 |
| **Total** | **29** | **34** | **7** | **23** | **93** |

## Gap report — three buckets

### (a) Code gaps — FIXED this cycle

| Gap | Fix | Evidence |
|---|---|---|
| ACL mutations emitted zero audit events — most privileged ops unlogged | All `AclStore` mutations now journal `acl.*` events | `ee/acl.py`, `tests/test_ee_acl.py` |
| No principal offboarding — could not strip a principal's grants+roles wholesale | `remove_principal` + `acl.offboard` event | `ee/acl.py` |
| No ACL persistence — restart silently dropped grants | `AclStore.to_dict`/`from_dict` | `ee/acl.py` |
| THREAT_MODEL cited wrong test path | Path corrected to `tests/test_ee_acl.py` | `docs/THREAT_MODEL.md` |

### (b) Config/runbook gaps — FIXED this cycle

- `docs/OPERATIONS.md` — state files, backup rule, verification, retention/erasure, secrets, incidents
- `docs/DEPLOYMENT.md` — distribution, environments, config surface, release/rollback, failure modes
- `.github/dependabot.yml` — pip + github-actions weekly
- `docs/compliance/` — this suite

### (c) External/process gaps — NOT fixable in code, listed honestly

1. **Internal audit** — none conducted; needs an auditor (internal or
   contracted) and a report artifact.
2. **Management review** — no minutes; requires a scheduled review with
   recorded outputs.
3. **Policy adoption** — `POLICIES.md` is DRAFT; needs founder signature
   before it counts as anything but intent.
4. **Operating-record accrual** — risk reviews, incident logs,
   corrective actions: the mechanisms exist, zero cycles have run. Time
   is the only fix; no shortcut exists and none should be claimed.
5. **Certification body engagement** — stage 1/2 audit not engaged.
6. **Segregation of duties (A.5.3)** — structurally impossible in a
   single-member org; residual risk R-09 accepted until first hire.
7. **Endpoint management (A.8.1)** — maintainer device unmanaged; needs
   device policy + attestation when team grows.
8. **Supplier review (A.5.22)** — no periodic review of GitHub/PyPI
   platform risk.

## Readiness verdict

**Not certification-ready.** The *technical* control layer (A.8) is in
strong shape — 18 of 28 applicable controls fully implemented with
verifiable artifacts. The *process* layer (clause 9/10, parts of A.5)
has zero operating history. Realistic next milestone: sign policies,
run one internal audit + management review, accrue 1–2 quarters of
records, then engage a certification body.
