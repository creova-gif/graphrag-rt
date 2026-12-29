# ISMS Scope Statement — graphrag-rt

Status: **DRAFT for internal readiness** — not yet asserted to any
certification body. Owner: founder (single-member organization).

## The two scope options

### Option A — Platform scope (recommended)

In scope:
- The `graphrag-rt` codebase (OSS core + `ee/` governance layer)
- The GitHub repository `creova-gif/graphrag-rt` (issues, PRs, Discussions, Actions, release workflow)
- The PyPI release pipeline (`graphrag-rt` package, OIDC trusted publishing)
- The two operator-side state artifacts the product governs:
  index snapshot and audit journal
- Founder development environment and GitHub organization

Out of scope:
- Operator/integrator infrastructure (filesystems, networks, secrets
  stores) — the product is an embeddable library, not a hosted service
- Document sources supplied by integrators via `DocumentSource`
- Any downstream application embedding graphrag-rt

### Option B — Organization scope

Everything in Option A, plus the creova business entity: any future
employees, contractors, commercial contracts, financial systems.

## Recommendation: **Option A**

Rationale:
1. The certifiable "system" here is the software supply chain — code →
   review → CI → artifact. That is where every technical control lives
   and where evidence accrues automatically (CI logs, signed releases,
   audit journal design).
2. The organization is one person. Most Annex A.6 (people) and A.7
   (physical) controls are N/A at Option A scope; at Option B they
   become obligations without real risk reduction.
3. Certification of a platform scope is a recognized pattern for
   product vendors; if/when a hosted control plane or design-partner
   onboarding adds personnel and customer data, expand to Option B.

Re-scope trigger: first employee/contractor, first hosted service
holding customer data, or first design-partner pilot that grants access
to operator environments — whichever comes first.

## Information asset inventory (scope A)

| Asset | Location | Classification | Owner |
|---|---|---|---|
| Source code | GitHub repo (public) | Public | founder |
| `ee/` governance code | GitHub repo (public, license-gated) | Public | founder |
| CI/release credentials | GitHub OIDC → PyPI (no stored secrets) | Confidential | founder |
| `SORVEX_LICENSE_KEY` values (partner-issued) | env vars / partner secret stores | Confidential | founder + partner |
| Audit journal (`audit.jsonl`) | operator filesystem | Internal — tamper-evident | operator |
| Index snapshot | operator filesystem | Internal — checksummed | operator |
| Issue/PR/Discussion content | GitHub (public) | Public | founder |
| PyPI artifacts | PyPI (public) | Public | founder |
