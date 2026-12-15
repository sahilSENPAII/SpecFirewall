"""Environment settings placeholder; secret loading will be added with deployment."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    database_url: str | None = os.getenv("DATABASE_URL")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    groq_api_key: str | None = os.getenv("GROQ_API_KEY")
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY")
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    # FORGE_APP_ID is the older single-app setting, still read when FORGE_APP_IDS is unset.
    forge_app_ids: tuple[str, ...] = tuple(
        value.strip()
        for value in (
            os.getenv("FORGE_APP_IDS") or os.getenv("FORGE_APP_ID", "ari:cloud:ecosystem::app/c905dd88-58e5-4d6c-8199-88f86ca0ad84")
        ).split(",")
        if value.strip()
    )
    forge_installation_ids: tuple[str, ...] = tuple(
        value.strip() for value in os.getenv("FORGE_INSTALLATION_IDS", "").split(",") if value.strip()
    )
    # Opt-in: accept any installation whose token says it runs in an allowed app's production environment.
    forge_allow_production_installs: bool = os.getenv("FORGE_ALLOW_PRODUCTION_INSTALLS", "").strip().lower() == "true"
    # (app ARI, route path) pairs from "<app ari>=<route>;..."; a listed app may call only its routes.
    forge_route_scopes: tuple[tuple[str, str], ...] = tuple(
        (app.strip(), route.strip())
        for app, _, route in (entry.partition("=") for entry in os.getenv("FORGE_ROUTE_SCOPES", "").split(";"))
        if app.strip()
    )


settings = Settings()

