# BEAD_IT Owner Handoff Runbook

**Owner:** Product Owner / Release Authority  
**Contributors:** Technical, Security, QA, Finance/CRM, Operations  
**Purpose:** Transfer operational knowledge and establish accountable ownership

## 1. Handoff principles

A handoff transfers documented knowledge and responsibility; it does not certify the product or authorize production. Do not mark an item complete without evidence and an accepting owner.

## 2. Required handoff package

| Artifact | Required contents | Receiving owner |
|---|---|---|
| Architecture overview | Components, trust boundaries, data flows, dependencies | Technical Lead |
| Release baseline | Private repo, branch, SHA, PRs, workflow results | Technical Lead |
| Deployment instructions | Prerequisites, configuration, startup, health checks | Operations |
| Security evidence | RLS, RBAC, approvals, encryption, redaction | Security |
| Acceptance report | Test IDs, commands, results, skips, defects | QA |
| Recovery package | Backup, restore, key recovery, RPO/RTO | Operations / Security |
| Business acceptance | Executive export, finance reconciliation, CRM lifecycle | Product / Finance / CRM |
| Demo package | Local instructions, synthetic data, limitations | Demonstration Lead |
| Risk register | Open defects, exceptions, owners, due dates | Product Owner |
| Release decision | GO/NO-GO, authorized SHA, approvers | Release Authority |

## 3. Baseline and evidence manifest

Record:

- Repository: `CodeAttucks/BEAD_IT`
- Visibility: private (reconfirm at handoff)
- Branch and exact commit SHA.
- Pull requests included in the baseline.
- CI, DevSecOps, and CodeQL run URLs and outcomes.
- Local environment and tool versions.
- Evidence folder location and access controls.
- Known defects, skipped tests, and accepted exceptions.

The latest previously reviewed baseline in project notes was `develop` at `a76e4b5a49c69335f44b184d9c1e1670fed7093e`. Re-fetch the branch before relying on that SHA; it is a historical reference, not a guarantee of the current head.

## 4. Open acceptance items to reconcile

At the time of the prior project review, the following items were not fully evidenced:

1. Assert `relforcerowsecurity` for tenant tables or approve a documented security rationale.
2. Explicit unauthorized decision POST and repeated same-decision regression coverage.
3. Ciphertext tampering and sensitive-value absence in application/worker/database logs.
4. Persistent-volume restore with required key material and encrypted-field verification.
5. Executive export completeness and access control.
6. Finance dashboard/source reconciliation.
7. Full CRM opportunity lifecycle acceptance.
8. Live local browser authentication.
9. Worker restart, task idempotency, database and identity persistence.
10. Final independent acceptance and release authorization.

Revalidate every item against the actual current branch and evidence before assigning status.

## 5. Defect and exception register

For every open item record:

- ID and severity.
- Description and affected component.
- Reproduction steps and evidence.
- Business/security impact.
- Workaround and compensating controls.
- Accountable owner and due date.
- Target commit or release.
- Verification evidence and independent reviewer.

Exceptions must include rationale, residual risk, approval, review/expiry date, and revocation criteria. Critical control failures cannot be silently waived.

## 6. Knowledge-transfer session

Conduct a recorded or minuted handoff covering:

1. Architecture and data boundaries.
2. Local deployment and service health.
3. Authentication, RBAC, and tenant isolation.
4. Worker operations and idempotency.
5. Backup, restore, encryption key custody, and recovery.
6. Monitoring, logs, incident escalation, and rollback.
7. Executive reporting, finance, and CRM acceptance.
8. Demo operation and known limitations.
9. Open risks, dependencies, and next milestones.

The receiving owner should demonstrate the critical procedures rather than only acknowledge receipt.

## 7. Acceptance and signatures

| Role | Name | Acceptance / comments | Date |
|---|---|---|---|
| Product Owner / Release Authority | | | |
| Technical Lead | | | |
| Security Lead | | | |
| QA / Acceptance Lead | | | |
| Operations Owner | | | |
| Finance / CRM Owner | | | |
| Demonstration Lead | | | |

## 8. Final release decision

Choose one: **GO / NO-GO / CONDITIONAL HOLD**

Record authorized commit SHA, environment, scope, outstanding risks, exceptions, evidence index, decision date, and approving authority.

Production GO requires all critical acceptance evidence to pass, required independent reviews to be complete, and explicit Release Authority approval. A documentation handoff alone does not change the production release status.
