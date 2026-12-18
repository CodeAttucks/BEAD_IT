"""Exercise two real database projects with independent synthetic actors."""
from uuid import uuid4
from test_tenant_api import actor_context, clean_database, synthetic_field_keys, seed_project
from bead_api.security import Actor

def test_two_populated_tenants(actor_context):
    client, current = actor_context
    first = current["actor"]
    second = Actor(subject="second-manager", tenant_id=uuid4(), roles=frozenset({"program_manager"}), actor_type="human")
    projects = [uuid4(), uuid4()]
    for actor, project, marker in zip((first, second), projects, ("alpha", "beta")):
        current["actor"] = actor
        seed_project(project, actor.tenant_id, marker)
        path = f"/api/v1/projects/{project}"
        assert client.post(path+"/commercial-records",json={"kind":"opportunity","title":marker,"notes":marker}).status_code == 201
        assert client.post(path+"/grant-records",json={"kind":"evidence","reference":marker,"description":marker,"source_reference":"fixture"}).status_code == 201
    for i, actor in enumerate((first, second)):
        current["actor"] = actor
        own = f"/api/v1/projects/{projects[i]}"
        other = f"/api/v1/projects/{projects[1-i]}"
        marker = ("alpha","beta")[i]
        for endpoint, field in (("commercial-records","title"),("grant-records","reference")):
            response = client.get(own+"/"+endpoint)
            assert response.status_code == 200
            assert [row["payload"][field] for row in response.json()] == [marker]
            assert client.get(other+"/"+endpoint).status_code == 404
        assert client.post(other+"/commercial-records",json={"kind":"opportunity","title":"denied","notes":"denied"}).status_code == 404
