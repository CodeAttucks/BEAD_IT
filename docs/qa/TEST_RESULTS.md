# BEAD_IT Test Results

Assessment date: 2026-12-14
Branch: `feature/enterprise-foundation`
Revision: `e0dbba5f5c00640472a82b2a3aaded4144ae4ab8`

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Worktree diff validation | Passed | `git diff --check` |
| Common credential/history pattern scan | Passed | No matches; heuristic check only |
| Repository visibility | Passed | GitHub API reports private |
| Native secret scanning and push protection | Unavailable without paid entitlement | Private repository on Free plan; API `security_and_analysis: null` |
| GitHub Actions restriction | Passed | `allowed_actions: selected`; exact verified SHA allowlist confirmed |
| Branch protection | Not available | Private-repository API request returned HTTP 403 on current plan |
| YAML/workflow execution | Passed | CI and Security Gate jobs executed |
| Unit and PostgreSQL integration tests | Passed | Run 49220341562: 39 passed |
| Secret detection | Passed | Security Gate run 49220341677 |
| Bandit | Passed | Security Gate run 49220341677 |
| pip-audit | Passed | Security Gate run 49220341677 |
| CodeQL v4 | Failed / unavailable | Run 49220341591: analysis reached, but upload blocked because code scanning is disabled |
| Local tests | Not run | Python, Docker, and PostgreSQL are unavailable in this workspace |
| Live OIDC provider integration | Not run | Synthetic signed-token tests only |
| PostGIS and frontend build | Not implemented | Outside this backend slice |

## Conclusion

The branch has passing app and security tests and a least-privilege, exact-SHA
Actions allowlist. The overall pre-merge result remains NO-GO because native
secret scanning/push protection, CodeQL uploads, and private branch protection
are unavailable on the current plan.
