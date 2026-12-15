from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from bead_api.config import Settings
from bead_api.database import get_tenant_session
from bead_api.security import Actor, MAX_BEARER_TOKEN_CHARS, OIDCVerifier


def verifier():
    return OIDCVerifier(Settings(
        _env_file=None,
        oidc_issuer="https://issuer.example.test/realm/beadit",
        oidc_audience="beadit-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    ))


def test_oversized_token_never_fetches_keys():
    v = verifier()
    def unexpected_fetch(*args, **kwargs):
        pytest.fail("Oversized token triggered key retrieval")
    v._jwks_client.get_signing_keys = unexpected_fetch
    with pytest.raises(HTTPException) as error:
        v.verify("x" * (MAX_BEARER_TOKEN_CHARS + 1))
    assert error.value.status_code == 401


def test_jwks_timeout():
    assert verifier()._jwks_client.timeout <= 3


def test_database_failure_is_sanitized(monkeypatch):
    class BrokenSession:
        def __enter__(self):
            raise SQLAlchemyError("synthetic connection details")
        def __exit__(self, *args):
            return False
    monkeypatch.setattr("bead_api.database.SessionLocal", lambda: BrokenSession())
    actor = Actor(subject="synthetic-user", tenant_id=uuid4(),
                  roles=frozenset({"viewer"}), actor_type="human")
    with pytest.raises(HTTPException) as error:
        next(get_tenant_session(actor))
    assert error.value.status_code == 503
    assert error.value.detail == "Database temporarily unavailable"
