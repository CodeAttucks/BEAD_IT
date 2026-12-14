from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientError

from bead_api.config import Settings, settings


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
            PyJWKClient(config.oidc_jwks_url) if config.oidc_jwks_url else None
        )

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

        try:
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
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
                or not all(isinstance(role, str) and role for role in roles_claim)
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
