# Integrated local deployment acceptance gate

This runbook is for the zero-cost, synthetic-data pilot deployment. It does not authorize a public or production deployment.

## Preflight

- Use a dedicated local machine and generated, unique passwords for PostgreSQL, Keycloak admin, pilot users, and field encryption.
- Keep `.env` out of Git; never use production credentials or real grant/tribal data.
- Confirm Docker Compose is available and the local ports 3000 and 8080 are free.

## Start and verify

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Verify the API, frontend, and identity provider from the host:

```bash
curl --fail http://127.0.0.1:3000/
curl --fail http://127.0.0.1:8000/openapi.json
curl --fail http://127.0.0.1:8080/realms/beadit/.well-known/openid-configuration
```

Run database-backed acceptance:

```bash
python -m pytest tests/test_deployment_acceptance.py tests/test_two_tenant_acceptance.py -v
```

## Recovery and rollback

- Restart the worker container and verify queued synthetic tasks remain processable.
- Restart the API and frontend and verify health checks recover.
- Stop the stack, preserve named volumes, then start it again; verify identity realm and database state persist.
- Execute the isolated encrypted recovery drill and retain its output.
- Test restore into a separate empty local volume before claiming backup/restore readiness.
- Record image IDs, commit SHA, test output, container health, and operator/date in the acceptance evidence record.

## GO/NO-GO

NO-GO if any service is unhealthy, login is not validated through the browser, tenant boundary tests fail, worker restart/recovery fails, or data persistence is not demonstrated. A successful Compose config parse or CI test alone is not integrated deployment acceptance. Do not deploy externally without explicit owner approval.
