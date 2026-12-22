from deployment.realm import TENANTS, realm


def test_local_keycloak_realm_uses_pkce_and_short_lived_tokens():
    config = realm(["A" * 40, "B" * 40])
    client = next(item for item in config["clients"] if item["clientId"] == "beadit-pilot")
    assert config["accessTokenLifespan"] <= 300
    assert client["publicClient"] is True
    assert client["standardFlowEnabled"] is True
    assert client["directAccessGrantsEnabled"] is False
    assert client["implicitFlowEnabled"] is False
    assert client["attributes"]["pkce.code.challenge.method"] == "S256"
    assert client["redirectUris"] == ["http://localhost:3000/pilot"]


def test_local_keycloak_realm_maps_two_distinct_synthetic_tenants_and_audience():
    config = realm(["A" * 40, "B" * 40])
    users = config["users"]
    assert len(users) == 2
    assert {user["attributes"]["tenant_id"][0] for user in users} == set(TENANTS)
    assert all(user["attributes"]["actor_type"] == ["human"] for user in users)
    assert users[0]["credentials"][0]["value"] != users[1]["credentials"][0]["value"]
    client = next(item for item in config["clients"] if item["clientId"] == "beadit-pilot")
    audience = next(mapper for mapper in client["protocolMappers"] if mapper["name"] == "api audience")
    assert audience["config"]["included.custom.audience"] == "beadit-api"


def test_local_keycloak_realm_rejects_weak_or_reused_pilot_passwords():
    import pytest

    with pytest.raises(ValueError):
        realm(["short", "B" * 40])
    with pytest.raises(ValueError):
        realm(["A" * 40, "A" * 40])
