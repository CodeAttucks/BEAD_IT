# BEAD_IT Test Results

Assessment date: 2026-12-13

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Git whitespace validation | Passed | `git diff --check` |
| Common credential/history pattern scan | Passed | No matching tracked history results |
| Secret scanning API state | Passed | Secret scanning and push protection enabled |
| Branch force-push/deletion policy | Passed | Verified for main and develop |
| Pull request review requirement | Passed | Both branches require one approval |
| Repository visibility | Failed | Repository is public |
| GitHub Actions allowed-actions restriction | Failed | `allowed_actions: all` |
| Workflow syntax parser | Not run | No local YAML parser or bash runtime available |
| Unit and integration tests | Not run | No test suite or local Python runtime available |
| Bandit | Not run | No local Python runtime available |
| pip-audit | Not run | No local Python runtime available |
| CodeQL | Not run | Workflow execution not available locally |
| gitleaks history scan | Not run | Gitleaks binary unavailable locally |

## Conclusion

The pre-merge test evidence is insufficient for GO. Critical repository visibility
and Actions policy findings prevent merge under the proposed decision criteria.
