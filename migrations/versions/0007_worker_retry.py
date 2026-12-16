"""Persist bounded worker retries."""
from alembic import op

revision = "0007_worker_retry"
down_revision = "0006_crm_stage"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("ALTER TABLE agent_tasks ADD COLUMN attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3)")
    op.execute("ALTER TABLE agent_tasks ADD COLUMN available_at timestamptz NOT NULL DEFAULT now()")
    op.execute("CREATE INDEX ix_agent_tasks_ready ON agent_tasks (tenant_id, available_at, id) WHERE NOT completed AND attempts < 3")

def downgrade():
    op.execute("DROP INDEX ix_agent_tasks_ready")
    op.execute("ALTER TABLE agent_tasks DROP COLUMN available_at, DROP COLUMN attempts")
