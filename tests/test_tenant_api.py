from collections.abc import Iterator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from bead_api.api import app
from bead_api.config import settings
from bead_api.security import Actor, get_current_actor


if not settings.test_admin_database_url:
    raise RuntimeError("TEST_ADMIN_DATABASE_URL is required for PostgreSQL integration tests")

ADMIN_ENGINE = create_engine(settings.test_admin_database_url, pool_pre_ping=True)


@pytest.fixture(autouse=True)
def clean_database() -> Iterator[None]:
    with ADMIN_ENGINE.begin() as connection:
        connection.execute(
            text("TRUNCATE TABLE audit_events, recommendations, projects CASCADE")
        )
    yield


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
