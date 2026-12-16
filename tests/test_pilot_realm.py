import runpy
from pathlib import Path
import pytest

realm = runpy.run_path(str(Path(__file__).resolve().parents[1] / "deployment" / "realm.py"))["realm"]

def test_realm_isolation_and_pkce():
    result = realm(["a"*32, "b"*32])
    client = result["clients"][0]
    assert client["attributes"]["pkce.code.challenge.method"] == "S256"
    assert client["directAccessGrantsEnabled"] is False
    assert client["redirectUris"] == ["http://localhost:3000/pilot"]
    assert result["users"][0]["attributes"]["tenant_id"] != result["users"][1]["attributes"]["tenant_id"]
    assert all(u["realmRoles"] == ["program_manager"] for u in result["users"])

def test_reject_shared_credentials():
    with pytest.raises(ValueError):
        realm(["a"*32, "a"*32])
