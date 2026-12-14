# BEAD_IT Threat Model

## Scope

The Phase 0 threat model covers repository source, CI/CD, developer credentials,
AI agent instructions, and future tenant application data. Production components
are not yet implemented.

## Primary threats

- Cross-tenant data exposure through missing tenant filters or authorization checks.
- Secrets, private keys, or production data committed to source control.
- AI prompt injection changing instructions or requesting unauthorized tools.
- Excessive AI agent permissions performing consequential actions.
- Compromised CI/CD credentials or third-party actions affecting builds.
- Unauthorized repository changes bypassing review or protected branches.
- Tampering with audit evidence or approval history.
- Tribal or federally protected data used outside its authorized tenant boundary.

## Required mitigations

- Server-side tenant authorization for every read and mutation.
- PostgreSQL RLS uses a transaction-local tenant context and a non-superuser
  application role; integration tests verify read and write isolation.
- Secret scanning, push protection, gitleaks, and restricted repository access.
- Least-privilege workflow tokens and immutable pinned third-party actions.
- Human approval gates for funding, procurement, contracts, and reporting.
- Structured AI outputs with source evidence and immutable audit references.
- Signed or append-only audit records and separation of approval duties.
- Data classification and tenant-aware authorization tests.
- Dependency, static, container, and infrastructure vulnerability analysis.

## Residual limitations

Repository controls do not establish runtime security or FedRAMP compliance.
Cross-tenant isolation, prompt-injection defenses, and formal evidence retention
require implementation and testing during later phases.

The current PostgreSQL RLS context is a custom transaction setting controlled by
the application. It protects against accidental unscoped queries when the trusted
API sets the context correctly, but a party holding the application database
credential could set another tenant context directly. Credential compromise and
hostile database clients are not mitigated by this initial RLS pattern.
