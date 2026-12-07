"""Authenticate requests sent through Forge Remote."""

from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from app.core.config import settings


bearer = HTTPBearer(auto_error=False)
jwks = jwt.PyJWKClient(
    "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json", timeout=3
)


def require_forge_invocation(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    """Accept only signed invocations from this app and its approved installations."""
    unauthorized = HTTPException(
        status_code=401,
        detail="A valid Forge Invocation Token is required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credentials:
        raise unauthorized
    if not settings.forge_app_id or not settings.forge_installation_ids:
        raise HTTPException(status_code=503, detail="Forge authentication is not configured")

    token = credentials.credentials
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise unauthorized
        key = jwks.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer="forge/invocation-token",
            audience=settings.forge_app_id,
            options={"require": ["iss", "aud", "exp", "app"]},
        )
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(status_code=503, detail="Forge signing keys are unavailable") from None
    except jwt.PyJWTError:
        raise unauthorized from None

    app = claims["app"]
    if not isinstance(app, dict) or app.get("id") != settings.forge_app_id:
        raise unauthorized
    if app.get("installationId") not in settings.forge_installation_ids:
        raise unauthorized
