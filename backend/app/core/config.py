"""Environment settings placeholder; secret loading will be added with deployment."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    database_url: str | None = os.getenv("DATABASE_URL")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()

