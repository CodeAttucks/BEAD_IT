# Integrated local deployment acceptance gate

This runbook is for the zero-cost, synthetic-data pilot deployment. It does not authorize a public or production deployment.

## Preflight

- Use a dedicated local machine and generated, unique passwords for PostgreSQL, Keycloak admin, pilot users, and field encryption.
- Keep `.env` out of Git; never use production credentials or real grant/tribal data.
- Confirm Docker Compose is available and the local ports 3000 and 8080 are free.
- The API is intentionally not published on a host port in `compose.yaml`; access it from inside the Compose network/container.

## Start and verify

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Verify the frontend and Keycloak from the host, and the API from inside its container:

```bash
curl --fail http://127.0.0.1:3000/
curl --fail http://127.0.0.1:8080/realms/beadit/.well-known/openid-configuration
docker compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/openapi.json', timeout=5)"
```

## Browser authentication

- Open `http://127.0.0.1:3000` in a browser.
- Sign in through the local Keycloak realm using the generated pilot user credentials.
- Verify the application session is established and that an authenticated API request succeeds.
- Verify an unauthenticated request is rejected and that tenant identity/roles are derived from the verified token.
- Record browser, timestamp, test identity (synthetic username only), and pass/fail. Never record tokens, cookies, or passwords.

## Database-backed acceptance

```bash
python -m pytest tests/test_deployment_acceptance.py tests/test_two_tenant_acceptance.py tests/test_tenant_api.py -v
```

## Recovery and rollback

- Queue a synthetic task, restart the worker container with `docker compose restart worker`, and verify the task is eventually completed once with one pending recommendation and its audit event.
- Restart the API and frontend and verify health checks recover.
- Stop the stack, preserve named volumes, then start it again; verify identity realm and database state persist.
- Execute the isolated encrypted recovery drill and retain its output.
- Test restore into a separate empty local volume before claiming backup/restore readiness.
- Record image IDs, commit SHA, test output, container health, and operator/date in the acceptance evidence record.

## GO/NO-GO

NO-GO if any service is unhealthy, browser login is not validated, tenant boundary tests fail, worker restart/recovery fails, or data persistence is not demonstrated. CI's transaction rollback/concurrent-claim tests are not substitutes for killing/restarting the actual worker container. A successful Compose config parse or CI test alone is not integrated deployment acceptance. Do not deploy externally without explicit owner approval.
