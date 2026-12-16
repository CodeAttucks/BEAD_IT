"""Mandatory PostgreSQL checks using the restricted application connection."""
import pytest
from sqlalchemy import create_engine, text
from alembic.config import Config
from alembic.script import ScriptDirectory
from bead_api.config import settings

TABLES = (
    'spatial_assets', 'agent_tasks', 'commercial_records', 'grant_records', 'projects', 'recommendations', 'audit_events', 'portfolios', 'programs',
    'work_items', 'schedule_dependencies', 'budget_records', 'change_requests',
    'raid_items', 'contractors', 'contractor_performance', 'contractor_invoices',
    'executive_escalations', 'kpi_values',
)
UPDATE_TABLES = {'commercial_records', 'agent_tasks', 'recommendations', 'change_requests', 'contractor_performance',
                 'contractor_invoices', 'executive_escalations', 'kpi_values'}

@pytest.fixture(scope='module')
def connection():
    engine = create_engine(settings.database_url)
    try:
        with engine.connect() as conn:
            assert conn.dialect.name == 'postgresql'
            yield conn
    finally:
        engine.dispose()

@pytest.mark.parametrize('table', TABLES)
def test_table_security(connection, table):
    row = connection.execute(text('''
        SELECT c.relrowsecurity, c.relforcerowsecurity,
               pg_has_role(current_user, c.relowner, 'MEMBER') AS owner_member,
               has_table_privilege(current_user, c.oid, 'SELECT') AS can_read,
               has_table_privilege(current_user, c.oid, 'INSERT') AS can_insert,
               has_table_privilege(current_user, c.oid, 'UPDATE') AS can_update,
               has_table_privilege(current_user, c.oid, 'DELETE') AS can_delete,
               has_table_privilege(current_user, c.oid, 'TRUNCATE') AS can_truncate
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname = :table AND c.relkind IN ('r','p')
    '''), {'table': table}).mappings().one()
    assert row['relrowsecurity'] and row['relforcerowsecurity']
    assert not row['owner_member']
    assert row['can_read'] and row['can_insert']
    assert row['can_update'] == (table in UPDATE_TABLES)
    assert not row['can_delete'] and not row['can_truncate']

def test_restricted_application_role(connection):
    row = connection.execute(text('''SELECT rolname, rolsuper, rolbypassrls,
        rolcreatedb, rolcreaterole, rolreplication FROM pg_roles
        WHERE rolname = current_user''')).mappings().one()
    assert row['rolname'] == 'beadit_app'
    assert not any(row[key] for key in ('rolsuper', 'rolbypassrls', 'rolcreatedb',
                                       'rolcreaterole', 'rolreplication'))

def test_migration_heads():
    assert settings.test_admin_database_url, 'Mandatory integration database missing'
    engine = create_engine(settings.test_admin_database_url)
    try:
        with engine.connect() as conn:
            actual = set(conn.execute(text('SELECT version_num FROM alembic_version')).scalars())
        expected = set(ScriptDirectory.from_config(Config('alembic.ini')).get_heads())
        assert expected and actual == expected
    finally:
        engine.dispose()
