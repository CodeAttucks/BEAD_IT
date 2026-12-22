"""Database-backed worker rollback/restart and concurrent-claim acceptance."""
from uuid import uuid4

from sqlalchemy import text

from bead_api.database import SessionLocal
from bead_api.worker import process_one
from test_tenant_api import ADMIN_ENGINE, actor_context, seed_project


def _queue_task(client, tenant_id):
    project_id = uuid4()
    task_id = uuid4()
    seed_project(project_id, tenant_id, "Synthetic worker recovery project")
    response = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        json={"id": str(task_id), "agent": "executive"},
    )
    assert response.status_code == 201
    return project_id, task_id


def test_uncommitted_worker_result_is_recovered_after_process_restart(actor_context):
    client, current = actor_context
    tenant_id = current["actor"].tenant_id
    project_id, task_id = _queue_task(client, tenant_id)

    # Simulate process death before commit: task completion and generated
    # recommendation/audit writes must all roll back.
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

    # A fresh transaction, representing a restarted worker, reclaims the task.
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


def test_concurrent_worker_claim_does_not_duplicate_recommendation(actor_context):
    client, current = actor_context
    tenant_id = current["actor"].tenant_id
    project_id, task_id = _queue_task(client, tenant_id)

    # Hold the first worker's row lock while a second worker polls. SKIP LOCKED
    # must make the second worker return without processing the same task.
    with SessionLocal.begin() as first_session:
        assert process_one(first_session, tenant_id) is True
        with SessionLocal.begin() as second_session:
            assert process_one(second_session, tenant_id) is False

    with ADMIN_ENGINE.connect() as connection:
        task = connection.execute(text("""
            SELECT completed, recommendation_id
            FROM agent_tasks WHERE tenant_id=:tenant AND id=:task
        """), {"tenant": tenant_id, "task": task_id}).one()
        count = connection.execute(text("""
            SELECT count(*) FROM recommendations
            WHERE tenant_id=:tenant AND project_id=:project
        """), {"tenant": tenant_id, "project": project_id}).scalar_one()

    assert task.completed is True
    assert task.recommendation_id is not None
    assert count == 1
