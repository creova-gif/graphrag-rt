# Information Security Policies — graphrag-rt

> **STATUS: ALL POLICIES BELOW ARE DRAFT — unsigned, unadopted, and
> produce NO operating evidence.** Under the readiness rules, unsigned
> policy paperwork is intent, not implementation. Every control in the
> SoA that depends on these policies is therefore marked ◐ at best until
> the founder signs (§Adoption below) and records start accruing.

Owner: founder. Applies to: platform scope per `ISMS_SCOPE.md`.

## 1. Information Security Policy (top-level)

We protect the confidentiality, integrity, and availability of the
graphrag-rt codebase, release pipeline, and operator state formats by
designing fail-closed, journaling every mutation, and keeping the
dependency surface minimal. All contributors (currently the founder) must
follow `AGENTS.md` and this policy set. Violations of invariants
(ee-boundary, benchmark honesty, no secrets in logs) are release blockers.

## 2. Access Control Policy (A.5.15–A.5.18, A.8.2–A.8.5)

- All document-level access decisions pass through `AclIndex` (deny by
  default; no grant → no read).
- Grant, revoke, role assignment, and offboarding are privileged
  operations and MUST emit journal events.
- Every principal's access MUST be revocable wholesale
  (`remove_principal`).
- `SORVEX_LICENSE_KEY` and any future credentials are environment-only;
  never committed, logged, or persisted.
- Maintainer access to GitHub/PyPI requires MFA.

## 3. Cryptography Policy (A.8.24)

- SHA-256 is the sole product primitive, used for snapshot integrity and
  the journal hash chain.
- Confidentiality encryption (at rest/in transit) is a deployment-side
  responsibility; the policy requirement is that operators place state
  files on encrypted, access-controlled storage.

## 4. Asset Management & Classification (A.5.9–A.5.13)

- Asset classes: Public (code, docs), Internal (operator state files),
  Confidential (secrets).
- State files MUST be treated as Internal: `.gitignore`d, backed up
  together (index + journal as one unit), and verified before use.

## 5. Operational Security (A.8.9, A.8.13, A.8.15–A.8.19)

- All state mutations are journaled; the journal is hash-chained and
  verified on load and on demand (`audit-verify`).
- Writes are atomic; `compact` is the only destructive operation and is
  journaled.
- Operators MUST run `verify` + `audit-verify` after any restore.
- Backups: snapshot + journal together, on the operator's schedule.

## 6. Supplier & Cloud Policy (A.5.19–A.5.23)

- Runtime dependencies are kept minimal (currently: pydantic).
- New dependencies require justification and a Dependabot-monitored
  pin; CI and release automation run only from this repo's workflows.
- Releases publish via OIDC trusted publishing — no stored credentials.

## 7. Incident Management (A.5.24–A.5.28)

- Report channel: `SECURITY.md`.
- A broken journal chain or failed checksum is treated as a security
  event: stop writes, preserve artifacts, investigate against backup.
- DRAFT: post-incident reviews are written back to the risk register.

## 8. Business Continuity (A.5.29–A.5.30)

- Design target: fail closed, never silently. Corrupted state refuses to
  load; missing license denies all.
- DRAFT targets: state restorable from last backup + journal; no formal
  RTO/RPO until first design partner.

## 9. Compliance (A.5.31–A.5.37)

- Licensing: MIT/Apache-2.0 dual; `ee/` commercially licensed.
- Erasure: `forget` + `compact` is the supported deletion path;
  `remove_principal` is the ACL offboarding path.
- Records (journal, PR log, release history) are retained indefinitely
  in public VCS history + operator journals.

## 10. Risk management method (referenced by RISK_REGISTER)

- Likelihood 1–5 × Impact 1–5; ≥12 escalates; ≥16 needs dated treatment.
- Review cadence: each release + post-incident.

## Adoption

Signature block (pending): `__________________ founder — date`
Until signed: all policies DRAFT; SoA statuses unchanged.
