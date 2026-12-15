# NIST and FedRAMP Control Traceability

This register is a readiness baseline, not evidence of FedRAMP compliance or authorization.

| Control | Implementation | Evidence source | Verification status |
|---|---|---|---|
| AC-3 Access Enforcement | OIDC role checks and PostgreSQL tenant RLS | `tests/test_tenant_api.py`; CI run 49220341562 | Verified for this slice |
| AC-3 Access Enforcement — Phase 2 | Role-scoped Executive API and RLS on all new tenant tables | `tests/test_tenant_api.py`; `tests/test_executive.py` | Implemented; CI evidence pending |
| AC-6 Least Privilege — Phase 2 | Writer/export roles restricted by server-side dependency checks | FastAPI Phase 2 endpoints | Implemented; authorization tests pending CI |
| AU-2/AU-12 Audit Events — Phase 2 | Consequential portfolio, schedule, budget, change, RAID, contractor, escalation, KPI, and export actions append audit events | `0002_executive_command_center.py`; application audit helper | Implemented; migration and integration evidence pending CI |
| AC-3 Tenant Composite Ownership — Phase 2 | Tenant/project composite foreign keys protect change, RAID, invoice, escalation, and KPI records | `0002_executive_command_center.py`; ORM foreign-key constraints; integration tests | Implemented; CI evidence pending |
| AC-5 Separation of Duties | Pull request review and CODEOWNERS | Branch protection and review history | Not enforced; private-repo plan limitation |
| AC-6 Least Privilege | Workflow permissions, exact SHA action allowlist, and role design | Workflow YAML and repository settings | Partial; verified SHA allowlist active |
| AU-2/AU-12 Audit Events | Tenant-scoped immutable application events | `audit_events` migration and CI integration tests | Verified for this slice; retention/operations pending |
| CM-3, CM-5, CM-6 Change Control | Protected branches and reviewed changes | Pull request history | Not enforced; private-repo plan limitation |
| IA-5 Authenticator Management | Signed OIDC JWT validation with issuer, audience, JWKS, and mapped claims | `tests/test_oidc_security.py`; CI run 49220341562 | Verified with synthetic tokens; provider federation pending |
| RA-5 Vulnerability Monitoring | Bandit, pip-audit, CodeQL default setup, Dependabot | Security run 49381761831; CodeQL run 49387053122 | Bandit/pip-audit pass; Actions/Python CodeQL analyses uploaded, 0 results |
| SA-11 Developer Testing | PostgreSQL integration and unit tests in CI | GitHub Actions run 49381761902 | 39 passed, 0 skipped; 1 warning |
| SI-2 Flaw Remediation | Dependabot and remediation backlog | Dependabot alerts and PRs | Not implemented |
| SI-4 System Monitoring | Datadog and OpenTelemetry roadmap | Production integration evidence | Not implemented |
| CA-7 Continuous Monitoring | Scheduled workflows | Scheduled workflow executions | Not verified |

## Licensing and implementation limitations

- Advanced private-repository security features depend on GitHub plan and organization licensing.
- Native secret scanning and push protection are unavailable for this private
  repository on the current Free plan; a paid security entitlement would be
  required. CodeQL default setup is configured for Actions and Python.
- Repository controls do not prove runtime, infrastructure, tenant, or AI-agent controls.
- Formal system categorization, SSP, control implementation statements, POA&M,
  evidence collection, and authorization assessment remain future work.

## BEAD-DEFECT-003 — 2026-12-15

BEAD-DEFECT-003 adds test evidence candidates for AC-3, AC-6, AU-9, CM-3 and SA-11: tracked inventory, effective privileges, forced RLS, audit table restrictions and migration revision checks. Validation pending; not an authorization claim.

## BEAD-DEFECT-005

BEAD-DEFECT-005 candidate evidence: SC-5 resource bounds, SI-10 identity input validation, SI-11 error handling, AC-3 transaction-scoped tenant authorization, AU-9 transactional audit integrity, SA-11 regression testing. Validation pending; no authorization claim.
