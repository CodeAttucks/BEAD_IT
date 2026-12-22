# BEAD_IT Deployment Runbook

**Status:** Execution procedure; run locally against the checked-out release candidate  
**Owner:** Technical Lead / Operations Owner  
**Release authority:** Product Owner

## 1. Scope and release safeguards

This runbook covers local integrated deployment and acceptance. It does not authorize production deployment.

- Confirm repository is private and use the approved branch/SHA.
- Do not merge to `main`, promote production, or change billing without approval.
- Do not introduce paid infrastructure, commercial APIs, or external services.
- Use synthetic tenants, users, projects, and financial/CRM records.
- Keep secrets outside source control and redact them from evidence.

## 2. Preflight

Record the date/time (UTC), executor, host/OS, Docker and Compose versions, branch, commit SHA, and evidence directory.

Checklist:

- Private repository access confirmed.
- Correct approved branch and commit confirmed.
- Working tree status recorded.
- Docker engine and Compose available.
- Environment configuration supplied securely.
- Synthetic tenant A and tenant B data available.
- Backup and encryption-key recovery materials available through approved secure channels.
- Required local ports are available.
- No paid or internet-only dependency is required for the acceptance path.

## 3. Verify baseline

From repository root:

```bash
git status --short
git branch --show-current
git rev-parse HEAD
docker version
docker compose version
docker compose config --quiet
```

Stop if the checked-out SHA differs from the approved test baseline or Compose configuration is invalid. Do not print environment files or secret values.

## 4. Start and inspect services

Use the Compose file and service names defined by the repository:

```bash
docker compose up -d --build
docker compose ps
```

Wait for configured health checks. If a service fails:

```bash
docker compose ps -a
docker compose logs --tail=200
```

Sanitize logs before sharing. Record service status, health state, startup time, and any errors. Do not proceed with failed dependencies.

## 5. Browser authentication acceptance

1. Open the locally configured frontend URL.
2. Authenticate with a synthetic tenant A identity.
3. Verify the expected landing page and tenant-scoped data.
4. Sign out and request a protected route/API without a session.
5. Confirm access is rejected.
6. Authenticate as tenant B and verify tenant A data is not visible.
7. Test role-restricted views and actions.
8. Capture sanitized screenshots and request/response evidence.

**Pass:** Valid identities authenticate; unauthenticated and unauthorized requests are rejected; tenant data remains isolated.

## 6. API and regression tests

Run the repository's documented test commands. Where pytest is configured:

```bash
python -m pytest -q
```

Record exact command, exit code, counts, skipped tests, environment, and SHA. A skipped integration test is not a pass. Execute explicit unauthorized decision, self-approval, same-decision retry, and conflicting-concurrency scenarios.

## 7. Worker and persistence acceptance

1. Submit a uniquely identified synthetic task.
2. Record task ID and expected side effect.
3. Confirm worker completion and audit state.
4. Restart the worker container.
5. Confirm health and durable task state.
6. Verify no task loss or duplicate side effect.
7. Restart the application stack only when safe and verify database/identity persistence.

Example (replace `worker` with the actual Compose service name):

```bash
docker compose restart worker
docker compose ps
docker compose logs --tail=200 worker
```

**Pass:** The task and state survive restart, and execution is exactly-once or has documented idempotent behavior with no duplicate business effect.

## 8. Business acceptance

Validate executive dashboard scope, export generation, finance formulas and source reconciliation, CRM lifecycle transitions, audit history, and role-based export restrictions. Use the acceptance matrix in the project release checklist and [Security Playbook](SECURITY_PLAYBOOK.md).

## 9. Rollback / stop conditions

Stop the release test and preserve evidence if:

- Tenant isolation or authorization fails.
- Encryption or redaction leaks protected information.
- Database migration or persistent state is inconsistent.
- Worker restart loses or duplicates a business action.
- Required secrets are missing or exposed.
- The running SHA differs from the approved baseline.

Do not improvise destructive rollback commands. Follow the versioned migration and backup procedure, preserve logs, and obtain the Operations Owner's approval before restoring or deleting volumes.

## 10. Evidence and exit criteria

Evidence folder should include a manifest, sanitized service health output, browser screenshots, API results, test report, worker restart evidence, business acceptance exports, and defect/exception references.

Exit only when all required tests are passed or explicitly marked blocked/failed with owner and remediation. Production GO requires independent acceptance and Release Authority approval.
