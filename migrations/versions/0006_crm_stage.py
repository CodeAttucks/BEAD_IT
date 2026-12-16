"""Add durable CRM lifecycle stage."""
from alembic import op

revision = "0006_crm_stage"
down_revision = "0005_spatial_pilot"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("ALTER TABLE commercial_records ADD COLUMN stage varchar(30) NOT NULL DEFAULT 'new'")

def downgrade():
    op.drop_column("commercial_records", "stage")
