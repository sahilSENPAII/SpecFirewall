"""FastAPI application entry point."""

from fastapi import FastAPI

from app.api.routes import router

app = FastAPI(
    title="SpecFirewall API",
    version="0.1.0",
    description="Draft API for ADR-backed change verification.",
)
app.include_router(router)


@app.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    """Report process health; dependency checks will be added with persistence."""
    return {"status": "ok"}

