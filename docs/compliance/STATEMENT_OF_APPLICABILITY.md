# Statement of Applicability — graphrag-rt

ISO/IEC 27001:2022 Annex A — 93 controls.
Scope: **Option A (platform)** per `ISMS_SCOPE.md`. Organization: single
founder; product is an embeddable OSS library + `ee/` governance layer,
distributed via PyPI. Operator-side state is two files the product writes
but the operator's infrastructure hosts.

Statuses: ✅ implemented (cited artifact) · ◐ partial · ○ not implemented ·
N/A excluded with justification. A ✅ cites a file, workflow, or test an
auditor can open; it never cites intent.

Legend for control types: P = preventive, D = detective, C = corrective.

## A.5 Organizational controls (37)

| Control | Title | Status | Evidence / Justification |
|---|---|---|---|
| A.5.1 | Policies for information security | ◐ | `docs/compliance/POLICIES.md` exists but is **DRAFT, unsigned** — paperwork is intent, not operating evidence |
| A.5.2 | Information security roles and responsibilities | ◐ | Roles implicit (single maintainer); documented in ISMS_SCOPE but unreviewed |
| A.5.3 | Segregation of duties | ○ | Single-member org — cannot be implemented honestly; noted as residual risk R-09 |
| A.5.4 | Management responsibilities | ◐ | Founder owns all changes via PR-numbered commits (`docs/PR_REVIEW_LOG.md`) |
| A.5.5 | Contact with authorities | ○ | No documented contacts; low relevance at current size |
| A.5.6 | Contact with special interest groups | ◐ | GitHub Discussions + issue tracker as community channel |
| A.5.7 | Threat intelligence | ◐ | `docs/THREAT_MODEL.md` maintained; Dependabot added (`.github/dependabot.yml`) |
| A.5.8 | Information security in project management | ✅ | `AGENTS.md` engineering standards + CI gates enforced on every PR (`.github/workflows/ci.yml`) |
| A.5.9 | Inventory of information and other associated assets | ✅ | Asset inventory in `docs/compliance/ISMS_SCOPE.md` |
| A.5.10 | Acceptable use of information and other associated assets | ◐ | DRAFT acceptable-use policy in `POLICIES.md`, unsigned |
| A.5.11 | Return of assets | N/A | No employees or contractors; sole maintainer |
| A.5.12 | Classification of information | ✅ | Classification scheme in `ISMS_SCOPE.md` asset table; state files classified Internal |
| A.5.13 | Labelling of information | ◐ | `.gitignore` excludes `audit.jsonl`/`index.snapshot.json`; no broader labelling convention |
| A.5.14 | Information transfer | ◐ | State files plaintext JSON — transfer security is deployment-side (`docs/DEPLOYMENT.md`); no transfer policy signed |
| A.5.15 | Access control | ✅ | `ee/acl.py` fail-closed ACL read view (`AclIndex`); `tests/test_ee_acl.py` incl. adversarial case |
| A.5.16 | Identity management | ✅ | Principal/role model in `ee/acl.py` (`AclStore` grants, roles, role_grants) |
| A.5.17 | Authentication information | ✅ | `ee/license_check.py` — env-only `SORVEX_LICENSE_KEY`, never logged or persisted |
| A.5.18 | Access rights | ✅ | `grant`/`revoke`/`assign`/`unassign`/`grant_role`/`revoke_role` + `remove_principal`; all emit `acl.*` journal events |
| A.5.19 | Information security in supplier relationships | ◐ | Runtime deps: pydantic only; PyPI/GitHub platform terms govern — no contract review process |
| A.5.20 | Addressing information security within supplier agreements | ○ | No supplier agreements exist to annotate |
| A.5.21 | Managing information security in the ICT supply chain | ◐ | Single runtime dependency; Dependabot; OIDC trusted publishing (no stored PyPI creds) — `.github/workflows/release.yml` |
| A.5.22 | Monitoring, review and change management of supplier services | ○ | No supplier service review process |
| A.5.23 | Information security for use of cloud services | ◐ | GitHub + PyPI only; no customer data held on either |
| A.5.24 | Information security incident management planning and preparation | ◐ | `SECURITY.md` reporting channel; `docs/OPERATIONS.md` incident notes; no formal IR plan |
| A.5.25 | Assessment and decision on information security events | ○ | No triage/decision process defined |
| A.5.26 | Response to information security incidents | ◐ | `docs/OPERATIONS.md` incident notes (broken chain, dark source, tampered snapshot) |
| A.5.27 | Learning from information security incidents | ○ | No post-incident review process; no incidents to date |
| A.5.28 | Collection of evidence | ✅ | Hash-chained audit journal (`src/graphrag_rt/audit.py`); `audit-verify` CLI |
| A.5.29 | Information security during disruption | ◐ | Fail-closed by design (missing key → deny-all; corrupted state → refuse to load); no continuity plan |
| A.5.30 | ICT readiness for business continuity | ◐ | Atomic writes + snapshot restore + journal replay; no RTO/RPO targets |
| A.5.31 | Legal, statutory, regulatory and contractual requirements | ◐ | Dual license MIT/Apache-2.0; no register of statutory obligations |
| A.5.32 | Intellectual property rights | ✅ | `LICENSE` (MIT/Apache-2.0 dual); copyright attribution in headers where applicable |
| A.5.33 | Protection of records | ✅ | Audit journal tamper-evidence; snapshot checksums; atomic writes |
| A.5.34 | Privacy and protection of PII | ◐ | Erasure path forget→compact (`src/graphrag_rt/ingest.py`, `index.py`); synthetic test fixtures only; no privacy policy needed yet — no PII collected by the project itself |
| A.5.35 | Independent review of information security | ○ | None conducted — listed as external gap |
| A.5.36 | Compliance with policies, rules and standards for information security | ◐ | CI enforces technical gates; policies unsigned so no compliance loop exists |
| A.5.37 | Documented operating procedures | ✅ | `CONTRIBUTING.md`, `docs/OPERATIONS.md`, `docs/DEPLOYMENT.md` |

**A.5 totals:** ✅ 11 · ◐ 18 · ○ 7 · N/A 1

## A.6 People controls (8)

| Control | Title | Status | Evidence / Justification |
|---|---|---|---|
| A.6.1 | Screening | N/A | No employees or contractors |
| A.6.2 | Terms and conditions of employment | N/A | No employees |
| A.6.3 | Information security awareness, education and training | N/A | Sole maintainer; embedded in engineering standards |
| A.6.4 | Disciplinary process | N/A | No employees |
| A.6.5 | Responsibilities after termination or change of employment | N/A | No employees |
| A.6.6 | Confidentiality or non-disclosure agreements | N/A | No third parties with access to non-public assets |
| A.6.7 | Remote working | N/A | Sole maintainer works remote by definition; no policy population |
| A.6.8 | Information security event reporting | ◐ | `SECURITY.md` reporting channel for external reporters |

**A.6 totals:** ✅ 0 · ◐ 1 · ○ 0 · N/A 7

## A.7 Physical controls (14)

| Control | Title | Status | Evidence / Justification |
|---|---|---|---|
| A.7.1 | Physical security perimeters | N/A | No premises; fully remote, no office |
| A.7.2 | Physical entry | N/A | No premises |
| A.7.3 | Protecting offices, rooms and facilities | N/A | No premises |
| A.7.4 | Physical security monitoring | N/A | No premises |
| A.7.5 | Protecting against physical and environmental threats | N/A | No premises; infra is GitHub/PyPI hosted |
| A.7.6 | Working in secure areas | N/A | No secure areas |
| A.7.7 | Clear desk and clear screen | ◐ | Applies to maintainer endpoint; no written policy |
| A.7.8 | Equipment siting and protection | ◐ | Personal endpoint device only; standard personal-device hygiene, undocumented |
| A.7.9 | Security of assets off-premises | ◐ | Maintainer laptop is the only off-premises asset; undocumented |
| A.7.10 | Storage media | ◐ | State files are plaintext on operator filesystem — documented in DEPLOYMENT.md; media lifecycle is operator-side |
| A.7.11 | Supporting utilities | N/A | No facilities |
| A.7.12 | Cabling security | N/A | No facilities |
| A.7.13 | Equipment maintenance | N/A | No maintained equipment beyond personal endpoint |
| A.7.14 | Secure disposal or re-use of equipment | ◐ | DRAFT policy (wipe before disposal) in POLICIES.md |

**A.7 totals:** ✅ 0 · ◐ 5 · ○ 0 · N/A 9

## A.8 Technological controls (34)

| Control | Title | Status | Evidence / Justification |
|---|---|---|---|
| A.8.1 | User endpoint devices | ◐ | Personal endpoint; no MDM — noted as external gap |
| A.8.2 | Privileged access rights | ✅ | All ACL mutations journaled (`acl.grant`/`revoke`/`assign`/`unassign`/`role_grant`/`role_revoke`/`offboard`); CI secrets via OIDC env |
| A.8.3 | Information access restriction | ✅ | `AclIndex` filters before scoring — unauthorized docs never reach the ranking stage |
| A.8.4 | Access to source code | ✅ | Public repo is the product; write access restricted to maintainer; all changes via PR-numbered commits |
| A.8.5 | Secure authentication | ◐ | GitHub + PyPI auth via maintainer accounts w/ 2FA (platform-enforced); product secrets env-only |
| A.8.6 | Capacity management | ✅ | Seeded benchmark gate in CI (`benchmarks/gate.py`) — recall and reindex-latency thresholds enforced |
| A.8.7 | Protection against malware | ◐ | Endpoint AV is platform-level; CI runs full suite; no dedicated anti-malware scan step |
| A.8.8 | Management of technical vulnerabilities | ◐ | Dependabot enabled (pip + github-actions); no SLA on remediation |
| A.8.9 | Configuration management | ✅ | Single `pyproject.toml`; state-file paths explicit CLI args; `.gitignore` for state |
| A.8.10 | Information deletion | ✅ | `forget` tombstones + `compact` destroys; `remove_principal` offboards ACL state; all journaled |
| A.8.11 | Data masking | N/A | No production PII processed by the project itself; synthetic fixtures |
| A.8.12 | Data leakage prevention | ◐ | Secrets never logged (license check is prefix/length only); no DLP tooling |
| A.8.13 | Information backup | ◐ | OPERATIONS.md documents the two-file backup rule; execution is operator-side |
| A.8.14 | Redundancy of information processing facilities | N/A | Embeddable library — redundancy is deployment-side |
| A.8.15 | Logging | ✅ | Every mutation + query journaled: ingest, forget, compact, sync, query, `acl.*`; chain-verified on load |
| A.8.16 | Monitoring activities | ◐ | `audit-verify`, `stats`, `verify` CLI for on-demand checks; no alerting (library has no runtime to alert from) |
| A.8.17 | Clock synchronization | ◐ | Journal timestamps from caller `at` param / `time.time()`; host clock integrity is deployment-side |
| A.8.18 | Use of privileged utility programs | ✅ | `audit-verify`/`verify`/`stats` are read-only; destructive ops (`compact`) explicit + journaled |
| A.8.19 | Installation of software on operational systems | ◐ | PyPI-only distribution; installs unpinned by integrators |
| A.8.20 | Network security | ✅ | Product opens no sockets; `ArchiveSource` reads local files; connectors are file/dir interfaces |
| A.8.21 | Security of network services | N/A | No network services exist in the product |
| A.8.22 | Segregation of networks | N/A | No networks |
| A.8.23 | Web filtering | N/A | Product makes no outbound requests |
| A.8.24 | Use of cryptography | ✅ | SHA-256 for snapshot checksums + journal hash chain (`audit.py`, `index.py`); encryption at rest explicitly deployment-side |
| A.8.25 | Secure development life cycle | ✅ | CI gates: ruff + mypy strict + pytest + benchmark gate + open-core invariant (`.github/workflows/ci.yml`) |
| A.8.26 | Application security requirements | ✅ | `AGENTS.md` invariants; `docs/THREAT_MODEL.md`; fail-closed ACL requirement tested |
| A.8.27 | Secure system architecture and engineering principles | ✅ | `docs/adr/` decision records; open-core boundary; trust boundaries in THREAT_MODEL |
| A.8.28 | Secure coding | ✅ | `mypy --strict`, `ruff`, Pydantic v2 validation; no `eval`/`exec`; secrets never persisted |
| A.8.29 | Security testing in development and acceptance | ✅ | Adversarial ACL test, journal-tamper test, checksum-failure test, ee-less invariant in CI |
| A.8.30 | Outsourced development | N/A | No outsourced development |
| A.8.31 | Separation of development, test and production environments | ✅ | Dev = working tree; prod = PyPI release via tag; no shared state |
| A.8.32 | Change management | ✅ | PR-numbered commits + `docs/PR_REVIEW_LOG.md` + CI gate on every push |
| A.8.33 | Test information | ✅ | All fixtures synthetic (`tests/`, `evals/`, `benchmarks/` seed-generated corpora) |
| A.8.34 | Protection of information systems during audit testing | ◐ | `verify`/`audit-verify`/`stats` are read-only by construction; no separate audit environment |

**A.8 totals:** ✅ 18 · ◐ 10 · ○ 0 · N/A 6

## Summary

| Domain | ✅ | ◐ | ○ | N/A | Total |
|---|---|---|---|---|---|
| A.5 Organizational | 11 | 18 | 7 | 1 | 37 |
| A.6 People | 0 | 1 | 0 | 7 | 8 |
| A.7 Physical | 0 | 5 | 0 | 9 | 14 |
| A.8 Technological | 18 | 10 | 0 | 6 | 34 |
| **Total** | **29** | **34** | **7** | **23** | **93** |

Every ✅ cites a verifiable artifact. The 7 ○ are organizational-process
controls impossible for a one-member organization or not yet performed
(segregation of duties, supplier reviews, incident triage/learning,
independent review) — listed in GAP_ANALYSIS §External gaps. The 23 N/A
are people/physical/network controls with no applicable object at
platform scope.
