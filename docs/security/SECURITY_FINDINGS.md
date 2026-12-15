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

### SEC-009 - Approval response could precede transaction commit (resolved)

The decision endpoint accepted NUL characters in rationale text and used a
request-scoped database dependency whose transaction could commit during cleanup
after the response had been sent. Decision rationale validation now rejects NUL
characters, and tenant-session dependencies use function scope so transaction
commit or rollback occurs before response transmission. Regression tests verify
that invalid rationale creates neither an approval nor audit event, and that a
transaction-cleanup failure does not return success. Both passed in PR CI run
`49389689738`.

### SEC-010 - Unbounded request bodies before authentication (resolved)

The API previously let FastAPI read and parse JSON bodies before authentication
dependencies, without an application-level size limit. ASGI middleware now
rejects bodies over 1 MiB before passing them to FastAPI, using Content-Length
when available and bounded streaming reads otherwise. Regression tests verify
413 responses for both declared oversized and streamed oversized bodies before
authentication. The full suite passed in PR CI run `49391976253`.

### SEC-011 - Unknown JWT key IDs could trigger repeated JWKS fetches (resolved)

The verifier now rejects missing or unsupported JWT headers before JWKS access,
uses PyJWT's bounded JWKS-set cache, and rate-limits forced refreshes for unknown
key IDs to one per five seconds per verifier. Unknown keys are rejected as
unauthorized after the bounded lookup. A regression test verifies that distinct
unknown key IDs cause at most one forced refresh during the interval; the full
OIDC suite passed in PR CI run `49393735896`.

### SEC-012 - Concurrent approval decisions could overwrite each other (resolved)

The approval endpoint previously read a recommendation's `pending` status
without locking the row. Concurrent approvers could both pass the status check,
then persist conflicting decisions and audit events. The tenant-scoped
recommendation query now acquires a PostgreSQL row lock with
`SELECT ... FOR UPDATE`, holding it through the request transaction. A
PostgreSQL regression test races an API approval against a competing committed
rejection and verifies the API returns 409, the rejection remains persisted,
and no approval decision event is added. The test passed in PR CI run
`49395724150`.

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

- Unit and PostgreSQL integration tests: 45 passed, 0 skipped, 1 warning (run
  `49395724150`).
- Security Gate: secret detection passed, Bandit reported no issues, dependency
  audit passed, and 45 tests passed (run `49395724157`).
- CodeQL: Actions and Python analyses passed (run `49395714919`).

## BEAD-DEFECT-003 — 2026-12-15

Private visibility verified on 2026-12-15. Latest baseline CI and Security Gate returned action_required; CodeQL startup_failure; no jobs executed. Root cause remains unverified. New tests check effective table privileges, ownership membership, forced RLS and restricted role attributes. No security controls disabled.

## BEAD-DEFECT-004 — 2026-12-15

BEAD-DEFECT-004: CodeQL workflow now triggers on PRs and pushes targeting develop/main and retains manual dispatch, three-language matrix and immutable action pins. Checkout credentials are not persisted. Prior manual run 49429638355 returned startup_failure; historical check runs on 783ab23 reported success for all three languages. Exact startup cause and private repository CodeQL entitlement/default setup configuration remain unverified; administration endpoints inaccessible. No billing or security settings changed. Do not merge until required validation is reviewed.

## BEAD-DEFECT-005

Alerts #5/#4/#3/#2: bounded list/graph/export/budget reads; bounded connection pool and PostgreSQL timeouts with sanitized SQLAlchemy failures; token/kid/role limits and JWKS timeout; transaction advisory lock before cycle validation and insertion. AI Scan trace unavailable; closure requires rescanning. Existing recommendation row locks retained. Per-worker resource limits are not distributed rate limiting. No alerts dismissed.
