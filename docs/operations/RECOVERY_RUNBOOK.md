# BEAD_IT Recovery Runbook

**Status:** Controlled recovery procedure; validate in an isolated environment before production use  
**Owner:** Operations / Data Owner  
**Security oversight:** Security Lead

## 1. Purpose and safety

Restore BEAD_IT data and service state while preserving tenant isolation, audit integrity, and encrypted-field recoverability.

This document is not a substitute for environment-specific backup schedules, key custody procedures, or tested restore commands. Confirm actual deployment paths, service names, database versions, and backup mechanisms before execution.

- Never test restore against the only production copy.
- Never overwrite a live database without explicit incident/release authorization.
- Keep backups and key material access-controlled and separately protected.
- Do not place secrets or unredacted personal/tribal data in evidence.
- Use synthetic data for routine drills.

## 2. Recovery roles

| Role | Responsibility |
|---|---|
| Incident / Operations Lead | Declares recovery, coordinates actions |
| Database Owner | Backup integrity and database restore |
| Security Lead | Key access, encryption and tenant checks |
| Technical Lead | Application/worker configuration and service validation |
| Release Authority | Approves high-impact restore and service return |

Record incident/drill ID, decision authority, affected services, recovery point objective (RPO), recovery time objective (RTO), and communications owner. RPO/RTO values must come from approved service objectives; do not invent them during an incident.

## 3. Recovery prerequisites

- Identify the target environment and approved recovery point.
- Verify backup timestamp, provenance, integrity, and access permissions.
- Verify required encryption key versions and authorized retrieval path.
- Confirm database schema/migration compatibility.
- Confirm target storage capacity and network boundaries.
- Prepare isolated restore target.
- Capture current service state and preserve relevant logs.
- Obtain approval before destructive or irreversible actions.

## 4. Recovery sequence

1. Declare the recovery event and freeze conflicting writes where appropriate.
2. Record current service and database state.
3. Select the approved backup and verify its integrity.
4. Provision an isolated target with compatible database and application versions.
5. Restore database data using the deployment-specific approved procedure.
6. Restore required identity/configuration state according to its own backup policy.
7. Retrieve encryption key material through the approved secure channel; do not copy keys into the repository.
8. Start services in the documented dependency order.
9. Validate database migrations and service health.
10. Validate tenant isolation and role permissions.
11. Validate encrypted-field recovery using known synthetic test records.
12. Validate audit continuity, financial totals, CRM state, and worker task state.
13. Reconcile records and document any gap.
14. Obtain independent verification before directing traffic or resuming writes.

## 5. Encrypted-field recovery tests

Execute in isolated test data:

- Current key / current ciphertext: decrypt succeeds.
- Previous key / rotated record: supported recovery succeeds.
- Missing or invalid key: operation fails closed.
- Wrong tenant or resource binding: access rejected.
- Modified ciphertext: authentication/decryption fails.
- Restored database with authorized key material: expected synthetic record recovers.
- Restored database without key material: protected values remain unavailable and no plaintext fallback occurs.

Record key version identifiers only; never record key values.

## 6. Worker and idempotency recovery

After restore or restart:

1. Inspect queued, running, completed, and failed task states.
2. Identify tasks interrupted during the incident.
3. Reconcile external side effects using idempotency/correlation IDs.
4. Resume only through the documented worker control.
5. Confirm no duplicate payments, submissions, notifications, or other consequential actions.
6. Verify audit events and final task state.

Do not manually mark tasks complete without evidence of their side effects.

## 7. Validation and return to service

Require:

- Database and application health.
- Authentication and authorization checks.
- Cross-tenant denial checks.
- Encryption/decryption and redaction checks.
- Audit and business-record reconciliation.
- Worker state and idempotency checks.
- Monitoring and backup jobs restored.
- Operations and Security sign-off.

The Release Authority approves return to service. If any critical check fails, keep the affected service isolated and escalate.

## 8. Recovery evidence

Capture incident/drill ID, backup identifier and timestamp, source/target version, commit SHA, restore start/end UTC, measured RPO/RTO, sanitized logs, test results, record reconciliation, exceptions, approvers, and follow-up actions.

## 9. Post-recovery review

Within the approved incident review window, document root cause, recovery performance, data loss (if any), control gaps, corrective actions, owners, and due dates. Update this runbook only through normal review and change control.
