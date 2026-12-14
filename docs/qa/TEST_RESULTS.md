# BEAD_IT Test Results

Assessment date: 2026-12-14
Branch: `feature/enterprise-foundation`
Revision: `daec17704ac91f80c17694ceadd1e32fe7e3f5cd`

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Worktree diff validation | Passed | `git diff --check` |
| Common credential/history pattern scan | Passed | No matches; heuristic check only |
| Repository visibility | Passed | GitHub API reports private |
| Native secret scanning | Failed / unavailable | GitHub API says disabled; alerts endpoint HTTP 404 |
| GitHub Actions restriction | Failed | `allowed_actions: all` |
| Branch protection | Not available | Private-repository API request returned HTTP 403 on current plan |
| YAML/workflow execution | Passed | CI and Security Gate jobs executed |
| Unit and PostgreSQL integration tests | Passed | Run 49217547916: 39 passed |
| Secret detection | Passed | Security Gate run 49217547869 |
| Bandit | Passed | Security Gate run 49217547869 |
| pip-audit | Passed | Security Gate run 49217547869 after dependency updates |
| CodeQL | Failed / unavailable | Run 49217547889: code scanning not enabled (HTTP 403) |
| Local tests | Not run | Python, Docker, and PostgreSQL are unavailable in this workspace |
| Live OIDC provider integration | Not run | Synthetic signed-token tests only |
| PostGIS and frontend build | Not implemented | Outside this backend slice |

## Conclusion

The branch has passing app and security tests, but the overall pre-merge result is
NO-GO until native security settings and least-privilege Actions policy are resolved.
