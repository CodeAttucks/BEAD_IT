"""Opt-in live OIDC acceptance against the configured pilot identity provider.

This test requires a real, short-lived access token obtained through the pilot
login flow. Never commit tokens or client secrets. Mocked JWT tests remain in
test_oidc_security.py; this file is the live-provider gate.
"""
import os
from urllib.request import urlopen
import json

import pytest

from bead_api.config import Settings
from bead_api.security import OIDCVerifier

TOKEN = os.getenv("BEADIT_LIVE_OIDC_ACCESS_TOKEN", "")
ISSUER = os.getenv("OIDC_ISSUER", "").rstrip("/")
JWKS_URL = os.getenv("OIDC_JWKS_URL", "")


@pytest.mark.live_oidc
@pytest.mark.skipif(
    not (TOKEN and ISSUER and JWKS_URL and os.getenv("OIDC_AUDIENCE")),
    reason="Set live OIDC issuer, audience, JWKS URL and short-lived access token",
)
def test_live_identity_discovery_and_access_token_verification():
    with urlopen(f"{ISSUER}/.well-known/openid-configuration", timeout=5) as response:
        discovery = json.load(response)

    assert discovery["issuer"].rstrip("/") == ISSUER
    assert discovery["jwks_uri"] == JWKS_URL

    config = Settings(
        _env_file=None,
        oidc_issuer=ISSUER,
        oidc_audience=os.environ["OIDC_AUDIENCE"],
        oidc_jwks_url=JWKS_URL,
        oidc_tenant_claim=os.getenv("OIDC_TENANT_CLAIM", "tenant_id"),
        oidc_roles_claim=os.getenv("OIDC_ROLES_CLAIM", "realm_access.roles"),
        oidc_actor_type_claim=os.getenv("OIDC_ACTOR_TYPE_CLAIM", "actor_type"),
    )
    actor = OIDCVerifier(config).verify(TOKEN)

    assert actor.subject
    assert str(actor.tenant_id)
    assert actor.roles
    assert actor.actor_type == "human"
