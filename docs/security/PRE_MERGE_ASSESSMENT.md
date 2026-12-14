# Pre-Merge Security and Architecture Readiness

Branch: `feature/enterprise-foundation`
Target: `develop`
Assessment date: 2026-12-14
Revision tested: `e0dbba5f5c00640472a82b2a3aaded4144ae4ab8`

## Recommendation: NO-GO

The backend vertical slice is implemented and its unit/integration and security
checks pass. Do not merge yet: native secret scanning and CodeQL code scanning
are unavailable for this private repository on the current Free plan, and branch
protection is not available on that plan. GitHub Actions is restricted to the
verified SHA-pinned actions used by the workflows.

## Verified

- Repository visibility is private.
- Phase 0 merge `387d052d89ac8a01d98b9a741e6916b3f4f5d442` is present in `develop`.
- The named Phase 1 overlay ZIP was not found in the authorized workspace.
- The unit and PostgreSQL integration test workflow passed: 39 tests (run
  `49220341562`).
- The security gate passed, including secret detection, Bandit, and pip-audit
  (run `49220341677`).
- PostgreSQL tests use a non-superuser application role and verified tenant RLS,
  cross-tenant access denial, approval separation, and audit immutability.
- GitHub Actions workflow check names and the PR target are confirmed.
- Repository Actions policy permits only the exact verified SHA-pinned actions
  referenced by the CI, security, and CodeQL workflows.
- No common credential/private-key patterns were found by the limited tracked-file
  and Git-history scan; this does not prove that no secret exists.

## High findings

1. The repository API reports secret scanning disabled (`security_and_analysis:
   null`; alerts endpoint: HTTP 404). The account plan is Free; enabling native
   secret scanning and push protection for this private repository requires a
   paid security entitlement. Push protection cannot be confirmed.
2. The CodeQL v4 workflow reaches analysis but fails because code scanning is not
   enabled for this repository (run `49220341591`; no results were uploaded).
   Enabling it for this private repository requires a paid security entitlement.
3. GitHub branch-protection API returns HTTP 403 for private-repository branch
   protection on the current plan. PR approvals and required checks therefore
   cannot be enforced through that mechanism.
4. The RLS transaction context is set by the application; someone with the
   application database credential can set another tenant context directly.

## Not implemented or verified

- Live Keycloak or Entra ID federation and production token claim configuration.
- PostGIS schema, GIS queries, Next.js frontend, and frontend build.
- Production deployment, infrastructure, vulnerability response SLAs, or FedRAMP
  authorization.
- Independent reviewer assignment and required review enforcement.
- Local test execution; Python, Docker, and PostgreSQL tools are unavailable here.

## Required before merge or release

1. Obtain product-owner approval and a paid security entitlement before enabling
   native secret scanning/push protection or CodeQL for this private repository.
2. Keep the Actions allowlist limited to verified SHA-pinned workflow actions.
3. Enable an eligible private-repository branch ruleset or protection plan and
   require review and successful checks.
4. Obtain independent technical/security review.
5. Decide whether the application-database-credential threat requires a stronger
   tenant context mechanism before production.
6. Implement PostGIS, frontend, live OIDC provider integration, and their tests
   before claiming the broader Phase 1 foundation complete.
