
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables
    or a local .env file.
    """

    api_keys: str = "key-123"

    courier_timeout_seconds: float = 2.0

    webhook_secret: str = "local-development-secret"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def allowed_api_keys(self) -> list[str]:
        """Convert comma-separated API keys into a list."""

        return [
            key.strip()
            for key in self.api_keys.split(",")
            if key.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached Settings instance.

    The same configuration object is reused
    throughout the application.
    """

    return Settings()
