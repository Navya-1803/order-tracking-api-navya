from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # API security
    api_keys: str = "key-123"

    # Courier configuration
    courier_timeout_seconds: float = 2.0
    max_concurrent_courier_requests: int = 3

    swiftkart_url: str = (
        "http://127.0.0.1:9001/couriers/swiftkart/tracking"
    )

    dashline_url: str = (
        "http://127.0.0.1:9001/couriers/dashline/tracking"
    )

    bluepost_url: str = (
        "http://127.0.0.1:9001/couriers/bluepost/tracking"
    )

    # Webhook configuration for M8
    webhook_secret: str = "local-development-secret"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def allowed_api_keys(self) -> list[str]:
        return [
            key.strip()
            for key in self.api_keys.split(",")
            if key.strip()
        ]

    @property
    def courier_urls(self) -> dict[str, str]:
        return {
            "swiftkart": self.swiftkart_url,
            "dashline": self.dashline_url,
            "bluepost": self.bluepost_url,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()