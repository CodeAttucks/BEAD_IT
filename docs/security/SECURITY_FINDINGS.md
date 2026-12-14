# Security Findings

Assessment updated: 2026-12-14

## Resolved

### SEC-001 - Repository visibility was public

The repository was previously reported public. The current repository API reports
`visibility: private`. Continue verifying this before publishing proprietary code.

## High

### SEC-002 - Native secret scanning is disabled

The current repository API returns `security_and_analysis: null`; the secret
scanning alerts endpoint returns HTTP 404 and says secret scanning is disabled.
Push protection cannot be confirmed. The CI secret-detection job passed, but it
does not block a push in the way native push protection does.

Required action: have an authorized repository owner check plan eligibility and
enable secret scanning and push protection if available.

### SEC-003 - CodeQL code scanning is disabled

The CodeQL action runs analysis but fails because code scanning is not enabled for
the repository. The alerts API returns HTTP 403. No CodeQL results are available.

Required action: have an authorized owner enable code scanning if the private
repository plan supports it. Do not suppress the workflow failure.

### SEC-004 - GitHub Actions allow all actions

The repository API reports `allowed_actions: all`.

Required action: restrict Actions to reviewed sources and keep third-party workflow
actions pinned to verified immutable SHAs.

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

- Unit and PostgreSQL integration tests: passed, 39 tests.
- Security Gate: passed, including secret detection, Bandit, and dependency audit.
- CodeQL: failed because repository code scanning is disabled; no findings were
  uploaded or assessed.
