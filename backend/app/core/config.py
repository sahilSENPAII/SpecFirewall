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
    forge_app_id: str = os.getenv("FORGE_APP_ID", "ari:cloud:ecosystem::app/c905dd88-58e5-4d6c-8199-88f86ca0ad84")
    forge_installation_ids: tuple[str, ...] = tuple(
        value.strip() for value in os.getenv("FORGE_INSTALLATION_IDS", "").split(",") if value.strip()
    )


settings = Settings()

