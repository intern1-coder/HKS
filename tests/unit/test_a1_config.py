"""A1-05 and A1-06: startup configuration checks and the CI steps."""

import re
from pathlib import Path
from typing import Any

import pytest

from app.config import ConfigError, Settings, get_settings

ROOT = Path(__file__).resolve().parents[2]

GOOD_PRODUCTION: dict[str, Any] = {
    "app_env": "production",
    "database_url": "postgresql+asyncpg://api_user:Zx81-not-a-real-password@db.internal:5432/lakshmi",
    "test_database_url": "postgresql+asyncpg://api_user:Zx81-not-a-real-password@db.internal:5432/x_test",
    "mock_api": False,
    "cookie_secure": True,
    "session_secret": "k3Jd9sLq0Vx7mWz2Pn8RtYb5HcAe1UfG",
    "s3_public_base_url": "https://img.example.invalid/lakshmi-catalog",
    "s3_access_key_id": "key-id-for-tests",
    "s3_secret_access_key": "secret-for-tests",
}


def make(**overrides: Any) -> Settings:
    return Settings(_env_file=None, **{**GOOD_PRODUCTION, **overrides})  # type: ignore[arg-type]


def test_a1_05_valid_production_and_local_defaults_load(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APP_ENV", "MOCK_API", "COOKIE_SECURE", "DATABASE_URL", "TEST_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    make().validate_runtime()
    Settings(_env_file=None).validate_runtime()  # type: ignore[call-arg]


@pytest.mark.parametrize("env", ["staging", "production"])
@pytest.mark.parametrize(
    ("override", "setting"),
    [
        ({"mock_api": True}, "MOCK_API"),
        ({"cookie_secure": False}, "COOKIE_SECURE"),
        ({"s3_access_key_id": ""}, "S3_ACCESS_KEY_ID"),
        ({"s3_secret_access_key": ""}, "S3_SECRET_ACCESS_KEY"),
        (
            {"database_url": "postgresql+asyncpg://lakshmi:lakshmi@db.internal:5432/lakshmi"},
            "DATABASE_URL",
        ),
    ],
)
def test_a1_05_bad_value_refused_in_staging_and_production(
    env: str, override: dict[str, Any], setting: str
) -> None:
    with pytest.raises(ConfigError) as err:
        make(app_env=env, **override).validate_runtime()
    assert setting in str(err.value)


def test_a1_05_all_problems_in_one_error_and_no_secret_in_message() -> None:
    bad = make(
        mock_api=True,
        cookie_secure=False,
        s3_secret_access_key="",
        database_url="postgresql+asyncpg://lakshmi:lakshmi@db.internal:5432/lakshmi",
    )
    with pytest.raises(ConfigError) as err:
        bad.validate_runtime()
    text = str(err.value)
    for name in ("MOCK_API", "COOKIE_SECURE", "S3_SECRET_ACCESS_KEY", "DATABASE_URL"):
        assert name in text
    assert "lakshmi:lakshmi" not in text
    assert "key-id-for-tests" not in text


@pytest.mark.parametrize("env", ["local", "test", "production"])
def test_a1_05_database_url_must_use_asyncpg_in_every_environment(env: str) -> None:
    with pytest.raises(ConfigError) as err:
        make(
            app_env=env, database_url="postgresql://api_user:pw-for-tests@db:5432/lakshmi"
        ).validate_runtime()
    assert "DATABASE_URL" in str(err.value)
    assert "pw-for-tests" not in str(err.value)


def test_a1_05_get_settings_refuses_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("MOCK_API", "true")
    get_settings.cache_clear()
    try:
        with pytest.raises(ConfigError):
            get_settings()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_a1_06_ci_backend_job_runs_every_check_in_order() -> None:
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    job = text[text.index("  backend:") : text.index("  frontend:")]
    steps = [
        "ruff check",
        "ruff format --check",
        "mypy",
        "alembic upgrade head",
        "alembic downgrade base",
        "alembic upgrade head",
        "export_openapi.py --check",
        "pytest",
    ]
    position = 0
    for step in steps:
        found = job.find(step, position)
        assert found >= 0, f"CI backend job lacks '{step}' after position {position}"
        position = found + len(step)
    assert re.search(r"^\s+- run: uv run alembic downgrade base$", job, re.M)


def test_a1_05_malformed_value_names_the_setting_not_the_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("COOKIE_SECURE", "not-a-bool-s3cret")
    get_settings.cache_clear()
    try:
        with pytest.raises(ConfigError) as err:
            get_settings()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert "COOKIE_SECURE" in str(err.value)
    assert "s3cret" not in str(err.value)
