"""Settings read from environment variables (names in .env.example, values never in git)."""

from functools import lru_cache
from typing import Literal

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

ASYNC_SCHEME = "postgresql+asyncpg://"
DEV_SESSION_SECRET = "dev-only-session-secret-not-for-staging-or-production"  # noqa: S105 (development placeholder, refused outside local and test)
MIN_SESSION_SECRET = 32
LOCAL_DB_DEFAULT = "lakshmi"  # the Docker Compose default; never acceptable outside local/test


class ConfigError(RuntimeError):
    """The environment holds a setting the app must not start with. Names settings, never values."""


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
    # Key for the HMAC hashes of session and CSRF tokens. Empty means the development default,
    # which staging and production refuse.
    session_secret: str = ""

    s3_endpoint_url: str = "http://localhost:8333"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket_catalog: str = "lakshmi-catalog"
    s3_bucket_private: str = "lakshmi-private"
    # Where browsers fetch catalog images from (the catalog bucket is public read). Empty means
    # S3_ENDPOINT_URL plus the bucket, which only suits local development.
    s3_public_base_url: str = ""

    @property
    def session_key(self) -> bytes:
        return (self.session_secret or DEV_SESSION_SECRET).encode()

    @property
    def catalog_image_base(self) -> str:
        base = self.s3_public_base_url or f"{self.s3_endpoint_url}/{self.s3_bucket_catalog}"
        return base.rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def problems(self) -> list[str]:
        """Every setting the app refuses to start with, by name (no values, they may be secrets)."""
        found: list[str] = []
        for name in ("database_url", "test_database_url"):
            if not getattr(self, name).startswith(ASYNC_SCHEME):
                found.append(f"{name.upper()} must start with {ASYNC_SCHEME}")
        if self.app_env in ("staging", "production"):
            if self.mock_api:
                found.append("MOCK_API must be false (mock data is for local development)")
            if not self.cookie_secure:
                found.append("COOKIE_SECURE must be true (the site is served over HTTPS)")
            secret = self.session_secret
            if (
                len(secret) < MIN_SESSION_SECRET
                or secret == DEV_SESSION_SECRET
                or any(w in secret.lower() for w in ("change", "example", "placeholder"))
            ):
                found.append(
                    f"SESSION_SECRET must be random and at least {MIN_SESSION_SECRET} characters"
                )
            if not self.s3_public_base_url.startswith("https://"):
                found.append(
                    "S3_PUBLIC_BASE_URL must be set to the https address of the catalog bucket"
                )
            if not self.s3_access_key_id:
                found.append("S3_ACCESS_KEY_ID must be set")
            if not self.s3_secret_access_key:
                found.append("S3_SECRET_ACCESS_KEY must be set")
            if _url_password(self.database_url) in ("", LOCAL_DB_DEFAULT):
                found.append("DATABASE_URL must not use the empty or local default password")
        return found

    def validate_runtime(self) -> None:
        found = self.problems()
        if found:
            raise ConfigError(f"Invalid configuration ({self.app_env}): " + "; ".join(found))


def _url_password(url: str) -> str:
    """The password part of a database URL, or "" when there is none or the URL is malformed."""
    try:
        return make_url(url).password or ""
    except ArgumentError:
        return ""


@lru_cache
def get_settings() -> Settings:
    try:
        settings = Settings()
    except ValidationError as err:
        # pydantic would print the offending values, which may be secrets: name the fields only.
        names = sorted({".".join(str(p) for p in e["loc"]).upper() for e in err.errors()})
        raise ConfigError("Invalid configuration: bad value for " + ", ".join(names)) from None
    settings.validate_runtime()
    return settings
