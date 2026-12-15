"""Verify the Forge Invocation Token that Forge Remote (invokeRemote) sends with each request."""

from fastapi import Header, HTTPException, Request
import jwt

from app.core.config import settings

FORGE_JWKS_URL = "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json"
# Caches the key set for 5 minutes and refetches when a token names an unknown key id.
jwks_client = jwt.PyJWKClient(FORGE_JWKS_URL, timeout=3)


def verify_forge_invocation_token(request: Request, authorization: str | None = Header(default=None)) -> None:
    if not settings.forge_app_ids or not (settings.forge_installation_ids or settings.forge_allow_production_installs):
        raise HTTPException(status_code=503, detail="forge authentication is not configured")
    scheme, _, token = (authorization or "").partition(" ")
    try:
        if scheme.lower() != "bearer" or not token:
            raise jwt.InvalidTokenError("missing bearer token")
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise jwt.InvalidTokenError("unexpected token header")
        claims = jwt.decode(
            token,
            jwks_client.get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=settings.forge_app_ids,
            issuer="forge/invocation-token",
            leeway=10,
            options={"require": ["iss", "aud", "exp", "app"]},
        )
        app = claims["app"]
        if not isinstance(app, dict) or app.get("id") not in settings.forge_app_ids:
            raise jwt.InvalidTokenError("app.id is not allowed")
        environment = app.get("environment")
        production = isinstance(environment, dict) and environment.get("type") == "PRODUCTION"
        if not (settings.forge_allow_production_installs and production) and app.get("installationId") not in settings.forge_installation_ids:
            raise jwt.InvalidTokenError("installation is not allowed")
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(status_code=503, detail="forge signing keys unavailable") from None
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="invalid forge invocation token") from None
    routes = {route for scoped_app, route in settings.forge_route_scopes if scoped_app == app["id"]}
    if routes and request.scope["route"].path not in routes:
        raise HTTPException(status_code=403, detail="route not allowed for this app")
    request.state.forge_api_base = app.get("apiBaseUrl")
