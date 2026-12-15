from dataclasses import dataclass
from threading import Lock
from time import monotonic
from typing import Annotated, Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientError

from bead_api.config import Settings, settings


JWKS_UNKNOWN_KID_REFRESH_INTERVAL_SECONDS = 5
MAX_BEARER_TOKEN_CHARS = 8192
MAX_JWT_KID_CHARS = 128
MAX_IDENTITY_ROLES = 50


@dataclass(frozen=True)
class Actor:
    subject: str
    tenant_id: UUID
    roles: frozenset[str]
    actor_type: str


class OIDCVerifier:
    def __init__(self, config: Settings):
        self.config = config
        self._jwks_client = (
            PyJWKClient(
                config.oidc_jwks_url,
                cache_jwk_set=True,
                lifespan=300,
                timeout=3,
            )
            if config.oidc_jwks_url
            else None
        )
        self._jwks_refresh_lock = Lock()
        self._last_forced_jwks_refresh = float("-inf")

    def verify(self, token: str) -> Actor:
        if not (
            self.config.oidc_issuer
            and self.config.oidc_audience
            and self._jwks_client
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OIDC authentication is not configured",
            )

        if not isinstance(token, str) or len(token) > MAX_BEARER_TOKEN_CHARS:
            raise HTTPException(status_code=401, detail="Invalid bearer token",
                                headers={"WWW-Authenticate": "Bearer"})

        try:
            signing_key = self._get_signing_key(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=self.config.oidc_issuer,
                audience=self.config.oidc_audience,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
            tenant_claim = _claim_value(claims, self.config.oidc_tenant_claim)
            roles_claim = _claim_value(claims, self.config.oidc_roles_claim)
            actor_type = _claim_value(claims, self.config.oidc_actor_type_claim)
            tenant_id = UUID(tenant_claim)
            subject = claims["sub"]
            if (
                not isinstance(subject, str)
                or not subject.strip()
                or not isinstance(roles_claim, list)
                or len(roles_claim) > MAX_IDENTITY_ROLES
                or not all(isinstance(role, str) and 0 < len(role) <= 128 for role in roles_claim)
            ):
                raise ValueError("Invalid identity claims")
            return Actor(
                subject=subject,
                tenant_id=tenant_id,
                roles=frozenset(roles_claim),
                actor_type=actor_type if isinstance(actor_type, str) else "unknown",
            )
        except PyJWKClientError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OIDC signing keys are unavailable",
            ) from exc
        except (jwt.PyJWTError, TypeError, ValueError, KeyError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid bearer token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

    def _get_signing_key(self, token: str):
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256":
            raise jwt.InvalidAlgorithmError("Unsupported signing algorithm")

        kid = header.get("kid")
        if not isinstance(kid, str) or not kid or len(kid) > MAX_JWT_KID_CHARS:
            raise jwt.InvalidTokenError("JWT key ID is missing")

        client = self._jwks_client
        if client is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OIDC authentication is not configured",
            )

        signing_keys = client.get_signing_keys()
        signing_key = next(
            (key for key in signing_keys if key.key_id == kid),
            None,
        )
        if signing_key is not None:
            return signing_key

        with self._jwks_refresh_lock:
            now = monotonic()
            if (
                now - self._last_forced_jwks_refresh
                < JWKS_UNKNOWN_KID_REFRESH_INTERVAL_SECONDS
            ):
                raise jwt.InvalidTokenError("Unknown JWT key ID")
            self._last_forced_jwks_refresh = now

        signing_keys = client.get_signing_keys(refresh=True)
        signing_key = next(
            (key for key in signing_keys if key.key_id == kid),
            None,
        )
        if signing_key is None:
            raise jwt.InvalidTokenError("Unknown JWT key ID")
        return signing_key


_verifier = OIDCVerifier(settings)
_bearer = HTTPBearer(auto_error=False)


def get_current_actor(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer)
    ],
) -> Actor:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _verifier.verify(credentials.credentials)


def require_roles(*allowed_roles: str):
    def check(actor: Annotated[Actor, Depends(get_current_actor)]) -> Actor:
        if not actor.roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role",
            )
        return actor

    return check


def _claim_value(claims: dict[str, Any], path: str) -> Any:
    value: Any = claims
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise ValueError("Required identity claim missing")
        value = value[part]
    return value
