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
| Workflow syntax parser | Passed in GitHub | Workflows executed and the security gate passed |
| Unit and integration tests | Failed | No test suite is present |
| Bandit | Passed | BEAD_IT Security Gate rerun 49183248611 passed |
| pip-audit | Passed | BEAD_IT Security Gate rerun 49183248611 passed |
| CodeQL | Skipped | No application source exists yet |
| Secret detection workflow | Passed | GitHub rerun 49183248611 passed |
| Unit tests workflow | Failed | GitHub rerun 49183248624 reported "No application tests found" |
| gitleaks history scan | Not run locally | Gitleaks binary unavailable locally |

## Conclusion

The pre-merge test evidence is insufficient for GO. Critical repository visibility
and Actions policy findings prevent merge under the proposed decision criteria.
