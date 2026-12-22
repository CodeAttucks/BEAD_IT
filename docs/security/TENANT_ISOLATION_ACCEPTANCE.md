# Tenant isolation acceptance gate

## Existing automated coverage

- `tests/test_two_tenant_acceptance.py` seeds two populated synthetic tenants and verifies that each actor can read its own commercial and grant records while cross-tenant reads and writes return not-found.
- `tests/test_tenant_api.py` covers tenant-scoped API behavior and database-backed fixtures.
- PostgreSQL RLS and transaction-local tenant context are part of the database security boundary.

## Required release evidence

Run the PostgreSQL-backed suite from a clean database:

```bash
python -m alembic upgrade head
python -m pytest tests/test_two_tenant_acceptance.py tests/test_tenant_api.py -v
```

The release reviewer must verify, using two independent synthetic tenant identities:

1. Read/list/detail endpoints do not disclose the other tenant's records.
2. Create/update/delete paths cannot bind a foreign tenant or project identifier.
3. Background worker queries and audit events remain tenant-scoped.
4. RLS is enabled and forced where required; application roles are not table owners or superusers and cannot bypass RLS.
5. Tenant context is transaction-local and does not leak across pooled connections after commit or rollback.
6. Negative tests return the intended non-disclosing response and do not reveal whether a foreign resource exists.

## Evidence boundary

Passing the current two-tenant API tests is useful pilot evidence, not a complete independent security assessment. Production GO additionally requires direct RLS catalog verification, pooled-connection context-leak tests, role/BYPASSRLS inspection, and review of every tenant-owned table and background job. Use synthetic data only.
