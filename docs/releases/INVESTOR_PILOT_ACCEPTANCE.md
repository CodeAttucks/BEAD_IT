# Investor pilot functional slice

Local only, synthetic data, no paid services. Start database with docker compose up -d after setting POSTGRES_PASSWORD. Use a separate restricted beadit_app login, apply migrations as postgres and use the grants from CI (including spatial_assets). Configure existing OIDC issuer/audience/JWKS settings with a local issuer; never use admin credentials for the API. Run uvicorn bead_api.api:app --host 127.0.0.1 --port 8000 and npm ci / npm run dev. Open /pilot and enter a short-lived access token and a project UUID from the authenticated API. Tokens remain in React memory. The proxy targets loopback only.

Acceptance: CI and security gate must pass with PostGIS; spatial test verifies valid point, invalid coordinates, bounding box and cross-tenant denial. Existing durable task and commercial tests remain mandatory. Manually verify map rendering, task queue/execute, independent recommendation approval, CRM and score. Verify CodeQL three categories and PR comparison warning against 761a11b2. Historical findings must be reconciled before configuration retirement.

Limitations: schematic SVG map, no external tiles, no automated worker/retries, no full CRM lifecycle, no bundled OIDC issuer or browser login, no full deployment orchestration, no performance/recovery/browser acceptance evidence yet. Not production ready. No merge until owner approval.
