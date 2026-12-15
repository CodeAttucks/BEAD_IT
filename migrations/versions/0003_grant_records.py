"""Append-only tenant grant evidence register."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_grant_records"
down_revision = "0002_executive_command_center"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "grant_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"]),
    )
    op.create_index("ix_grant_records_scope", "grant_records", ["tenant_id", "project_id", "id"])
    op.execute("ALTER TABLE grant_records ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE grant_records FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY grant_tenant ON grant_records
        USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
        WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)""")


def downgrade():
    op.drop_table("grant_records")
