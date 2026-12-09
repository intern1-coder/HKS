"""Helpers for the A2 integration tests: a client for the real app wired to the _test database."""

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.security import hash_password
from app.db import get_session
from app.main import create_app
from app.models import User

BACKEND = Path(__file__).resolve().parents[2] / "backend"
STRONG = "Granite-Mango-Harbour-47"


def alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url, "APP_ENV": "test"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, f"alembic {' '.join(args)} failed:\n{result.stderr}"


class Api:
    """A client for the real app (mock off) wired to the test database."""

    def __init__(self, maker: async_sessionmaker[AsyncSession]) -> None:
        self.maker = maker
        app = create_app(mock=False)

        async def override() -> AsyncIterator[AsyncSession]:
            async with maker() as session:
                yield session

        app.dependency_overrides[get_session] = override
        self.app = app
        self.csrf: str | None = None

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test"
        )

    async def sql(self, statement: str, **params: Any) -> list[Any]:
        async with self.maker() as s:
            result = await s.execute(text(statement), params)
            await s.commit()
            return list(result.all()) if result.returns_rows else []

    async def make_user(
        self,
        email: str,
        role: str = "sales",
        password: str = STRONG,
        *,
        active: bool = True,
        must_change: bool = False,
        full_name: str = "Sample Person",
    ) -> User:
        async with self.maker() as s:
            user = User(
                email=email,
                password_hash=hash_password(password),
                full_name=full_name,
                role=role,
                is_active=active,
                must_change_password=must_change,
            )
            s.add(user)
            await s.commit()
            return user

    async def login(
        self, client: httpx.AsyncClient, email: str, password: str = STRONG
    ) -> httpx.Response:
        resp = await client.post("/api/auth/login", json={"email": email, "password": password})
        if resp.status_code == 200:
            client.headers["X-CSRF-Token"] = resp.json()["csrf_token"]
        return resp
