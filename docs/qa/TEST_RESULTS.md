# BEAD_IT Test Results

Assessment date: 2026-12-14
Target baseline: `develop`
Worktree branch: `codeattucks-fix-codeql-workflow`
Latest validated application revision: `ec1cb0778fe630aa882fd60cb07b55936f42e0e9`
PR CI run: [49395724150](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49395724150)
Security Gate run: [49395724157](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49395724157)
CodeQL run: [49395714919](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49395714919)

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Application test files | Passed | CI verified and collected the tracked tests from `tests/` |
| Unit and PostgreSQL integration tests | Passed | CI run 49395724150: 45 passed, 0 skipped, 1 warning |
| Security Gate test run | Passed | Security run 49395724157: 45 passed, 0 skipped, 1 warning |
| Secret detection | Passed | Security run 49395724157 |
| Bandit | Passed | Security run 49395724157 |
| Runtime and development dependency audit | Passed | Security run 49395724157 audited both requirements files |
| CodeQL analysis | Passed | Run 49395714919: Actions and Python analyses passed |
| Default CodeQL setup | Configured | Repository API reports `actions` and `python`, `extended` query suite |
| JUnit test report | Generated | Both CI and Security Gate created `test-results.xml` |
| Prior advanced CodeQL run | Failed; superseded | Run [49353473390](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49353473390) conflicted with default setup; latest default setup run now succeeds |
| Action runtime versions | Updated | checkout v5/setup-python v6 use Node 24; CodeQL uses its independently maintained action runtime |
| Workflow validation | Passed | Actionlint 1.7.12 and `git diff --check` |
| Local tests | Not run | Python is unavailable in this workspace; the required tests ran in GitHub Actions |

## Conclusion

The PR revision passed application and PostgreSQL integration tests, including
the concurrent approval-decision regression, the Security Gate (secret
detection, Bandit, and runtime/development dependency audit), and CodeQL for
Actions and Python. No tests were skipped. One pytest warning was reported; the
workflow outputs do not indicate a test failure.

## Phase 2 implementation evidence

| Remediation check | Result | Evidence |
|---|---|---|
| CI grant root cause | Fixed | Migration 0002 and CI/Security workflows grant least-privilege DML to `beadit_app` |
| Composite tenant/project ownership | Passed in Security Gate | Cross-tenant composite project insert test passed |
| KPI denominator missing behavior | Passed in Security Gate | Both numerator-present and numerator-missing zero-denominator cases passed |
| Protected-operation role denial | Passed in Security Gate | Viewer denial coverage passed for change, RAID, budget, and escalation operations |
| Security Gate full suite | Passed | 64 passed, 1 deprecation warning, run `49415772687` |
| Unit and PostgreSQL integration suite | Passed | 64 passed, 1 deprecation warning, run `49415772445` |
| Frontend build | Passed in CI | Next.js 16.5.1 production build passed on Node 24.22.3; `npm ci` found 0 vulnerabilities, run `49415772445` |

| Check | Result | Evidence |
|---|---|---|
| Phase 2 unit calculations | Added; local execution unavailable | `tests/test_executive.py` covers schedule variance, forecast, budget reconciliation, KPI missing data, cycle detection, and critical path |
| Targeted Phase 2 unit tests | Passed locally | 33 passed across `tests/test_executive.py` and `tests/test_controls.py` |
| Python source compilation | Passed locally | `compileall` completed for `bead_api`, `bead_core`, `migrations`, and `tests` after the parameter-order fix |
| FastAPI application import | Passed locally | `BEAD_IT` app imported at version `0.3.0` |
| Alembic migration head | Passed locally | `0002_executive_command_center` is the only migration head |
| Phase 2 PostgreSQL authorization | Added; local execution unavailable | `tests/test_tenant_api.py` covers cross-tenant work items, KPI missing values, cycle rejection, and export authorization |
| Migration 0002 | Added; migration head verified | `migrations/versions/0002_executive_command_center.py` adds tenant RLS tables and phase 2 foreign-key constraints |
| Frontend dashboard | Passed locally | Next.js 16.5.1 and Recharts 3.5.1; `npm ci --ignore-scripts && npm run build` passed with zero npm audit vulnerabilities |
| Phase 2 PostgreSQL role grants | Added; CI verification pending | CI and Security Gate grant least-privilege SELECT/INSERT/UPDATE privileges to `beadit_app` for all new tenant tables |
| Composite project ownership | Added; CI verification pending | Migration and ORM models enforce tenant-composite project foreign keys on change, RAID, invoice, escalation, and KPI tables |
| KPI zero denominator | Implemented consistently | Numerator-present and numerator-missing cases return `value: null` and `missing_reason: "KPI denominator is zero"` |
| Frontend dependency lock | Passed | `package-lock.json` added; CI uses pinned setup-node commit and `npm ci` |

Python 3 unit/control tests and the Next.js 16 production build pass locally.
PostgreSQL integration tests and GitHub Actions CI/Security Gate results require
the PR run. The 33 local test count is unit/control scope only and is not a
claim of the full CI integration count.
