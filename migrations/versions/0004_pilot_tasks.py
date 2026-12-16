"""Durable tenant-scoped task and commercial registers."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004_pilot_tasks"
down_revision = "0003_grant_records"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("agent_tasks", "commercial_records"):
        op.create_table(table,
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("tenant_id", sa.Uuid(), nullable=False),
            sa.Column("project_id", sa.Uuid(), nullable=False),
            sa.Column("kind", sa.String(40), nullable=False),
            sa.Column("payload", JSONB(), nullable=False),
            sa.Column("created_by", sa.String(255), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"]),
            sa.UniqueConstraint("tenant_id", "project_id", "id"))
    op.execute("ALTER TABLE agent_tasks ADD COLUMN recommendation_id uuid REFERENCES recommendations(id)")
    op.execute("ALTER TABLE agent_tasks ADD COLUMN completed boolean NOT NULL DEFAULT false")
    for table in ("agent_tasks", "commercial_records"):
        op.execute("ALTER TABLE " + table + " ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE " + table + " FORCE ROW LEVEL SECURITY")
        op.execute("CREATE POLICY tenant_scope ON " + table + " USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)")


def downgrade():
    op.drop_table("commercial_records")
    op.drop_table("agent_tasks")
