# Pre-Merge Security and Architecture Readiness

Branch: `codeattucks-fix-codeql-workflow`
Target: `develop`
Assessment date: 2026-12-14
PR revision tested: `ec1cb0778fe630aa882fd60cb07b55936f42e0e9`
CodeQL failure revision: `f10e87ffd21149ef6d194a78bd01cf4bca3b0622`

## Recommendation: NO-GO

The PR revision passed unit/integration tests, the Security Gate, and CodeQL.
Do not merge yet: native secret scanning and branch protection are unavailable
for this private repository on the current Free plan. Product-owner approval and
independent technical/security review are still required.

## Verified

- Repository visibility is private.
- Phase 0 merge `387d052d89ac8a01d98b9a741e6916b3f4f5d442` is present in `develop`.
- The named Phase 1 overlay ZIP was not found in the authorized workspace.
- The latest develop CI baseline passed 39 unit and PostgreSQL integration tests,
  with one warning and no skipped tests (run `49381761902`).
- The latest security baseline passed secret detection, Bandit, pip-audit, and
  the same 39 tests (run `49381761831`).
- The PR revision passed 45 unit and PostgreSQL integration tests, with no
  skipped tests and one warning (run `49395724150`); approval transaction,
  request body size, unknown-JWKS-key, and concurrent-approval regression tests
  passed.
- The PR Security Gate passed secret detection, Bandit, runtime/development
  dependency audit, and all 45 tests (run `49395724157`).
- CodeQL Actions and Python analyses passed on the PR revision (run
  `49395714919`).
- Default CodeQL setup passed for Actions and Python with the extended query suite
  (run `49387053122`); both analyses uploaded zero results and no CodeQL alerts
  are open.
- An earlier advanced-setup upload failed because default setup was also enabled
  (run `49353473390`); the active default configuration now avoids that conflict.
- PostgreSQL tests use a non-superuser application role and verified tenant RLS,
  cross-tenant access denial, approval separation, and audit immutability.
- GitHub Actions workflow check names and the PR target are confirmed.
- Repository Actions policy permits only the exact verified SHA-pinned actions
  referenced by the CI and security workflows.
- The approval transaction persistence finding is resolved in the PR revision:
  rationale NULs are rejected and function-scoped tenant-session transactions
  complete before response transmission.
- The unbounded request body finding is resolved in the PR revision: ASGI
  middleware rejects bodies over 1 MiB before FastAPI parses them.
- The unknown-JWT-key resource-consumption finding is resolved in the PR
  revision: JWKS forced refreshes are shared and rate-limited per verifier.
- The concurrent-approval TOCTOU finding is resolved in the PR revision: the
  tenant-scoped approval query locks the recommendation row, and PostgreSQL
  integration coverage verifies a competing committed decision wins without an
  extra approval event.
- No common credential/private-key patterns were found by the limited tracked-file
  and Git-history scan; this does not prove that no secret exists.

## High findings

1. The repository API reports secret scanning disabled (`security_and_analysis:
   null`; alerts endpoint: HTTP 404). The account plan is Free; enabling native
   secret scanning and push protection for this private repository requires a
   paid security entitlement. Push protection cannot be confirmed.
2. GitHub branch-protection API returns HTTP 403 for private-repository branch
   protection on the current plan. PR approvals and required checks therefore
   cannot be enforced through that mechanism.
3. The RLS transaction context is set by the application; someone with the
   application database credential can set another tenant context directly.

## Not implemented or verified

- Live Keycloak or Entra ID federation and production token claim configuration.
- PostGIS schema, GIS queries, Next.js frontend, and frontend build.
- Production deployment, infrastructure, vulnerability response SLAs, or FedRAMP
  authorization.
- Independent reviewer assignment and required review enforcement.
- Local test execution; Python, Docker, and PostgreSQL tools are unavailable here.
  The application tests did execute successfully in GitHub Actions.

## Required before merge or release

1. Obtain product-owner approval and an eligible entitlement before enabling
   native secret scanning or push protection for this private repository.
2. Keep the Actions allowlist limited to verified SHA-pinned workflow actions.
3. Enable an eligible private-repository branch ruleset or protection plan and
   require review and successful checks.
4. Obtain independent technical/security review.
5. Decide whether the application-database-credential threat requires a stronger
   tenant context mechanism before production.
6. Implement PostGIS, frontend, live OIDC provider integration, and their tests
   before claiming the broader Phase 1 foundation complete.
