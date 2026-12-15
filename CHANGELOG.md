# Changelog

## 0.2.0 - Enterprise Foundation (in progress)

- Added a FastAPI foundation with configurable OIDC JWT verification and RBAC.
- Added PostgreSQL tenant-scoped project and recommendation records with RLS.
- Added independent human approval and immutable audit events.
- Added PostgreSQL-backed CI integration tests for tenant isolation and approvals.

## 0.1.0 - Phase 0 Secure Engineering Foundation

- Added private-repository and branch-governance documentation.
- Added GitHub Actions CI, security, and CodeQL workflows.
- Added Dependabot and pre-commit secret controls.
- Added CODEOWNERS and pull request governance.
- Added Codex, security, architecture, compliance, and AI governance foundations.

## BEAD-DEFECT-003 — 2026-12-15

Added mandatory Git-tracked test inventory validation to CI and Security Gate; added 17 PostgreSQL integrity cases and four discovery regression cases. Existing application functionality and grants preserved. Validation pending.

## BEAD-DEFECT-004 — 2026-12-15

Configured CodeQL pull request and push triggers for develop/main, retained manual dispatch and pinned three-language analysis, and disabled checkout credential persistence. Validation pending.
