# Kiri same-day local acceptance checklist

**Purpose:** Execute the checks that cannot be truthfully completed by GitHub Actions alone. This is a local synthetic-data pilot, not production authorization.

## Before starting

- Confirm repository remains private and record the exact branch/SHA from GitHub.
- Install and start Kiri with its Docker-compatible local runtime.
- Confirm the Docker context is named `kiri`: `docker context ls`.
- Use the existing Kiri project directory. Do not create a second stack.
- Preserve the existing `.env.pilot`, database volume, identity volume, and field-encryption keys. Do not regenerate keys for an existing database.
- Do not run `docker compose down -v`, `docker volume prune`, or expose ports beyond localhost.
- Use only synthetic users and data.
- Confirm local Keycloak TLS files exist under `.local/keycloak-tls/`; the private key is ignored by Git and must never be committed or shared.
- Keycloak is exposed only on `127.0.0.1:6443/tcp` over HTTPS. Its certificate is self-signed for this local pilot; browser trust must be established on the pilot PC before treating the warning-free browser result as passed.

## Start / automated acceptance

**Safety gate:** Run acceptance only after the isolated `acceptance-db` and `acceptance-bootstrap` services are present in Compose. Integration fixtures truncate tables; never point them at the persistent pilot database. The isolated database uses temporary storage and is not a backup or live-data validation.

From PowerShell at the repository root:

```powershell
git status --short
git branch --show-current
git rev-parse HEAD
docker context ls
./scripts/start-pilot.ps1
./scripts/accept-pilot.ps1
```

The acceptance script validates Compose configuration, frontend HTTP, Keycloak HTTPS/OIDC discovery, API health, PostgreSQL-backed GIS/CRM/worker/tenant regression tests, and a real worker-container restart. It never prints environment values.

## Required browser checks

Open `http://127.0.0.1:3000/pilot`. Keycloak OIDC discovery is served at `https://localhost:6443/realms/beadit/.well-known/openid-configuration`.

1. Sign in as `pilot-1` (Tenant A). Confirm the session and project list load.
2. Open a protected route in a private/incognito window without signing in. Confirm access is denied or redirected to login.
3. Sign out. Confirm the prior session cannot call a protected API.
4. Sign in as `pilot-2` (Tenant B). Confirm Tenant A project and CRM records are not visible.
5. Verify a viewer cannot perform writer/approver actions and a program manager cannot approve their own recommendation.
6. Exercise CRM account, contact, opportunity, and support-ticket transitions with synthetic records.
7. Create a synthetic tower and fiber segment; verify map/list query and bounding-box filtering.
8. Queue an advisory task. Verify it completes after the worker restart, creates one recommendation, and leaves it pending for human review.
9. Restart the worker and API once more; verify the application recovers and persisted records remain.
10. Verify logout and token/session expiry.

Do not capture passwords, access tokens, cookies, encryption keys, or real grant/tribal information in screenshots or logs.

## Evidence to retain

Record date/time, Kiri version, Docker/Compose versions, branch, exact SHA, service health, test command/exit code, test counts, and PASS/FAIL/BLOCKED for every browser scenario. Store sanitized evidence locally and keep it out of Git unless explicitly reviewed for secrets and privacy.

## Stop conditions

Stop and report NO-GO if the existing Kiri context is unavailable, Compose config fails, any service is unhealthy, OIDC login fails, a tenant boundary is crossed, unauthorized actions succeed, worker state is lost/duplicated, field keys are missing, or persistent volumes are at risk.

A successful automated script is not a substitute for the browser checks above. Verify the Keycloak certificate SAN includes `localhost` and `identity`; do not disable TLS verification to work around trust failures. This pilot is not production/FedRAMP-authorized and does not establish measured RTO/RPO, independent security approval, or production key custody.
