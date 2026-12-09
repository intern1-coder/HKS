"""Settings read from environment variables (names in .env.example, values never in git)."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["local", "test", "staging", "production"] = "local"
    database_url: str = "postgresql+asyncpg://lakshmi:lakshmi@localhost:5432/lakshmi"
    test_database_url: str = "postgresql+asyncpg://lakshmi:lakshmi@localhost:5432/lakshmi_test"
    cors_origins: str = "http://localhost:5173,http://localhost:5174"
    mock_api: bool = False
    # Session cookie `Secure` flag: on wherever the site is served over HTTPS, off for local HTTP.
    # (D54)
    cookie_secure: bool = False

    s3_endpoint_url: str = "http://localhost:8333"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket_catalog: str = "lakshmi-catalog"
    s3_bucket_private: str = "lakshmi-private"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
