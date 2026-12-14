from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from bead_api.config import Settings
from bead_api.security import OIDCVerifier


@pytest.fixture
def oidc_verifier():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    config = Settings(
        _env_file=None,
        oidc_issuer="https://issuer.example.test/realm/beadit",
        oidc_audience="beadit-api",
        oidc_jwks_url="https://issuer.example.test/realm/beadit/protocol/openid-connect/certs",
        oidc_tenant_claim="tenant_id",
        oidc_roles_claim="realm_access.roles",
        oidc_actor_type_claim="actor_type",
    )
    verifier = OIDCVerifier(config)
    verifier._jwks_client.get_signing_keys = lambda refresh=False: [
        SimpleNamespace(key=private_key.public_key(), key_id="test-key")
    ]
    return private_key, verifier


def issue_token(private_key, *, kid="test-key", **overrides):
    claims = {
        "iss": "https://issuer.example.test/realm/beadit",
        "aud": "beadit-api",
        "sub": "user-123",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "tenant_id": str(uuid4()),
        "realm_access": {"roles": ["program_manager"]},
        "actor_type": "human",
    }
    claims.update(overrides)
    return jwt.encode(
        claims,
        private_key,
        algorithm="RS256",
        headers={"kid": kid},
    )


def test_oidc_verifier_accepts_valid_token_and_maps_nested_keycloak_style_roles(
    oidc_verifier,
):
    private_key, verifier = oidc_verifier

    actor = verifier.verify(issue_token(private_key))

    assert actor.subject == "user-123"
    assert actor.roles == frozenset({"program_manager"})
    assert actor.actor_type == "human"


@pytest.mark.parametrize(
    "claim_overrides",
    [
        {"iss": "https://untrusted.example.test"},
        {"aud": "another-api"},
        {"tenant_id": "not-a-uuid"},
        {"realm_access": {"roles": "program_manager"}},
        {"sub": ""},
    ],
)
def test_oidc_verifier_rejects_invalid_identity_claims(
    oidc_verifier, claim_overrides
):
    private_key, verifier = oidc_verifier

    with pytest.raises(HTTPException) as error:
        verifier.verify(issue_token(private_key, **claim_overrides))

    assert error.value.status_code == 401


def test_oidc_verifier_fails_closed_when_configuration_is_missing():
    verifier = OIDCVerifier(Settings(_env_file=None))

    with pytest.raises(HTTPException) as error:
        verifier.verify("untrusted-token")

    assert error.value.status_code == 503


def test_unknown_key_ids_trigger_at_most_one_jwks_refresh_per_interval(
    oidc_verifier,
):
    private_key, verifier = oidc_verifier
    refreshes = []

    def get_signing_keys(refresh=False):
        if refresh:
            refreshes.append(refresh)
        return [SimpleNamespace(key=private_key.public_key(), key_id="test-key")]

    verifier._jwks_client.get_signing_keys = get_signing_keys

    for kid in ("missing-key-1", "missing-key-2"):
        with pytest.raises(HTTPException) as error:
            verifier.verify(issue_token(private_key, kid=kid))
        assert error.value.status_code == 401

    assert len(refreshes) == 1
