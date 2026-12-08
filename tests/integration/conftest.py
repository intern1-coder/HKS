"""Integration tests run against the local Docker Compose stack and only a *_test database."""

import os
from collections.abc import AsyncIterator

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

# Local SeaweedFS accepts any key pair. Set before app.config reads the environment
# (settings are cached).
os.environ.setdefault("S3_ACCESS_KEY_ID", "local")
os.environ.setdefault("S3_SECRET_ACCESS_KEY", "local")

from app.config import get_settings  # noqa: E402


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", get_settings().test_database_url)
    name = make_url(url).database or ""
    if not name.endswith("_test"):
        pytest.exit(f"Refusing to run: test database '{name}' does not end in _test", returncode=2)
    return url


@pytest.fixture(scope="session")
async def test_engine(test_database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(test_database_url)
    yield engine
    await engine.dispose()
