# Investor pilot release acceptance

Status: HOLD for final security acceptance. This checklist is not a completed acceptance report.

## Integration
Merge PR27, PR28 and PR29 after individual review, then refresh this branch against develop. Record the exact integrated commit and CI, DevSecOps and CodeQL run URLs. Do not change repository visibility or enable paid services.

## Preserve local environment
Retain existing Kiri project name, database and identity volumes, local credentials and synthetic records. Do not use down -v, truncate, reset or destructive migration. Record pre/post counts and identifiers. Obtain owner approval before rebuilding local services.

## Browser acceptance
- Sign in, refresh, verify session cookie attributes and absence of bearer tokens in browser storage/network responses.
- Verify logout, expiry, forged cookies, cross-origin rejection and independent reviewer role.
- Load existing tasks and GIS assets; verify prior records remain.
- Calculate financial scenario and compare against independent expected values.
- Review recommendation provenance; approve/reject with rationale using independent authorized reviewer; deny manager/self-review/repeat.
- Verify two actual tenants with existing distinct projects in isolated fixtures; a missing project alone is insufficient.
- Verify CRM stage counts and target score.
- Verify worker restart and persistence without resetting records.

## Security and recovery
Record encryption coverage by field, tamper/key rotation results, log redaction, authenticated session tests, isolated recovery integrity, measured RTO/RPO, and unresolved findings. Loopback HTTP is not production HTTPS. CodeQL success is not absence of vulnerabilities. Contract benchmark success is not recommendation accuracy.

## Sign-off
Record each gate as PASS, FAIL, BLOCKED or NOT RUN with evidence and owner. No production authorization or FedRAMP authorization is implied. Investor demonstration is limited to validated synthetic capabilities. Final acceptance requires explicit product owner and security reviewer approval.
