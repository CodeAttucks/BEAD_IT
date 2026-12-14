# BEAD_IT Architecture Decision Record

Status: Phase 2 Executive Command Center implementation in progress
Owner: Owl Eyes Consulting LLC

## Decisions

1. The MVP uses Python and SQLite for the local prototype.
2. The target application uses Next.js, React, TypeScript, FastAPI, PostgreSQL,
   PostGIS, OpenID Connect, Temporal, Docker, Kubernetes, Terraform, Datadog,
   OpenTelemetry, and AWS GovCloud subject to authorization requirements.
3. Tenant identity and tenant boundaries are mandatory design constraints.
4. AI recommendations do not execute consequential actions autonomously.
5. Synthetic data is required until production datasets are explicitly authorized.
6. Source evidence, model version, decision rationale, and approval history must
   be retained for auditable AI-assisted decisions.
7. Tribal data remains tenant-controlled and subject to explicit data sovereignty
   requirements.
8. Repository security controls are development safeguards, not FedRAMP authorization.
9. API authentication uses provider-neutral OIDC JWT validation. Claim paths are
   configurable for Keycloak-compatible development and Entra-compatible deployment.
10. PostgreSQL RLS is enforced using a transaction-local tenant identifier and a
    non-superuser application database role.

## Phase 0 baseline

- Repository source control, protected branches, pull requests, CodeQL, dependency
  automation, secret detection, pre-commit hooks, and CI are the initial controls.
- GitHub Enterprise license, organization policy, and availability determine native
  secret scanning and push protection behavior.
- A FastAPI project/recommendation API and PostgreSQL migration are implemented.
- PostGIS, the Next.js application, deployed Keycloak federation, and production
  infrastructure are not yet implemented.
- The GitHub Actions integration tests use PostgreSQL and a restricted application
  role. Local validation requires an installed Python runtime and PostgreSQL service.

## Consequential decisions

Federal reports, contracts, funding releases, procurement decisions, and
cross-tenant information access require a named authorized approver. Automation
may prepare evidence and recommendations but may not authorize these outcomes.
