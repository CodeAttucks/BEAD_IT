import base64
import hashlib
import json
import secrets
import tempfile
from pathlib import Path
from deployment.realm import TENANTS, HASH_ITERATIONS, realm, write_realm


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
    assert users[0]["credentials"][0]["secretData"] != users[1]["credentials"][0]["secretData"]
    client = next(item for item in config["clients"] if item["clientId"] == "beadit-pilot")
    audience = next(mapper for mapper in client["protocolMappers"] if mapper["name"] == "api audience")
    assert audience["config"]["included.custom.audience"] == "beadit-api"


def test_local_keycloak_realm_rejects_weak_or_reused_pilot_passwords():
    import pytest

    with pytest.raises(ValueError):
        realm(["short", "B" * 40])
    with pytest.raises(ValueError):
        realm(["A" * 40, "A" * 40])

def test_import_only_contains_salted_verifiers_and_replaces_plaintext():
    generated = [secrets.token_hex(32), secrets.token_hex(32)]
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "beadit-realm.json"
        # Synthetic historical layout only; never use actual live credentials.
        target.write_text(json.dumps({"credentials": [{"value": generated[0]}]}))
        write_realm(target, generated)
        serialized = target.read_text()
        assert all(value not in serialized for value in generated)
        assert target.stat().st_mode & 0o077 == 0
        data = json.loads(serialized)
        salts = []
        for user, raw in zip(data["users"], generated):
            credential = user["credentials"][0]
            assert "value" not in credential
            details = json.loads(credential["credentialData"])
            secret = json.loads(credential["secretData"])
            assert details["algorithm"] == "pbkdf2-sha256"
            assert details["hashIterations"] == HASH_ITERATIONS
            salt = base64.b64decode(secret["salt"], validate=True)
            digest = base64.b64decode(secret["value"], validate=True)
            assert len(salt) == 16 and len(digest) == 32
            assert hashlib.pbkdf2_hmac("sha256", raw.encode("ascii"), salt,
                                       HASH_ITERATIONS, dklen=32) == digest
            assert hashlib.pbkdf2_hmac("sha256", secrets.token_hex(32).encode("ascii"), salt,
                                       HASH_ITERATIONS, dklen=32) != digest
            salts.append(salt)
        assert salts[0] != salts[1]
        assert list(Path(folder).iterdir()) == [target]
