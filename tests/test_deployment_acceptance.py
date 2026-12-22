"""Integrated deployment acceptance tests for spatial, CRM and durable worker paths."""
from uuid import uuid4

from sqlalchemy import text

from bead_api.database import SessionLocal
from bead_api.worker import process_one
from test_tenant_api import ADMIN_ENGINE, actor_context, clean_database, seed_project, synthetic_field_keys


def test_spatial_assets_round_trip_as_bounded_geojson(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic GIS project")
    root = f"/api/v1/projects/{project_id}/spatial-assets"

    tower = client.post(root, json={
        "label": "Synthetic tower",
        "kind": "tower",
        "coordinates": [[-120.31, 47.42]],
    })
    fiber = client.post(root, json={
        "label": "Synthetic fiber segment",
        "kind": "fiber",
        "coordinates": [[-120.31, 47.42], [-120.30, 47.43]],
    })
    assert tower.status_code == 201
    assert fiber.status_code == 201

    visible = client.get(root, params={
        "west": -121, "south": 47, "east": -119, "north": 48,
    })
    assert visible.status_code == 200
    collection = visible.json()
    assert collection["type"] == "FeatureCollection"
    assert {feature["properties"]["kind"] for feature in collection["features"]} == {"tower", "fiber"}
    assert all(feature["geometry"]["type"] in {"Point", "LineString"} for feature in collection["features"])

    outside = client.get(root, params={
        "west": -123, "south": 47, "east": -122, "north": 48,
    })
    assert outside.status_code == 200
    assert outside.json()["features"] == []


def test_spatial_input_rejects_invalid_coordinates_and_degenerate_fiber(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic GIS validation project")
    root = f"/api/v1/projects/{project_id}/spatial-assets"

    invalid_coordinate = client.post(root, json={
        "label": "Out of range",
        "kind": "tower",
        "coordinates": [[181, 47]],
    })
    degenerate_fiber = client.post(root, json={
        "label": "Zero length",
        "kind": "fiber",
        "coordinates": [[-120, 47], [-120, 47]],
    })
    invalid_bbox = client.get(root, params={
        "west": -119, "south": 48, "east": -121, "north": 47,
    })

    assert invalid_coordinate.status_code == 422
    assert degenerate_fiber.status_code == 422
    assert invalid_bbox.status_code == 422


def test_crm_transition_is_validated_optimistic_and_audited(actor_context):
    client, current = actor_context
    project_id = uuid4()
    seed_project(project_id, current["actor"].tenant_id, "Synthetic CRM project")
    created = client.post(
        f"/api/v1/projects/{project_id}/commercial-records",
        json={"kind": "opportunity", "title": "Synthetic opportunity", "notes": "Test only"},
    )
    assert created.status_code == 201
    record_id = created.json()["id"]
    endpoint = f"/api/v1/projects/{project_id}/commercial-records/{record_id}/transition"

    blank_reason = client.post(endpoint, json={
        "expected_stage": "new", "stage": "qualified", "reason": "   ",
    })
    assert blank_reason.status_code == 422

    transitioned = client.post(endpoint, json={
        "expected_stage": "new", "stage": "qualified", "reason": "Evidence reviewed",
    })
    assert transitioned.status_code == 200
    assert transitioned.json()["stage"] == "qualified"

    stale = client.post(endpoint, json={
        "expected_stage": "new", "stage": "lost", "reason": "Stale update",
    })
    invalid = client.post(endpoint, json={
        "expected_stage": "qualified", "stage": "won", "reason": "Skip required stages",
    })
    assert stale.status_code == 409
    assert invalid.status_code == 422

    with ADMIN_ENGINE.connect() as connection:
        event = connection.execute(text("""
            SELECT action, details FROM audit_events
            WHERE resource_id = :id AND action = 'commercial.transitioned'
        """), {"id": record_id}).one()
    assert event.action == "commercial.transitioned"
    assert event.details["from"] == "new"
    assert event.details["to"] == "qualified"
    assert event.details["reason"] == "Evidence reviewed"


def test_persistent_worker_completes_queued_task_with_pending_human_review(actor_context):
    client, current = actor_context
    project_id = uuid4()
    task_id = uuid4()
    tenant_id = current["actor"].tenant_id
    seed_project(project_id, tenant_id, "Synthetic worker project")

    queued = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        json={"id": str(task_id), "agent": "executive"},
    )
    assert queued.status_code == 201

    with SessionLocal.begin() as session:
        assert process_one(session, tenant_id) is True

    tasks = client.get(f"/api/v1/projects/{project_id}/tasks")
    assert tasks.status_code == 200
    task = next(row for row in tasks.json() if row["id"] == str(task_id))
    assert task["completed"] is True
    assert task["attempts"] == 1
    assert task["recommendation_id"] is not None

    with ADMIN_ENGINE.connect() as connection:
        recommendation = connection.execute(text("""
            SELECT status, proposed_by FROM recommendations WHERE id = :id
        """), {"id": task["recommendation_id"]}).one()
    assert recommendation.status == "pending"
    assert recommendation.proposed_by == current["actor"].subject


def test_complete_crm_lifecycle_for_every_record_type(actor_context):
    client, current = actor_context
    project_id = uuid4()
    tenant_id = current["actor"].tenant_id
    seed_project(project_id, tenant_id, "Synthetic full CRM lifecycle")
    lifecycle = {
        "account": [("new", "active"), ("active", "inactive"), ("inactive", "active")],
        "contact": [("new", "engaged"), ("engaged", "inactive"), ("inactive", "engaged")],
        "opportunity": [
            ("new", "qualified"), ("qualified", "proposal"),
            ("proposal", "negotiation"), ("negotiation", "won"),
        ],
        "support_ticket": [
            ("new", "open"), ("open", "resolved"), ("resolved", "closed"),
            ("closed", "open"),
        ],
    }
    expected_events = {}

    for kind, transitions in lifecycle.items():
        created = client.post(
            f"/api/v1/projects/{project_id}/commercial-records",
            json={"kind": kind, "title": f"Synthetic {kind}", "notes": "Lifecycle acceptance"},
        )
        assert created.status_code == 201
        record_id = created.json()["id"]
        expected_events[str(record_id)] = len(transitions)
        endpoint = f"/api/v1/projects/{project_id}/commercial-records/{record_id}/transition"

        for expected, stage in transitions:
            response = client.post(endpoint, json={
                "expected_stage": expected,
                "stage": stage,
                "reason": f"Acceptance evidence for {kind}: {expected} to {stage}",
            })
            assert response.status_code == 200
            assert response.json()["stage"] == stage

        stale = client.post(endpoint, json={
            "expected_stage": "new",
            "stage": transitions[0][1],
            "reason": "Must not overwrite completed lifecycle",
        })
        assert stale.status_code == 409

    listed = client.get(f"/api/v1/projects/{project_id}/commercial-records")
    assert listed.status_code == 200
    assert {row["kind"]: row["stage"] for row in listed.json()} == {
        "account": "active",
        "contact": "engaged",
        "opportunity": "won",
        "support_ticket": "open",
    }

    with ADMIN_ENGINE.connect() as connection:
        counts = connection.execute(text("""
            SELECT resource_id, count(*) AS events
            FROM audit_events
            WHERE tenant_id=:tenant AND action='commercial.transitioned'
            GROUP BY resource_id
        """), {"tenant": tenant_id}).all()
    assert {str(row.resource_id): row.events for row in counts} == expected_events
