"""FastAPI application entry point."""

from fastapi import Depends, FastAPI

from app.api.routes import router
from app.core.forge_auth import require_forge_invocation

app = FastAPI(
    title="SpecFirewall API",
    version="0.1.0",
    description="Draft API for ADR-backed change verification.",
)
app.include_router(router, dependencies=[Depends(require_forge_invocation)])


@app.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    """Report process health; dependency checks will be added with persistence."""
    return {"status": "ok"}

