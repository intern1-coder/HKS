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


# ---- A2: the real API against the _test database ---------------------------------------------

from collections.abc import Awaitable, Callable  # noqa: E402

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker  # noqa: E402
from support import STRONG, Api, alembic  # noqa: E402


@pytest.fixture(scope="session")
async def sessions(
    test_engine: AsyncEngine, test_database_url: str
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    alembic(test_database_url, "upgrade", "head")
    yield async_sessionmaker(test_engine, expire_on_commit=False)


@pytest.fixture
async def api(sessions: async_sessionmaker[AsyncSession]) -> AsyncIterator[Api]:
    for table in (
        "job_runs",
        "settings",
        "bill_events",
        "bill_items",
        "bills",
        "quotation_events",
        "quotation_items",
        "quotations",
        "customers",
        "counters",
        "product_variants",
        "products",
        "categories",
        "sessions",
        "users",
    ):
        async with sessions() as s:
            await s.execute(text(f"delete from {table}"))  # noqa: S608 (fixed names)
            await s.commit()
    yield Api(sessions)


@pytest.fixture
def signed_in(api: Api) -> Callable[..., Awaitable[httpx.AsyncClient]]:
    async def make(email: str, role: str = "sales", password: str = STRONG) -> httpx.AsyncClient:
        await api.make_user(email, role, password)
        client = api.client()
        resp = await api.login(client, email, password)
        assert resp.status_code == 200, resp.text
        return client

    return make
