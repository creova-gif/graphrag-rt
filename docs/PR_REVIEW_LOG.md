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
