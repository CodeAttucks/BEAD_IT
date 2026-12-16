# BEAD_IT™

**Target: v1.0.0-rc.1 — development candidate, not an accepted pilot release.**
BEAD_IT™ is an AI-powered broadband infrastructure management platform designed to streamline BEAD program execution, federal grant compliance, GIS mapping, construction monitoring, financial forecasting, cybersecurity, and infrastructure monetization through an Autonomous AI-PMO with human-in-the-loop governance.

## Program implementation status

| Phase | Current implementation |
| --- | --- |
| 0 | Repository and DevSecOps baseline |
| 1 | OIDC, tenant RLS, audit and human approval |
| 2 | Executive program controls and dashboard prototype |
| 3 | Synthetic grant reference register, not full GIS |
| 4 | Eight deterministic advisory roles using existing recommendation approval workflow |
| 5 | Decimal-based constant cash-flow scenario calculator |
| 6 | Initial integration and regression coverage; full pilot validation pending |

### Pilot API

Authenticated program managers and tenant administrators can POST to
`/api/v1/projects/{project_id}/agents/{agent}` to create a pending advisory
recommendation with bounded grant evidence references. Agents are executive,
construction, financial, compliance, procurement, risk_security, sales and
customer_service. No external tools or autonomous actions are enabled.

POST `/api/v1/projects/{project_id}/financial-scenario` accepts premises,
take_rate (fraction), monthly_arpu, annual_opex, capex, discount_rate (fraction)
and years. Outputs annual revenue, operating surplus, NPV and simple payback.
Assumptions exclude financing, taxes and subscriber ramp-up.

### Outstanding release gates

PostGIS, authenticated integrated UI, persistent orchestration, optional local
LLM, CRM, opportunity scoring, IRR, deployment automation, recovery,
accessibility, load testing, UAT and final security validation remain outstanding.
Do not use real customer or Tribal data or claim FedRAMP authorization.

## Phase 2 Executive Command Center

The v0.3.0 vertical slice adds tenant-scoped portfolio and program hierarchies,
work breakdown schedules, dependencies and critical-path calculations,
budget/commitment/actual/forecast reconciliation, change control, RAID records,
contractor performance and invoices, executive escalations, KPI metadata, and
role-scoped JSON/CSV exports. The dashboard is a Next.js/TypeScript UI using
Recharts and provides executive, program-manager, and project-manager views.

Synthetic data only is included. Consequential change, escalation, and invoice
decisions require an authorized human identity. The API and PostgreSQL migration
preserve tenant RLS and append-only audit events.

## Phase 1 backend foundation

The current vertical slice provides a FastAPI API with provider-neutral OIDC
JWT validation, role checks, PostgreSQL row-level tenant isolation, project
records, evidence-backed recommendations, independent human approval, and
append-only audit events. OIDC claim paths are configurable for Keycloak-style
realm roles or Entra-compatible token claims. No identity-provider secrets or
production tenant data are included.

PostGIS, authenticated frontend integration, production identity-provider federation,
infrastructure deployment, and FedRAMP authorization remain out of scope for
this backend slice.

### Local development

1. Create a PostgreSQL database and separate migration/application roles. The
   migration role must be able to create the schema objects; the application
   role should receive only the table privileges required by the API.
2. Copy `.env.example` to `.env` and set authorized local OIDC issuer, audience,
   JWKS URL, and tenant/role/actor-type claim mappings.
3. Install dependencies and apply the migration:

   ```powershell
   python -m pip install -r requirements-dev.txt
   python -m alembic upgrade head
   python -m uvicorn bead_api.api:app --reload
   ```

4. Run unit and PostgreSQL integration tests:

   ```powershell
   python -m pytest -q
   ```

The tests require a migrated PostgreSQL database and an administrative test
connection in `TEST_ADMIN_DATABASE_URL`. Integration checks use a separate
non-superuser `DATABASE_URL` role so PostgreSQL RLS is actually enforced.
The test administrator connection is for synthetic local tests only and must
never be configured as the deployed application identity.

## Development baseline

BEAD_IT is proprietary software owned by Owl Eyes Consulting LLC. Development
must use synthetic data unless production or customer data is explicitly
authorized.

- `main`: protected production-release branch
- `develop`: integration branch
- `security/devsecops`: security baseline and policy changes

Contributions use pull requests and automated CI/security checks. AI-generated
recommendations require authorized human approval for consequential actions.
Repository security controls are an engineering baseline, not FedRAMP authorization.

See `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md`, and `docs/architecture/ARCHITECTURE_DECISIONS.md`
for development and governance requirements.
