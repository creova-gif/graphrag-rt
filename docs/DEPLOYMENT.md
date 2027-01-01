# Deployment — graphrag-rt

## Distribution

`pip install graphrag-rt` (PyPI, semver tags `v*`, trusted publishing via
OIDC — no stored PyPI credentials). Entry point: `graphrag-rt` CLI;
library: `import graphrag_rt`, `ee.acl` for the governance layer.

## Environments

- **Production**: install the pinned version from PyPI. Keep `--index` and
  `--journal` on persistent, backed-up storage — they ARE the database.
- **Dev**: `pip install -e .`, see CONTRIBUTING.md.
- **CI**: GitHub Actions, `.github/workflows/ci.yml` (ruff, mypy strict,
  pytest, benchmark gate, open-core invariant, sdist/wheel build).

## Configuration surface

| Setting | Where | Notes |
|---|---|---|
| `--index` / `--journal` | CLI args | paths to state files; override `GRAPHRAG_INDEX` / `GRAPHRAG_JOURNAL` env vars, which override cwd-relative defaults |
| `SORVEX_LICENSE_KEY` | env | gates `ee/`; unset = OSS core only (deny-all ACL) |
| `GRAPHRAG_EMBEDDER` | env | `hash` (default, offline) or `openai` (semantic) — same effect as `--embedder` |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | env | required/base URL for `--embedder openai`; compatible endpoints (Ollama, vLLM) work via `OPENAI_BASE_URL` |
| `GRAPHRAG_EMBED_MODEL` / `GRAPHRAG_EMBED_DIM` | env | embedder model/dim (defaults `text-embedding-3-small` / `1536`). One index must keep one embedder — switching = fresh sync |
| `GRAPHRAG_ACL` | env | ACL store path; `--acl` overrides (default `acl.json`) |
| `AclStore` grants/roles | integrator code | serialize via `to_dict()`/`from_dict()`; store beside the index |

## Encryption / transport

The product stores plaintext JSON state on whatever filesystem it is
given. Disk encryption, file permissions, network filesystems, and
transport security are **deployment-side controls** — see
`docs/compliance/STATEMENT_OF_APPLICABILITY.md` for the boundary.

## Release process

Bump `version` in `pyproject.toml` + `__version__` in `__init__.py`, move
the CHANGELOG section, tag `v*`, push. The release workflow builds and
publishes to PyPI via OIDC trusted publishing (GitHub environment
`pypi`). Rollback: yank on PyPI + republish a fixed patch release.

## Failure modes (by design)

- A document source that goes dark never erases its docs (sync fail-safe).
- A corrupted/tampered snapshot or journal fails closed on load.
- No license key → `ee/` denies all reads (fail-closed).
