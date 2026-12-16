"""Local migration and least-privilege provisioning."""
import os
import subprocess
import sys
import psycopg
from psycopg import sql

def main():
    url=os.environ["DATABASE_URL"].replace("postgresql+psycopg://","postgresql://",1)
    password=os.environ["APP_DB_PASSWORD"]
    with psycopg.connect(url) as conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='beadit_app'").fetchone():
            conn.execute("CREATE ROLE beadit_app LOGIN")
        conn.execute(sql.SQL("ALTER ROLE beadit_app PASSWORD {}").format(sql.Literal(password)))
    subprocess.run([sys.executable,"-m","alembic","upgrade","head"],check=True)
    with psycopg.connect(url) as conn:
        conn.execute("GRANT USAGE ON SCHEMA public TO beadit_app")
        conn.execute("GRANT SELECT, INSERT ON grant_records, spatial_assets, projects, audit_events, portfolios, programs, work_items, schedule_dependencies, budget_records, contractors, raid_items TO beadit_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE ON commercial_records, agent_tasks, recommendations, change_requests, contractor_performance, contractor_invoices, executive_escalations, kpi_values TO beadit_app")

if __name__=="__main__":
    main()
