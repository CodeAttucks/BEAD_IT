"""Verify the runtime database role cannot bypass tenant RLS."""
from sqlalchemy import text, create_engine

from bead_api.config import settings
from test_tenant_api import ADMIN_ENGINE


TENANT_TABLES = (
    "projects",
    "grant_records",
    "commercial_records",
    "recommendations",
    "audit_events",
    "agent_tasks",
    "portfolios",
    "programs",
    "work_items",
    "schedule_dependencies",
    "budget_records",
    "change_requests",
    "raid_items",
    "contractors",
    "contractor_performance",
    "contractor_invoices",
    "executive_escalations",
    "kpi_values",
    "spatial_assets",
)


def test_runtime_role_is_not_superuser_owner_or_rls_bypass():
    app_engine = create_engine(settings.database_url, pool_pre_ping=True)
    try:
        with app_engine.connect() as connection:
            runtime_role = connection.execute(text("SELECT current_user")).scalar_one()
    finally:
        app_engine.dispose()

    with ADMIN_ENGINE.connect() as connection:
        role = connection.execute(text("""
            SELECT rolsuper, rolbypassrls
            FROM pg_roles WHERE rolname=:role
        """), {"role": runtime_role}).one()

        policies = connection.execute(text("""
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                   pg_get_userbyid(c.relowner) AS owner
            FROM pg_class c
            JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relname = ANY(:tables)
        """), {"tables": list(TENANT_TABLES)}).all()

    assert role.rolsuper is False
    assert role.rolbypassrls is False
    by_name = {row.relname: row for row in policies}
    assert set(by_name) == set(TENANT_TABLES)
    for table in TENANT_TABLES:
        assert by_name[table].relrowsecurity is True, table
        assert by_name[table].relforcerowsecurity is True, table
        assert by_name[table].owner != runtime_role, table
