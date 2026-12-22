# BEAD_IT Security Playbook

**Status:** Operational guidance; not evidence of completed controls  
**Applies to:** Local, test, staging, and production environments  
**Owner:** Security Lead  
**Approval:** Product Owner / Release Authority

## 1. Purpose and guardrails

This playbook defines security acceptance for tenant isolation, authentication, authorization, human approvals, encryption, auditability, and sensitive-data handling.

- Keep the repository and all proprietary artifacts private.
- Use synthetic data for test and demonstration.
- Do not place secrets in source control, screenshots, tickets, or exported evidence.
- Do not enable paid services or change billing without explicit approval.
- Do not treat successful CI as proof of live browser, container, or recovery acceptance.
- Record exceptions with rationale, risk owner, compensating controls, approval, and review date.

## 2. Roles and separation of duties

| Role | Accountability |
|---|---|
| Security Lead | Security test design, evidence review, exceptions |
| Technical Lead | Secure implementation and remediation |
| QA Lead | Repeatable regression execution |
| Data / Operations Owner | Key custody, backup, recovery |
| Release Authority | Accepts residual risk and authorizes release |

A requester or submitter must not approve their own controlled action. Where staffing requires role overlap, record the independent reviewer and compensating control.

## 3. Tenant isolation and PostgreSQL RLS

For every tenant-scoped table:

1. Inventory table, tenant key, policies, owner, grants, and access paths.
2. Verify RLS is enabled.
3. Inspect `relforcerowsecurity` and assert the expected value in automated acceptance tests.
4. Confirm the runtime application role is not superuser, has no `BYPASSRLS`, and does not own tenant tables.
5. Verify tenant context is set from authenticated server-side identity, not trusted from an arbitrary client parameter.
6. Test reads, inserts, updates, deletes, joins, exports, background jobs, and direct API paths across two synthetic tenants.
7. Test missing, malformed, and stale tenant context.
8. Capture query results and API responses without credentials or sensitive payloads.

**Acceptance:** Cross-tenant operations are denied; expected RLS and role properties are asserted; tests run using the actual application role.

**Exception path:** If FORCE ROW LEVEL SECURITY is not enabled, document why the threat model and role ownership/grants make the design acceptable. Identify privileged roles and paths, compensating controls, owner, and expiration. Do not silently waive the assertion.

## 4. Authentication and authorization

Test at minimum:

- Unauthenticated protected API request is rejected.
- Authenticated user without project access receives 403.
- Unauthorized decision POST is rejected.
- Submitter self-approval is rejected.
- Independent authorized approver succeeds.
- Conflicting concurrent decisions produce one valid committed decision.
- Retrying the same decision is idempotent or returns a documented conflict.
- Duplicate retries do not create duplicate decision/audit events.
- Session expiry, logout, and tenant switching do not leak prior authorization state.

Record actor, role, tenant, resource, request ID, expected result, actual result, and timestamp.

## 5. Human approval and audit controls

- AI recommendations are not represented as human-approved decisions.
- Approval authority is explicit and permission-checked server-side.
- Approval events are append-only or otherwise tamper-evident per the implementation.
- Store decision ID, actor, role, target, action, timestamp, and relevant correlation ID.
- Enforce idempotency or duplicate detection.
- Reject self-approval and unauthorized actions.
- Ensure audit exports apply tenant and role filters.

## 6. Encryption and sensitive-data handling

Verify encryption at rest and in transit according to the deployed architecture. For application-encrypted fields, test:

1. Current key decrypts current ciphertext.
2. Previous key can recover supported records after rotation.
3. Missing or invalid key fails closed.
4. Tenant/resource binding mismatch is rejected.
5. Ciphertext tampering is rejected.
6. Key rotation does not silently lose data.
7. Restored database data can be recovered when authorized key material is restored.

Never place keys in the database backup, source repository, logs, or evidence bundle unless an explicitly approved secure key-management design requires it.

## 7. Logging and redaction

Exercise representative validation, authentication, authorization, database, and worker failures. Inspect API responses and application, database, and worker logs.

Prohibited disclosures include plaintext protected fields, passwords, access/refresh tokens, API keys, encryption keys, connection strings, and sensitive SQL parameters. Preserve useful correlation IDs and sanitized error categories.

**Acceptance:** Tests assert sensitive sentinel values are absent from responses and logs. Redaction must be demonstrated, not inferred from a generic error message.

## 8. Evidence requirements

For each test retain:

- Test ID and requirement/control reference.
- Environment and synthetic identity/tenant.
- Commit SHA and test command/version.
- UTC timestamp and executor.
- Expected and actual result.
- Sanitized output or screenshot.
- Pass/fail/blocked status and defect link.
- Independent reviewer and approval where required.

Do not store raw secrets or real beneficiary/tribal personal data in evidence.

## 9. Security release gate

Production remains **NO-GO** if any critical tenant isolation, authentication, authorization, approval integrity, encryption, redaction, or recovery control is failed, untested, or blocked. A written exception must be risk-assessed and approved by the Release Authority; an exception cannot relabel a failed test as passed.

## 10. Related runbooks

- [Deployment Runbook](DEPLOYMENT_RUNBOOK.md)
- [Recovery Runbook](RECOVERY_RUNBOOK.md)
- [Owner Handoff Runbook](OWNER_HANDOFF_RUNBOOK.md)
