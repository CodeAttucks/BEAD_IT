"""Local advisory worker: atomic claims, bounded retries, no external effects."""
import logging
import os
import time
from uuid import UUID

from sqlalchemy import text
from bead_api.database import SessionLocal
from bead_api.models import AuditEvent, Recommendation
from bead_core.pilot import GUIDANCE
from bead_core.evidence import VERSION, evaluate

LOG = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def retry_delay(attempt):
    if not 1 <= attempt <= MAX_ATTEMPTS:
        raise ValueError("Invalid attempt")
    return 5 * 2 ** (attempt - 1)


def process_one(session, tenant):
    session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"), {"tenant": str(tenant)})
    row = session.execute(text("""SELECT id, project_id, kind, created_by, attempts
        FROM agent_tasks WHERE tenant_id=:tenant AND NOT completed
        AND attempts < 3 AND available_at <= now()
        ORDER BY available_at,id LIMIT 1 FOR UPDATE SKIP LOCKED"""), {"tenant": tenant}).first()
    if row is None:
        return False
    attempt = row.attempts + 1
    args = {"tenant": tenant, "id": row.id, "attempt": attempt}
    try:
        with session.begin_nested():
            if row.kind not in GUIDANCE:
                raise ValueError("Unknown advisory agent")
            evidence = session.execute(text("""SELECT id,digest,kind FROM grant_records
                WHERE tenant_id=:tenant AND project_id=:project ORDER BY id LIMIT 50"""),
                {"tenant": tenant, "project": row.project_id}).all()
            item = Recommendation(tenant_id=tenant, project_id=row.project_id,
                source_evidence_ref=";".join(str(e.id) for e in evidence) or "no-evidence",
                model_version=VERSION, rationale=evaluate(row.kind, [e.kind for e in evidence]),
                status="pending", proposed_by=row.created_by)
            session.add(item)
            session.flush()
            session.execute(text("""UPDATE agent_tasks SET completed=true, attempts=:attempt,
                recommendation_id=:rec WHERE tenant_id=:tenant AND id=:id"""), {**args, "rec": item.id})
            session.add(AuditEvent(tenant_id=tenant, actor_subject="pilot-worker",
                action="task.completed", resource_type="agent_task", resource_id=row.id,
                details={"recommendation_id": str(item.id), "initiator": row.created_by,
                         "version": VERSION, "evidence": [str(e.id)+":"+e.digest for e in evidence]}))
            session.flush()
    except Exception:
        session.execute(text("""UPDATE agent_tasks SET attempts=:attempt,
            available_at=now()+make_interval(secs=>:delay)
            WHERE tenant_id=:tenant AND id=:id"""), {**args, "delay": retry_delay(attempt)})
        session.add(AuditEvent(tenant_id=tenant, actor_subject="pilot-worker",
            action="task.failed" if attempt == MAX_ATTEMPTS else "task.retry",
            resource_type="agent_task", resource_id=row.id, details={"attempt": attempt}))
    return True


def main():
    tenants = tuple(UUID(value.strip()) for value in os.environ["PILOT_WORKER_TENANTS"].split(","))
    if not tenants or len(set(tenants)) != len(tenants):
        raise ValueError("Distinct tenant allowlist required")
    while True:
        worked = False
        for tenant in tenants:
            try:
                with SessionLocal.begin() as session:
                    worked = process_one(session, tenant) or worked
            except Exception:
                LOG.warning("Worker transaction rolled back; will retry polling")
                time.sleep(5)
        if not worked:
            time.sleep(2)


if __name__ == "__main__":
    main()
