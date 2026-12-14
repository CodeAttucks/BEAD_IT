# BEAD_IT Test Results

Assessment date: 2026-12-14
Target baseline: `develop`
Worktree branch: `codeattucks-fix-codeql-workflow`
Latest validated application revision: `a414ad9382ebe5754776f02dbdea26f0dbb7d9f8`
PR CI run: [49393735896](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49393735896)
Security Gate run: [49393735943](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49393735943)
CodeQL run: [49393725990](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49393725990)

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Application test files | Passed | CI verified and collected the tracked tests from `tests/` |
| Unit and PostgreSQL integration tests | Passed | CI run 49393735896: 44 passed, 0 skipped, 1 warning |
| Security Gate test run | Passed | Security run 49393735943: 44 passed, 0 skipped, 1 warning |
| Secret detection | Passed | Security run 49393735943: `Secret detection passed` |
| Bandit | Passed | Security run 49393735943: no issues identified |
| Runtime and development dependency audit | Passed | Security run 49393735943 audited both requirements files; no known vulnerabilities found |
| CodeQL analysis | Passed | Run 49393725990: Actions and Python analyses passed |
| Default CodeQL setup | Configured | Repository API reports `actions` and `python`, `extended` query suite |
| JUnit test report | Generated | Both CI and Security Gate created `test-results.xml` |
| Prior advanced CodeQL run | Failed; superseded | Run [49353473390](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49353473390) conflicted with default setup; latest default setup run now succeeds |
| Action runtime versions | Updated | checkout v5/setup-python v6 use Node 24; CodeQL uses its independently maintained action runtime |
| Workflow validation | Passed | Actionlint 1.7.12 and `git diff --check` |
| Local tests | Not run | Python is unavailable in this workspace; the required tests ran in GitHub Actions |

## Conclusion

The PR revision passed application and PostgreSQL integration tests, the Security
Gate (secret detection, Bandit, and runtime/development dependency audit), and
CodeQL for Actions and Python. No tests were skipped. One pytest warning was
reported; the workflow outputs do not indicate a test failure.
