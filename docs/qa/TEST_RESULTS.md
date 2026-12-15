# BEAD_IT Test Results

Assessment date: 2026-12-14
Target baseline: `develop`
Worktree branch: `codeattucks-feature-executive-dashboard`
Final Phase 2 revision: `ab69205e58a943a780a01ed12db0bc8c277d5367`
Unit CI run: [49416129371](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49416129371)
Security Gate run: [49416129369](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49416129369)
CodeQL workflow run: [49416123655](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49416123655)

## Phase 2 final evidence

| Check | Result | Evidence |
|---|---|---|
| Unit and PostgreSQL integration suite | Passed | 64 passed, 1 Starlette deprecation warning |
| Security Gate suite | Passed | 64 passed, 1 Starlette deprecation warning |
| Security controls | Passed | Secret detection, Bandit, and pip-audit completed in the Security Gate |
| CodeQL analysis | Passed | Actions and Python analyses passed |
| Migration 0002 | Passed | Alembic migration head and CI role/RLS/composite-FK coverage passed |
| Least-privilege application DML | Passed | CI role-privilege assertions passed for all new Phase 2 tables |
| Tenant composite project ownership | Passed | Composite-FK cross-tenant insert test passed |
| Cross-tenant and role denial | Passed | Work-item, budget, RAID, export, and viewer-mutation denial tests passed |
| KPI missing-data behavior | Passed | Zero denominator with and without numerator returns `value: null` and the documented missing reason |
| Frontend build | Passed | Next.js 16.5.1 production build passed on Node 24.22.3 |
| Frontend dependency audit | Passed | `npm ci` explicitly reported `found 0 vulnerabilities` |
| JUnit test report | Generated | Unit and Security Gate runs generated `test-results.xml` |

## Final run links

- [Unit CI run 49416129371](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49416129371)
- [Security Gate run 49416129369](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49416129369)
- [CodeQL run 49416123655](https://github.com/CodeAttucks/BEAD_IT/actions/runs/49416123655)

## Scope and limitations

Phase 2 implemented portfolio/program/project hierarchy, WBS schedules,
dependencies, cycle rejection, critical paths, milestone and schedule forecast
calculations, budgets and forecast-at-completion, change requests, RAID,
contractor performance/invoices, executive escalations, KPI metadata, exports,
server-side RBAC, PostgreSQL RLS, immutable audit events, and the Next.js
TypeScript/Recharts dashboard.

Synthetic data is used only. No federal report, contract, funding, procurement,
production-access, or reporting decision is executed automatically. This
readiness evidence does not claim FedRAMP authorization.

## BEAD-DEFECT-003 — 2026-12-15

Historical CI run 49418406671: 64 passed, 1 warning, no skips reported. Uploaded discovery tests previously passed 4 locally; revised branch has not yet been executed. New inventory includes seven test modules; 85 cases projected, not verified. PostgreSQL and security results for this branch pending.

## BEAD-DEFECT-004 — 2026-12-15

Post-merge baseline 0b36bf9557eb204cd2542d8b812257da781566cb: CI 49627153898 and DevSecOps 49627153930 each collected and passed 85 tests, one warning, zero failures or skips. Secret detection, Bandit, dependency audit and frontend build passed. CodeQL validation for the new branch remains pending.

## BEAD-DEFECT-005

Five additional regression cases committed: pagination, concurrent reverse dependency insertion using PostgreSQL, oversized token, JWKS timeout, sanitized database exception. Full existing suite retained. Current execution pending CI; historical 85-test baseline is not evidence of this revision.
