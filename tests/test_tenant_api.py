from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from bead_api.api import app
from bead_api.config import settings
from bead_api.database import get_tenant_session
from bead_api.security import Actor, get_current_actor


if not settings.test_admin_database_url:
    raise RuntimeError("TEST_ADMIN_DATABASE_URL is required for PostgreSQL integration tests")

ADMIN_ENGINE = create_engine(settings.test_admin_database_url, pool_pre_ping=True)


@pytest.fixture(autouse=True)
def clean_database() -> Iterator[None]:
    with ADMIN_ENGINE.begin() as connection:
        connection.execute(
            text(
                """
                TRUNCATE TABLE
                    spatial_assets,
                    agent_tasks,
                    commercial_records,
                    grant_records,
                    audit_events,
                    recommendations,
                    kpi_values,
                    executive_escalations,
                    contractor_invoices,
                    contractor_performance,
                    contractors,
                    raid_items,
                    change_requests,
                    budget_records,
                    schedule_dependencies,
                    work_items,
                    projects,
                    programs,
                    portfolios
                CASCADE
                """
            )
        )
    yield


@pytest.fixture(autouse=True)
def synthetic_field_keys(monkeypatch):
    import base64, json, secrets
    monkeypatch.setenv('PILOT_FIELD_KEYS', json.dumps({'test': base64.b64encode(secrets.token_bytes(32)).decode()}))
    monkeypatch.setenv('PILOT_FIELD_KEY_VERSION', 'test')


@pytest.fixture
def actor_context():
    current = {
        "actor": Actor(
            subject="program-manager-1",
            tenant_id=uuid4(),
            roles=frozenset({"program_manager", "viewer"}),
            actor_type="human",
        )
    }
    app.dependency_overrides[get_current_actor] = lambda: current["actor"]
    with TestClient(app) as client:
        yield client, current
    app.dependency_overrides.clear()


def seed_project(project_id: UUID, tenant_id: UUID, name: str) -> None:
    with ADMIN_ENGINE.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO projects (id, tenant_id, name)
                VALUES (:id, :tenant_id, :name)
                """
            ),
            {"id": project_id, "tenant_id": tenant_id, "name": name},
        )


def create_pending_recommendation(client, current, evidence_ref: str) -> str:
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Tenant A project")
    response = client.post(
        "/api/v1/recommendations",
        json={
            "project_id": str(project_id),
            "source_evidence_ref": evidence_ref,
            "model_version": "rule-engine-0.1",
            "rationale": "Synthetic recommendation rationale",
        },
    )
    assert response.status_code == 201
    current["actor"] = Actor(
        subject="independent-approver-1",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"approver"}),
        actor_type="human",
    )
    return response.json()["id"]


def assert_recommendation_is_pending_without_approval_event(
    recommendation_id: str,
) -> None:
    with ADMIN_ENGINE.connect() as connection:
        recommendation = connection.execute(
            text(
                """
                SELECT status, reviewed_by, decision_rationale
                FROM recommendations
                WHERE id = :id
                """
            ),
            {"id": recommendation_id},
        ).one()
        approval_events = connection.execute(
            text(
                """
                SELECT count(*)
                FROM audit_events
                WHERE resource_id = :id AND action = 'recommendation.approved'
                """
            ),
            {"id": recommendation_id},
        ).scalar_one()

    assert recommendation.status == "pending"
    assert recommendation.reviewed_by is None
    assert recommendation.decision_rationale is None
    assert approval_events == 0


def test_rls_hides_rows_when_tenant_context_is_not_set():
    tenant_id = uuid4()
    seed_project(uuid4(), tenant_id, "Tenant A project")

    app_engine = create_engine(settings.database_url)
    try:
        with app_engine.connect() as connection:
            rows = connection.execute(text("SELECT name FROM projects")).all()
    finally:
        app_engine.dispose()

    assert rows == []


def test_project_list_cannot_read_another_tenant(actor_context):
    client, current = actor_context
    own_project_id = uuid4()
    seed_project(own_project_id, current["actor"].tenant_id, "Own project")
    seed_project(uuid4(), uuid4(), "Other tenant project")

    response = client.get("/api/v1/projects")

    assert response.status_code == 200
    assert [project["name"] for project in response.json()] == ["Own project"]


def test_project_list_requires_an_authorized_role(actor_context):
    client, current = actor_context
    current["actor"] = Actor(
        subject="unprivileged-user",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"billing_viewer"}),
        actor_type="human",
    )

    response = client.get("/api/v1/projects")

    assert response.status_code == 403


def test_project_creation_rejects_viewer_without_audit_or_write(actor_context):
    client, current = actor_context
    tenant = current["actor"].tenant_id
    current["actor"] = Actor(
        subject="synthetic-viewer",
        tenant_id=tenant,
        roles=frozenset({"viewer"}),
        actor_type="human",
    )
    response = client.post("/api/v1/projects", json={"name": "Denied synthetic project"})
    assert response.status_code == 403
    with ADMIN_ENGINE.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM projects WHERE tenant_id=:tenant"), {"tenant": tenant}).scalar_one() == 0
        assert connection.execute(text("SELECT count(*) FROM audit_events WHERE tenant_id=:tenant AND action='project.created'"), {"tenant": tenant}).scalar_one() == 0


def test_project_creation_is_tenant_scoped_and_audited(actor_context):
    client, current = actor_context

    response = client.post("/api/v1/projects", json={"name": "New project"})

    assert response.status_code == 201
    project_id = response.json()["id"]
    with ADMIN_ENGINE.connect() as connection:
        project = connection.execute(
            text("SELECT tenant_id FROM projects WHERE id = :id"),
            {"id": project_id},
        ).one()
        event = connection.execute(
            text(
                """
                SELECT actor_subject, action, details
                FROM audit_events
                WHERE resource_id = :id
                """
            ),
            {"id": project_id},
        ).one()
    assert str(project.tenant_id) == str(current["actor"].tenant_id)
    assert event.actor_subject == current["actor"].subject
    assert event.action == "project.created"
    assert event.details["name"] == "New project"


def test_recommendation_requires_tenant_owned_project(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, uuid4(), "Different tenant")

    response = client.post(
        "/api/v1/recommendations",
        json={
            "project_id": str(project_id),
            "source_evidence_ref": "evidence-001",
            "model_version": "rule-engine-0.1",
            "rationale": "Synthetic test recommendation",
        },
    )

    assert response.status_code == 404


def test_recommendation_needs_distinct_human_approver_and_audit(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Tenant A project")

    created = client.post(
        "/api/v1/recommendations",
        json={
            "project_id": str(project_id),
            "source_evidence_ref": "synthetic-evidence-001",
            "model_version": "rule-engine-0.1",
            "rationale": "Synthetic recommendation rationale",
        },
    )
    assert created.status_code == 201
    recommendation_id = created.json()["id"]
    decision = {
        "decision": "approved",
        "rationale": "Reviewed against synthetic evidence",
    }
    current["actor"] = Actor(
        subject="program-manager-1",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"approver"}),
        actor_type="human",
    )

    response = client.post(
        f"/api/v1/recommendations/{recommendation_id}/decision",
        json=decision,
    )
    assert response.status_code == 403

    current["actor"] = Actor(
        subject="independent-approver-1",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"approver"}),
        actor_type="human",
    )
    response = client.post(
        f"/api/v1/recommendations/{recommendation_id}/decision",
        json=decision,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["reviewed_by"] == "independent-approver-1"
    with ADMIN_ENGINE.connect() as connection:
        event = connection.execute(
            text(
                """
                SELECT actor_subject, action, details
                FROM audit_events
                WHERE resource_id = :id AND action = 'recommendation.approved'
                """
            ),
            {"id": recommendation_id},
        ).one()
    assert event.actor_subject == "independent-approver-1"
    assert event.details["rationale"] == decision["rationale"]


def test_concurrent_decision_observes_committed_status(actor_context, monkeypatch):
    client, current = actor_context
    recommendation_id = create_pending_recommendation(
        client, current, "synthetic-evidence-concurrent"
    )
    recommendation_id = str(recommendation_id)
    tenant_id = current["actor"].tenant_id

    connection = ADMIN_ENGINE.connect()
    transaction = connection.begin()
    connection.execute(
        text("SELECT id FROM recommendations WHERE id = :id FOR UPDATE"),
        {"id": recommendation_id},
    ).one()

    select_started = Event()
    select_completed = Event()
    original_scalar = Session.scalar

    def observe_decision_select(session, statement, *args, **kwargs):
        if "recommendations" in str(statement).lower():
            select_started.set()
            result = original_scalar(session, statement, *args, **kwargs)
            select_completed.set()
            return result
        return original_scalar(session, statement, *args, **kwargs)

    monkeypatch.setattr(Session, "scalar", observe_decision_select)

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            response_future = executor.submit(
                client.post,
                f"/api/v1/recommendations/{recommendation_id}/decision",
                json={
                    "decision": "approved",
                    "rationale": "Competing synthetic approval",
                },
            )
            query_started = select_started.wait(timeout=5)
            query_completed_while_locked = (
                select_completed.wait(timeout=0.2) if query_started else False
            )

            connection.execute(
                text(
                    """
                    UPDATE recommendations
                    SET status = 'rejected',
                        reviewed_by = :subject,
                        decision_rationale = :rationale,
                        reviewed_at = now()
                    WHERE id = :id
                    """
                ),
                {
                    "id": recommendation_id,
                    "subject": "competing-approver",
                    "rationale": "Competing synthetic rejection",
                },
            )
            connection.execute(
                text(
                    """
                    INSERT INTO audit_events (
                        id,
                        tenant_id,
                        actor_subject,
                        action,
                        resource_type,
                        resource_id,
                        details
                    )
                    VALUES (
                        :event_id,
                        :tenant_id,
                        :subject,
                        'recommendation.rejected',
                        'recommendation',
                        :id,
                        CAST(:details AS jsonb)
                    )
                    """
                ),
                {
                    "event_id": uuid4(),
                    "tenant_id": str(tenant_id),
                    "subject": "competing-approver",
                    "id": recommendation_id,
                    "details": '{"rationale":"Competing synthetic rejection"}',
                },
            )
            transaction.commit()
            response = response_future.result(timeout=10)
    finally:
        if transaction.is_active:
            transaction.rollback()
        connection.close()

    assert query_started
    assert not query_completed_while_locked
    assert response.status_code == 409
    with ADMIN_ENGINE.connect() as verify_connection:
        recommendation = verify_connection.execute(
            text(
                """
                SELECT status, reviewed_by
                FROM recommendations
                WHERE id = :id
                """
            ),
            {"id": recommendation_id},
        ).one()
        events = verify_connection.execute(
            text(
                """
                SELECT actor_subject, action
                FROM audit_events
                WHERE resource_id = :id
                  AND action IN (
                      'recommendation.approved',
                      'recommendation.rejected'
                  )
                """
            ),
            {"id": recommendation_id},
        ).all()
    assert recommendation.status == "rejected"
    assert recommendation.reviewed_by == "competing-approver"
    assert [(event.actor_subject, event.action) for event in events] == [
        ("competing-approver", "recommendation.rejected")
    ]


def test_decision_rejects_nul_rationale_without_approval_or_audit(actor_context):
    client, current = actor_context
    recommendation_id = create_pending_recommendation(
        client, current, "synthetic-evidence-002"
    )

    response = client.post(
        f"/api/v1/recommendations/{recommendation_id}/decision",
        json={"decision": "approved", "rationale": "Invalid\x00rationale"},
    )

    assert response.status_code == 422
    assert_recommendation_is_pending_without_approval_event(recommendation_id)


def test_transaction_cleanup_failure_does_not_return_success(actor_context):
    client, current = actor_context
    recommendation_id = create_pending_recommendation(
        client, current, "synthetic-evidence-003"
    )

    def fail_transaction_cleanup():
        dependency = get_tenant_session(current["actor"])
        session = next(dependency)
        yield session
        dependency.throw(RuntimeError("simulated transaction commit failure"))

    app.dependency_overrides[get_tenant_session] = fail_transaction_cleanup
    try:
        with TestClient(app, raise_server_exceptions=False) as failure_client:
            response = failure_client.post(
                f"/api/v1/recommendations/{recommendation_id}/decision",
                json={
                    "decision": "approved",
                    "rationale": "Valid approval rationale",
                },
            )
    finally:
        app.dependency_overrides.pop(get_tenant_session, None)

    assert response.status_code == 500
    assert_recommendation_is_pending_without_approval_event(recommendation_id)


def test_non_human_identity_cannot_decide_recommendation(actor_context):
    client, current = actor_context
    current["actor"] = Actor(
        subject="automation-agent",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"approver"}),
        actor_type="service",
    )

    response = client.post(
        f"/api/v1/recommendations/{uuid4()}/decision",
        json={"decision": "approved", "rationale": "automated"},
    )

    assert response.status_code == 403


def test_phase2_cross_tenant_work_item_is_denied(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, uuid4(), "Other tenant project")

    response = client.post(
        "/api/v1/work-items",
        json={"project_id": str(project_id), "name": "Unauthorized synthetic work"},
    )

    assert response.status_code == 404


def test_phase2_cycle_rejection(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic project")
    first = client.post(
        "/api/v1/work-items",
        json={"project_id": str(project_id), "name": "A", "duration_days": 1},
    )
    second = client.post(
        "/api/v1/work-items",
        json={"project_id": str(project_id), "name": "B", "duration_days": 1},
    )
    assert first.status_code == 201
    assert second.status_code == 201

    forward = client.post(
        "/api/v1/schedule-dependencies",
        json={
            "predecessor_id": first.json()["id"],
            "successor_id": second.json()["id"],
        },
    )
    reverse = client.post(
        "/api/v1/schedule-dependencies",
        json={
            "predecessor_id": second.json()["id"],
            "successor_id": first.json()["id"],
        },
    )

    assert forward.status_code == 201
    assert reverse.status_code == 422
    assert reverse.json()["detail"] == "Circular dependencies are not permitted"


def test_phase2_kpi_missing_denominator_is_not_zero(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic project")

    response = client.post(
        "/api/v1/kpis",
        json={
            "project_id": str(project_id),
            "code": "availability",
            "reporting_period": "2026-Q4",
            "calculation_method": "available_minutes / scheduled_minutes",
            "source": "synthetic-observability",
            "numerator": 100,
            "denominator": None,
            "missing_reason": "Scheduled minutes unavailable",
        },
    )

    assert response.status_code == 201
    assert response.json()["value"] is None
    assert response.json()["missing_reason"] == "Scheduled minutes unavailable"


def test_phase2_export_requires_export_role(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic project")
    current["actor"] = Actor(
        subject="viewer",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"viewer"}),
        actor_type="human",
    )

    response = client.get(f"/api/v1/projects/{project_id}/export?format=json")

    assert response.status_code == 403


def test_phase2_viewer_cannot_modify_change_raid_budget_or_escalation(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic project")
    current["actor"] = Actor(
        subject="viewer",
        tenant_id=current["actor"].tenant_id,
        roles=frozenset({"viewer"}),
        actor_type="human",
    )

    requests = [
        ("/api/v1/change-requests", {"project_id": str(project_id), "title": "Denied change", "description": "Synthetic"}),
        ("/api/v1/raid", {"project_id": str(project_id), "item_type": "risk", "title": "Denied risk", "description": "Synthetic"}),
        ("/api/v1/budgets", {"project_id": str(project_id), "category": "Construction", "budget": 100, "reporting_period": "2026-Q4"}),
        ("/api/v1/escalations", {"project_id": str(project_id), "title": "Denied escalation", "rationale": "Synthetic", "severity": "high"}),
    ]

    for path, payload in requests:
        response = client.post(path, json=payload)
        assert response.status_code == 403


def test_phase2_project_foreign_keys_reject_cross_tenant_project_owner():
    foreign_project_id = uuid4()
    foreign_tenant_id = uuid4()
    current_tenant_id = uuid4()
    seed_project(foreign_project_id, foreign_tenant_id, "Foreign project")

    app_engine = create_engine(settings.database_url)
    try:
        with app_engine.begin() as connection:
            connection.execute(
                text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
                {"tenant_id": str(current_tenant_id)},
            )
            with pytest.raises(DBAPIError):
                connection.execute(
                    text(
                        """
                        INSERT INTO kpi_values (
                            id,
                            tenant_id,
                            project_id,
                            code,
                            reporting_period,
                            calculation_method,
                            source,
                            numerator,
                            denominator,
                            value,
                            missing_reason
                        )
                        VALUES (
                            :id,
                            :tenant_id,
                            :project_id,
                            'availability',
                            '2026-Q4',
                            'available_minutes / scheduled_minutes',
                            'synthetic-observability',
                            NULL,
                            NULL,
                            NULL,
                            'Synthetic missing value'
                        )
                        """
                    ),
                    {
                        "id": uuid4(),
                        "tenant_id": str(current_tenant_id),
                        "project_id": str(foreign_project_id),
                    },
                )
    finally:
        app_engine.dispose()


def test_phase2_cross_tenant_budget_and_raid_are_denied(actor_context):
    client, current = actor_context
    foreign_project_id = uuid4()
    seed_project(foreign_project_id, uuid4(), "Foreign project")

    budget = client.post(
        "/api/v1/budgets",
        json={"project_id": str(foreign_project_id), "category": "Construction", "budget": 100, "reporting_period": "2026-Q4"},
    )
    raid = client.post(
        "/api/v1/raid",
        json={"project_id": str(foreign_project_id), "item_type": "risk", "title": "Foreign risk", "description": "Synthetic"},
    )

    assert budget.status_code == 404
    assert raid.status_code == 404


def test_phase2_zero_denominator_is_missing_with_or_without_numerator(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic project")

    with_numerator = client.post(
        "/api/v1/kpis",
        json={
            "project_id": str(project_id),
            "code": "availability",
            "reporting_period": "2026-Q4",
            "calculation_method": "available_minutes / scheduled_minutes",
            "source": "synthetic-observability",
            "numerator": 100,
            "denominator": 0,
        },
    )
    without_numerator = client.post(
        "/api/v1/kpis",
        json={
            "project_id": str(project_id),
            "code": "mttr",
            "reporting_period": "2026-Q4",
            "calculation_method": "repair_minutes / incidents",
            "source": "synthetic-observability",
            "numerator": None,
            "denominator": 0,
        },
    )

    assert with_numerator.status_code == 201
    assert with_numerator.json()["value"] is None
    assert with_numerator.json()["missing_reason"] == "KPI denominator is zero"
    assert without_numerator.status_code == 201
    assert without_numerator.json()["value"] is None
    assert without_numerator.json()["missing_reason"] == "KPI denominator is zero"


def test_phase2_application_role_has_insert_only_or_required_update_privileges():
    insert_tables = (
        "portfolios",
        "programs",
        "work_items",
        "schedule_dependencies",
        "budget_records",
        "contractors",
        "raid_items",
    )
    update_tables = (
        "change_requests",
        "contractor_performance",
        "contractor_invoices",
        "executive_escalations",
        "kpi_values",
    )
    with ADMIN_ENGINE.connect() as connection:
        for table_name in insert_tables:
            assert connection.execute(
                text(
                    """
                    SELECT has_table_privilege(
                        'beadit_app',
                        :table_name,
                        'INSERT'
                    )
                    """
                ),
                {"table_name": table_name},
            ).scalar_one()
        for table_name in update_tables:
            assert connection.execute(
                text(
                    """
                    SELECT has_table_privilege(
                        'beadit_app',
                        :table_name,
                        'UPDATE'
                    )
                    """
                ),
                {"table_name": table_name},
            ).scalar_one()


def test_audit_events_are_immutable():
    tenant_id = uuid4()
    event_id = uuid4()
    with ADMIN_ENGINE.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO audit_events
                    (id, tenant_id, actor_subject, action, resource_type,
                     resource_id, details)
                VALUES
                    (:id, :tenant_id, 'test-user', 'test.created', 'test',
                     :resource_id, '{}'::jsonb)
                """
            ),
            {
                "id": event_id,
                "tenant_id": tenant_id,
                "resource_id": uuid4(),
            },
        )

    with pytest.raises(DBAPIError, match="audit events are immutable"):
        with ADMIN_ENGINE.begin() as connection:
            connection.execute(
                text("UPDATE audit_events SET action = 'tampered' WHERE id = :id"),
                {"id": event_id},
            )


def test_rls_rejects_writes_without_tenant_context():
    app_engine = create_engine(settings.database_url)
    try:
        with pytest.raises(DBAPIError, match="row-level security"):
            with app_engine.begin() as connection:
                connection.execute(
                    text(
                        """
                        INSERT INTO projects (id, tenant_id, name)
                        VALUES (:id, :tenant_id, 'unauthorized')
                        """
                    ),
                    {"id": uuid4(), "tenant_id": uuid4()},
                )
    finally:
        app_engine.dispose()


def test_security_pagination_bounds(actor_context):
    client, current = actor_context
    for i in range(3):
        seed_project(uuid4(), current["actor"].tenant_id, f"Synthetic {i}")
    first = client.get("/api/v1/projects?limit=1")
    second = client.get("/api/v1/projects?limit=1&offset=1")
    assert first.status_code == second.status_code == 200
    assert len(first.json()) == len(second.json()) == 1
    assert first.json()[0]["id"] != second.json()[0]["id"]
    assert client.get("/api/v1/projects?limit=501").status_code == 422


def test_concurrent_dependency_cycle_is_rejected(actor_context):
    from threading import Barrier
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic graph")
    ids = []
    for name in ("A", "B"):
        response = client.post("/api/v1/work-items", json={
            "project_id": str(project_id), "name": name, "duration_days": 1
        })
        assert response.status_code == 201
        ids.append(response.json()["id"])
    barrier = Barrier(2)

    def submit(a, b):
        barrier.wait(timeout=5)
        return client.post("/api/v1/schedule-dependencies", json={
            "predecessor_id": a, "successor_id": b
        }).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(submit, ids[0], ids[1])
        second = executor.submit(submit, ids[1], ids[0])
        assert sorted([first.result(timeout=15), second.result(timeout=15)]) == [201, 422]
    with ADMIN_ENGINE.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM schedule_dependencies")).scalar_one() == 1
        assert connection.execute(text(
            "SELECT count(*) FROM audit_events WHERE action = 'schedule_dependency.created'"
        )).scalar_one() == 1


def test_grant_register_tenant_boundary(actor_context):
    client, current = actor_context
    project = uuid4()
    seed_project(project, current["actor"].tenant_id, "Synthetic grant")
    url = f"/api/v1/projects/{project}/grant-records"
    payload = {"kind": "evidence", "reference": "SYN-1", "description": "Synthetic evidence", "source_reference": "fixture:1"}
    response = client.post(url, json=payload)
    assert response.status_code == 201
    assert len(response.json()["digest"]) == 64
    assert len(client.get(url).json()) == 1
    current["actor"] = Actor(subject="other", tenant_id=uuid4(), roles=frozenset({"program_manager"}), actor_type="human")
    assert client.get(url).status_code == 404
    assert client.post(url, json=payload).status_code == 404


def test_durable_task_and_commercial_isolation(actor_context):
    client, current = actor_context
    project = uuid4()
    seed_project(project, current["actor"].tenant_id, "Synthetic pilot")
    base = f"/api/v1/projects/{project}"
    task = {"id": str(uuid4()), "agent": "financial"}
    assert client.post(base + "/tasks", json=task).status_code == 201
    assert client.post(base + "/tasks", json=task).status_code == 201
    url = base + "/tasks/" + task["id"] + "/execute"
    first = client.post(url)
    assert first.status_code == 200, first.text
    assert client.post(url).json() == first.json()
    record = {"kind": "account", "title": "Synthetic account", "notes": "Fixture"}
    assert client.post(base + "/commercial-records", json=record).status_code == 201
    assert len(client.get(base + "/commercial-records").json()) == 1
    current["actor"] = Actor(subject="other", tenant_id=uuid4(),
        roles=frozenset({"program_manager"}), actor_type="human")
    assert client.post(url).status_code == 404
    assert client.get(base + "/commercial-records").status_code == 404


def test_spatial_pilot_scope(actor_context):
    client,current=actor_context
    project=uuid4()
    seed_project(project,current["actor"].tenant_id,"Synthetic GIS")
    url=f"/api/v1/projects/{project}/spatial-assets"
    assert client.post(url,json={"label":"Synthetic tower","kind":"tower","coordinates":[[-120,47]]}).status_code==201
    assert client.post(url,json={"label":"Invalid","kind":"tower","coordinates":[[181,47]]}).status_code==422
    assert len(client.get(url).json()["features"])==1
    assert client.get(url,params={"west":0,"east":10}).json()["features"]==[]
    current["actor"]=Actor(subject="other",tenant_id=uuid4(),roles=frozenset({"viewer"}),actor_type="human")
    assert client.get(url).status_code==404


def test_commercial_stage_lifecycle(actor_context):
    client, current = actor_context
    project = uuid4()
    seed_project(project, current["actor"].tenant_id, "Synthetic CRM lifecycle")
    url = f"/api/v1/projects/{project}/commercial-records"
    record = client.post(url, json={"kind":"opportunity","title":"Synthetic carrier","notes":"Demo"})
    assert record.status_code == 201
    transition = url + "/" + record.json()["id"] + "/transition"
    change = {"expected_stage":"new","stage":"qualified","reason":"Synthetic qualification"}
    assert client.post(transition, json=change).status_code == 200
    assert client.post(transition, json=change).status_code == 409
    assert client.post(transition, json={**change,"expected_stage":"qualified","stage":"won"}).status_code == 422
    assert client.get(url).json()[0]["stage"] == "qualified"
    current["actor"] = Actor(subject="other",tenant_id=uuid4(),roles=frozenset({"program_manager"}),actor_type="human")
    assert client.post(transition,json=change).status_code == 404


def test_project_recommendation_register_and_review_lifecycle(actor_context):
    client, current = actor_context
    tenant = current["actor"].tenant_id
    project, sibling, foreign = uuid4(), uuid4(), uuid4()
    seed_project(project, tenant, "Review project")
    seed_project(sibling, tenant, "Sibling project")
    seed_project(foreign, uuid4(), "Foreign project")
    def propose(pid):
        response = client.post("/api/v1/recommendations", json={
            "project_id": str(pid), "source_evidence_ref": "synthetic-evidence",
            "model_version": "test-1", "rationale": "Synthetic review"})
        assert response.status_code == 201
        return response.json()["id"]
    first, second = propose(project), propose(project)
    propose(sibling)
    path = f"/api/v1/projects/{project}/recommendations"
    listed = client.get(path)
    assert listed.status_code == 200
    assert {r["id"] for r in listed.json()} == {first, second}
    assert listed.json()[0]["source_evidence_ref"] == "synthetic-evidence"
    assert len(client.get(path + "?limit=1").json()) == 1
    assert client.get(path + "?limit=501").status_code == 422
    assert client.get(f"/api/v1/projects/{foreign}/recommendations").status_code == 404
    decision_path = f"/api/v1/recommendations/{first}/decision"
    payload = {"decision": "rejected", "rationale": "Independent synthetic review"}
    assert client.post(decision_path, json=payload).status_code == 403
    current["actor"] = Actor(subject="independent-reviewer", tenant_id=tenant,
                             roles=frozenset({"approver"}), actor_type="human")
    response = client.post(decision_path, json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert client.post(decision_path, json=payload).status_code == 409
    approved = client.post(f"/api/v1/recommendations/{second}/decision",
                           json={"decision": "approved", "rationale": "Independent approval"})
    assert approved.status_code == 200
    assert {r["status"] for r in client.get(path).json()} == {"approved", "rejected"}
    with ADMIN_ENGINE.connect() as connection:
        events = connection.execute(text(
            "SELECT action FROM audit_events WHERE resource_id=:id AND action='recommendation.rejected'"
        ), {"id": first}).all()
    assert len(events) == 1
    current["actor"] = Actor(subject="foreign-reviewer", tenant_id=uuid4(),
                             roles=frozenset({"approver"}), actor_type="human")
    assert client.get(path).status_code == 404
    assert client.post(decision_path, json=payload).status_code == 404


@pytest.mark.parametrize("endpoint,body,table", [
    ("grant-records", {"kind":"evidence","reference":"synthetic","description":"private-marker","source_reference":"fixture"}, "grant_records"),
    ("commercial-records", {"kind":"opportunity","title":"synthetic","notes":"private-marker"}, "commercial_records"),
])
def test_persisted_payload_encryption(actor_context, endpoint, body, table, monkeypatch):
    client, current = actor_context
    project = uuid4()
    seed_project(project, current["actor"].tenant_id, "Synthetic")
    path = f"/api/v1/projects/{project}/{endpoint}"
    response = client.post(path, json=body)
    assert response.status_code == 201
    with ADMIN_ENGINE.connect() as conn:
        stored = conn.execute(text("SELECT payload FROM " + table + " WHERE id=:id"), {"id":response.json()["id"]}).scalar_one()
    assert set(stored) == {"encrypted_payload"}
    assert "private-marker" not in str(stored)
    result = client.get(path)
    assert result.status_code == 200
    assert all(result.json()[0]["payload"][k] == v for k,v in body.items())
    monkeypatch.delenv("PILOT_FIELD_KEYS")
    assert client.post(path, json=body).status_code == 503
    assert client.get(path).status_code == 503
