# Security Findings

Assessment updated: 2026-12-14

## Resolved

### SEC-001 - Repository visibility was public

The repository was previously reported public. The current repository API reports
`visibility: private`. Continue verifying this before publishing proprietary code.

### SEC-003 - Advanced CodeQL upload conflict (resolved)

Run `49353473390` failed because advanced CodeQL SARIF could not be processed
while default setup was enabled. Default setup now covers Actions and Python with
the extended query suite. Run `49387053122` completed both analyses and uploaded
them successfully; both reported zero results, and there are no open CodeQL
alerts.

## High

### SEC-002 - Native secret scanning is disabled

The current repository API returns `security_and_analysis: null`; the secret
scanning alerts endpoint returns HTTP 404 and says secret scanning is disabled.
The repository owner account is on the Free plan. Native secret scanning and
push protection for this private repository require a paid security entitlement.
Push protection cannot be confirmed. The CI secret-detection job passed, but it
does not block a push in the way native push protection does.

Required action: obtain product-owner approval and an eligible entitlement before
enabling; repository visibility must remain private.

### SEC-004 - GitHub Actions uses an exact-SHA allowlist

The repository API reports `allowed_actions: selected`. The allowlist contains only exact full-SHA revisions for `actions/checkout`,
`actions/setup-python`, and the CodeQL `init` and `analyze` actions. Both the
GitHub-owned and generally verified-action categories remain disabled. The
Node.js 24-compatible checkout v5 and setup-python v6 revisions are also
allowlisted by exact SHA.

Maintain the exact allowlist when workflow dependencies change; verify action
commit signatures before adding new revisions.

### SEC-005 - Private branch protection is unavailable on the current plan

The GitHub API returns HTTP 403 for `develop` branch protection and reports that
GitHub Pro or a public repository is required. The repository must remain private.

Required action: use an eligible plan or private-repository ruleset. Do not change
visibility as a workaround.

### SEC-006 - Database tenant context is application-controlled

PostgreSQL RLS uses a transaction-local custom setting set by the API. This
protects against accidental unscoped queries when the API sets context, but an
attacker holding the application DB credential can set another tenant context.

Required action: reassess this threat before production and restrict database
credential exposure. Integration tests verify isolation under normal API use.

## Medium

### SEC-007 - Live identity-provider federation is not verified

OIDC JWT verification and Keycloak-style nested role claim mapping are tested with
synthetic signed tokens. No live Keycloak or Entra tenant is configured or tested.

### SEC-008 - Broader product controls remain unimplemented

PostGIS, frontend authorization, deployment hardening, monitoring, and a formal
FedRAMP control assessment remain future work.

## Current CI evidence

- Unit and PostgreSQL integration tests: 39 passed, 0 skipped, 1 warning (run
  `49381761902`).
- Security Gate: secret detection, Bandit, dependency audit, and 39 tests passed
  (run `49381761831`).
- CodeQL: run `49387053122` uploaded Actions and Python results successfully;
  both reported zero results and no CodeQL alerts are open.
