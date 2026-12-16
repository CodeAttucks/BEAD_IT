"""Spatial pilot register."""
from alembic import op

revision = "0005_spatial_pilot"
down_revision = "0004_pilot_tasks"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("""CREATE TABLE spatial_assets (
        id uuid PRIMARY KEY, tenant_id uuid NOT NULL, project_id uuid NOT NULL,
        label varchar(200) NOT NULL, kind varchar(20) NOT NULL,
        geom geometry(Geometry,4326) NOT NULL,
        FOREIGN KEY (tenant_id,project_id) REFERENCES projects(tenant_id,id),
        CHECK (ST_IsValid(geom) AND NOT ST_IsEmpty(geom)),
        CHECK ((kind='fiber' AND GeometryType(geom)='LINESTRING') OR
               (kind IN ('bsl','cai','tower') AND GeometryType(geom)='POINT'))
    )""")
    op.execute("CREATE INDEX spatial_assets_geom ON spatial_assets USING gist(geom)")
    op.execute("CREATE INDEX spatial_assets_scope ON spatial_assets(tenant_id,project_id)")
    op.execute("ALTER TABLE spatial_assets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE spatial_assets FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY tenant_scope ON spatial_assets
        USING (tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
        WITH CHECK (tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)""")

def downgrade():
    op.drop_table("spatial_assets")
