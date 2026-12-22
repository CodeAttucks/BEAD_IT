"""Database-backed worker rollback/restart recovery acceptance.

The simulated crash occurs after process_one has produced its uncommitted work
but before the transaction commits. A second worker invocation must be able to
claim the same task and commit exactly one recommendation.
"""
from uuid import uuid4

from sqlalchemy import text

from bead_api.database import SessionLocal
from bead_api.worker import process_one
from test_tenant_api import ADMIN_ENGINE, actor_context, seed_project


def test_uncommitted_worker_result_is_recovered_after_process_restart(actor_context):
    client, current = actor_context
    tenant_id = current["actor"].tenant_id
    project_id = uuid4()
    task_id = uuid4()
    seed_project(project_id, tenant_id, "Synthetic worker recovery project")

    queued = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        json={"id": str(task_id), "agent": "executive"},
    )
    assert queued.status_code == 201

    # Simulate process death before commit: the transaction must roll back both
    # the task completion and its recommendation/audit writes.
    try:
        with SessionLocal.begin() as session:
            assert process_one(session, tenant_id) is True
            raise RuntimeError("simulated worker termination before commit")
    except RuntimeError:
        pass

    with ADMIN_ENGINE.connect() as connection:
        state = connection.execute(text("""
            SELECT completed, attempts, recommendation_id
            FROM agent_tasks WHERE tenant_id=:tenant AND id=:task
        """), {"tenant": tenant_id, "task": task_id}).one()
        assert state.completed is False
        assert state.recommendation_id is None

    # A fresh transaction (the restarted worker) safely reclaims and commits.
    with SessionLocal.begin() as session:
        assert process_one(session, tenant_id) is True

    with ADMIN_ENGINE.connect() as connection:
        state = connection.execute(text("""
            SELECT completed, attempts, recommendation_id
            FROM agent_tasks WHERE tenant_id=:tenant AND id=:task
        """), {"tenant": tenant_id, "task": task_id}).one()
        count = connection.execute(text("""
            SELECT count(*) FROM recommendations
            WHERE tenant_id=:tenant AND project_id=:project
        """), {"tenant": tenant_id, "project": project_id}).scalar_one()

    assert state.completed is True
    assert state.attempts == 1
    assert state.recommendation_id is not None
    assert count == 1
