"""P0-04 and P0-07: the local stack is reachable."""

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.main import app

pytestmark = pytest.mark.smoke


async def test_smoke_connects_to_test_database(test_engine: AsyncEngine) -> None:
    async with test_engine.connect() as conn:
        current = (await conn.execute(text("select current_database()"))).scalar_one()
        names = set((await conn.execute(text("select datname from pg_database"))).scalars().all())
        version = (await conn.execute(text("show server_version"))).scalar_one()
    assert current == "lakshmi_test"
    assert {"lakshmi", "lakshmi_test"} <= names
    assert str(version).startswith("16.")


async def test_smoke_health_endpoint() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert "time" in body


async def test_smoke_unknown_api_route_is_404() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/does-not-exist")
    assert resp.status_code == 404
