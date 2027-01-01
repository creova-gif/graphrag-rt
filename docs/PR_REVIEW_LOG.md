# PR / Change Review Log

Solo-maintainer repo: changes land as PR-numbered commits directly on
`main` (no branch protection requiring review). Each entry records the
verification evidence in place of a GitHub PR + approval.

| Change | Commit | Scope | Verification | Status |
|---|---|---|---|---|
| PR-28 | 012bb59 | 0.2.0 release cut, CI artifact gate | local gates + `uv build` | merged |
| PR-29 | 7aab7a9 | release.yml trusted publishing | workflow reviewed; publish verified on v0.2.0 | merged |
| PR-30 | c6a5f93 | PROJECT_SPEC / MOAT.md sync | docs-only | merged |
| PR-31 | 6f8adc6 | drop zero-evidence retrieval hits | 126 tests, gate baseline regenerated, CLI smoke | merged |
| PR-32 | fcb5a18 | moats M2 → M3 | hosted CI green (run 52296293051) | merged |
| PR-33 | e83adc3 | README badges + numbers | docs-only | merged |
| PR-34 | fb189ad | publish readiness — tracker, issue templates | docs-only | merged |
| PR-35 | 8ebd0fe | 0.2.1 release cut | trusted publishing verified live on PyPI | merged |
| PR-36 | 96a86e7 | tracker — 0.2.1 install-verified | `pip install` + CLI smoke from PyPI | merged |
| PR-37 | 17ce655 | design partner program — M4 pipeline | Discussions seeded, outreach drafts | merged |
| PR-38 | 839f393 | brand kit applied — logo assets, OG card, BRAND.md, naming law | docs-only | merged |
| PR-39 | f68c7fb | ISO 27001 readiness — compliance suite, ACL audit events + offboarding + persistence, OPERATIONS/DEPLOYMENT runbooks, Dependabot | ruff, mypy, 132 tests, benchmark gate, ee-less invariant; hosted CI green | merged |
| PR-40 | 9378ba7 | branded CLI welcome (lattice mark, TTY color, --json banner), 0.2.2 release cut | 134 tests, gate ok, hosted CI green | merged |
| PR-41 | a0982b2 | Python floor >=3.12 → >=3.11, CI matrix, 0.2.3 | 134 tests on real 3.11.7 + gate ok; matrix CI green | merged |
| PR-42 | 5ea49ce | actions/setup-python v7 (dependabot intent) | matrix CI green | merged |
| PR-43 | 6a00493 | GRAPHRAG_INDEX/JOURNAL env fallbacks for state paths | 136 tests, arg>env>default covered | merged |
| PR-44 | 2068d86 | design-partner P0s — OpenAI-compatible embedder + --embedder flag, JsonlSource connector, acl CLI + query --principal, CONNECTORS.md, examples/, dim-mismatch guard | 148 tests, ruff, mypy strict, gate ok, ee-less invariant | merged |
| PR-45 | 0d59891 | release 0.2.4 — PR-44 batch to PyPI | 148 tests, matrix CI green | merged |
