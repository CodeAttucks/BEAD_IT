# BEAD_IT Test Results

Assessment date: 2026-12-14
Target baseline: `develop`
Worktree branch: `codeattucks-fix-codeql-workflow`
Latest executed CI baseline: `b2bcb136a7a7e925d7aa2261fc88d7eb7a884d4f`
Workflow edits in this worktree have not run in GitHub Actions yet.

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Application test files | Passed | Current branch tracks `test_controls.py`, `test_oidc_security.py`, and `test_tenant_api.py` |
| Unit and PostgreSQL integration tests | Passed (baseline) | CI run [49381761902](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49381761902): 39 passed, 0 skipped, 1 warning |
| Security Gate test run | Passed (baseline) | Security run [49381761831](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49381761831): 39 passed, 0 skipped, 1 warning |
| Secret detection | Passed (baseline) | Security run 49381761831: `Secret detection passed` |
| Bandit | Passed (baseline) | Security run 49381761831: no issues identified |
| Runtime dependency audit | Passed (baseline) | Security run 49381761831: no known vulnerabilities found |
| Runtime and development dependency audit | Pending | Updated security workflow audits both requirement files; no run yet |
| CodeQL analysis | Passed (baseline) | Run [49387053122](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49387053122): Actions and Python analyses uploaded; 0 results for both |
| Default CodeQL setup | Configured | Repository API reports `actions` and `python`, `extended` query suite |
| CodeQL alerts | None open | Repository API returned no open CodeQL alerts after run 49387053122 |
| Prior advanced CodeQL run | Failed; superseded | Run [49353473390](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49353473390) conflicted with default setup; latest default setup run now succeeds |
| Node runtime warning | Partially verified | checkout v5/setup-python v6 use Node 24; CodeQL run emitted a separate Node `Buffer()` DEP0005 warning |
| Workflow validation | Passed | Actionlint 1.7.12 and `git diff --check` |
| Local tests | Not run | Python is unavailable in this workspace |
| Updated workflow execution | Pending | Changes have not yet run in CI; no PR is open for this branch |

## Conclusion

The `develop` baseline has passing unit, PostgreSQL integration, secret-detection,
Bandit, dependency-audit, and CodeQL evidence. Default CodeQL setup now covers
Actions and Python with the extended query suite. The local CI/security workflow
edits have not yet been executed; require a fresh PR run before treating those
edits as validated.
