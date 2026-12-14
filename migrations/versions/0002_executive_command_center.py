"""Create Executive Command Center Phase 2 tables.

Revision ID: 0002_executive_command_center
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0002_executive_command_center"
down_revision = "0001_tenant_foundation"
branch_labels = None
depends_on = None


TENANT_TABLES = (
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
)


def _tenant_table(name: str, *columns: sa.Column) -> None:
    op.create_table(name, sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False), *columns)
    op.create_index(f"ix_{name}_tenant_id", name, ["tenant_id"])


def upgrade() -> None:
    op.add_column("projects", sa.Column("portfolio_id", postgresql.UUID(as_uuid=True)))
    op.add_column("projects", sa.Column("program_id", postgresql.UUID(as_uuid=True)))

    _tenant_table(
        "portfolios",
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_unique_constraint("uq_portfolios_tenant_id", "portfolios", ["tenant_id", "id"])

    _tenant_table(
        "programs",
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id", "portfolio_id"], ["portfolios.tenant_id", "portfolios.id"], name="fk_programs_tenant_portfolio"),
    )
    op.create_unique_constraint("uq_programs_tenant_id", "programs", ["tenant_id", "id"])

    op.create_foreign_key("fk_projects_tenant_portfolio", "projects", "portfolios", ["tenant_id", "portfolio_id"], ["tenant_id", "id"])
    op.create_foreign_key("fk_projects_tenant_program", "projects", "programs", ["tenant_id", "program_id"], ["tenant_id", "id"])

    _tenant_table(
        "work_items",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("wbs_code", sa.String(100)),
        sa.Column("baseline_start", sa.DateTime(timezone=True)),
        sa.Column("baseline_finish", sa.DateTime(timezone=True)),
        sa.Column("current_start", sa.DateTime(timezone=True)),
        sa.Column("current_finish", sa.DateTime(timezone=True)),
        sa.Column("percent_complete", sa.Float(), server_default="0", nullable=False),
        sa.Column("duration_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_milestone", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("percent_complete >= 0 AND percent_complete <= 100", name="ck_work_items_percent"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_work_items_tenant_project"),
    )
    op.create_unique_constraint("uq_work_items_tenant_id", "work_items", ["tenant_id", "id"])

    _tenant_table(
        "schedule_dependencies",
        sa.Column("predecessor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("successor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lag_days", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["tenant_id", "predecessor_id"], ["work_items.tenant_id", "work_items.id"], name="fk_dependencies_tenant_predecessor"),
        sa.ForeignKeyConstraint(["tenant_id", "successor_id"], ["work_items.tenant_id", "work_items.id"], name="fk_dependencies_tenant_successor"),
    )
    op.create_check_constraint("ck_schedule_dependencies_distinct", "schedule_dependencies", "predecessor_id <> successor_id")

    _tenant_table(
        "budget_records",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("budget", sa.Float(), nullable=False),
        sa.Column("commitments", sa.Float(), server_default="0", nullable=False),
        sa.Column("actuals", sa.Float(), server_default="0", nullable=False),
        sa.Column("forecast_at_completion", sa.Float(), server_default="0", nullable=False),
        sa.Column("reporting_period", sa.String(20), nullable=False),
        sa.CheckConstraint("budget >= 0 AND commitments >= 0 AND actuals >= 0 AND forecast_at_completion >= 0", name="ck_budget_records_nonnegative"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_budget_tenant_project"),
    )

    _tenant_table(
        "change_requests",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), server_default="draft", nullable=False),
        sa.Column("approved_by", sa.String(255)),
        sa.Column("decision_rationale", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('draft','submitted','approved','rejected')", name="ck_change_requests_status"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_change_requests_tenant_project"),
    )

    _tenant_table(
        "raid_items",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(20), server_default="medium", nullable=False),
        sa.Column("status", sa.String(30), server_default="open", nullable=False),
        sa.Column("owner", sa.String(255)),
        sa.Column("due_date", sa.DateTime(timezone=True)),
        sa.CheckConstraint("item_type IN ('risk','issue','assumption','dependency','decision')", name="ck_raid_items_type"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_raid_items_tenant_project"),
    )

    _tenant_table(
        "contractors",
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("status", sa.String(30), server_default="active", nullable=False),
    )
    op.create_unique_constraint("uq_contractors_tenant_id", "contractors", ["tenant_id", "id"])

    _tenant_table(
        "contractor_performance",
        sa.Column("contractor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reporting_period", sa.String(20), nullable=False),
        sa.Column("score", sa.Float()),
        sa.Column("missing_reason", sa.Text()),
        sa.CheckConstraint("score IS NULL OR (score >= 0 AND score <= 100)", name="ck_contractor_performance_score"),
        sa.ForeignKeyConstraint(["tenant_id", "contractor_id"], ["contractors.tenant_id", "contractors.id"], name="fk_performance_tenant_contractor"),
    )

    _tenant_table(
        "contractor_invoices",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contractor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_number", sa.String(100), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("status", sa.String(30), server_default="received", nullable=False),
        sa.Column("approved_by", sa.String(255)),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("amount >= 0", name="ck_contractor_invoices_amount"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_contractor_invoices_tenant_project"),
        sa.ForeignKeyConstraint(["tenant_id", "contractor_id"], ["contractors.tenant_id", "contractors.id"], name="fk_invoices_tenant_contractor"),
    )

    _tenant_table(
        "executive_escalations",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("status", sa.String(30), server_default="open", nullable=False),
        sa.Column("requested_decision", sa.Text()),
        sa.Column("decided_by", sa.String(255)),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_rationale", sa.Text()),
        sa.CheckConstraint("status IN ('open','approved','rejected','closed')", name="ck_escalations_status"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_executive_escalations_tenant_project"),
    )

    _tenant_table(
        "kpi_values",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("reporting_period", sa.String(20), nullable=False),
        sa.Column("calculation_method", sa.Text(), nullable=False),
        sa.Column("source", sa.String(255), nullable=False),
        sa.Column("numerator", sa.Float()),
        sa.Column("denominator", sa.Float()),
        sa.Column("value", sa.Float()),
        sa.Column("missing_reason", sa.Text()),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("(denominator IS NULL) OR denominator >= 0", name="ck_kpi_values_denominator"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_kpi_values_tenant_project"),
    )

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation_{table} ON {table}
            USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
            """
        )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'beadit_app') THEN
                GRANT SELECT, INSERT ON portfolios, programs, work_items, schedule_dependencies, budget_records, contractors, raid_items TO beadit_app;
                GRANT SELECT, INSERT, UPDATE ON change_requests, contractor_performance, contractor_invoices, executive_escalations, kpi_values TO beadit_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_constraint("fk_projects_tenant_program", "projects", type_="foreignkey")
    op.drop_constraint("fk_projects_tenant_portfolio", "projects", type_="foreignkey")
    op.drop_column("projects", "program_id")
    op.drop_column("projects", "portfolio_id")
    for table in reversed(TENANT_TABLES):
        op.execute(f"DROP POLICY tenant_isolation_{table} ON {table}")
    for table in reversed(TENANT_TABLES):
        op.drop_index(f"ix_{table}_tenant_id", table_name=table)
        op.drop_table(table)
