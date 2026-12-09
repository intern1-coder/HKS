"""A1-01 to A1-04: health without a database, migrate up/down/up, loopback ports, test-DB guard."""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine

import app.db as db
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"


class _Boom:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"health touched the database ({name})")

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("health touched the database")


async def test_a1_01_health_makes_no_database_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(db, "engine", _Boom())
    monkeypatch.setattr(db, "SessionLocal", _Boom())
    app = create_app(mock=False)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|\+00:00)", body["time"])


def _alembic(url: str, *args: str) -> None:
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


async def _snapshot(engine: AsyncEngine) -> dict[str, list[Any]]:
    queries = {
        "columns": "select table_name, column_name, data_type, is_nullable, column_default "
        "from information_schema.columns where table_schema='public' order by 1, 2",
        "indexes": "select tablename, indexname, indexdef from pg_indexes "
        "where schemaname='public' order by 1, 2",
        "constraints": "select table_name, constraint_name, constraint_type "
        "from information_schema.table_constraints where table_schema='public' "
        # PostgreSQL names NOT NULL checks after the table's OID, which changes on every create
        "and constraint_name not like '%\\_not\\_null' order by 1, 2",
        "tables": "select table_name from information_schema.tables "
        "where table_schema='public' order by 1",
    }
    out: dict[str, list[Any]] = {}
    async with engine.connect() as conn:
        for name, sql in queries.items():
            out[name] = [tuple(r) for r in (await conn.execute(text(sql))).all()]
    return out


async def test_a1_02_migrate_up_down_up(test_engine: AsyncEngine, test_database_url: str) -> None:
    sync_url = test_database_url
    _alembic(sync_url, "downgrade", "base")
    _alembic(sync_url, "upgrade", "head")
    first = await _snapshot(test_engine)
    _alembic(sync_url, "downgrade", "base")
    after_down = await _snapshot(test_engine)
    _alembic(sync_url, "upgrade", "head")
    second = await _snapshot(test_engine)
    # the migrations recreated the enum types: drop pooled connections that cached the old OIDs
    await test_engine.dispose()
    assert first == second
    assert [t[0] for t in after_down["tables"]] == ["alembic_version"]
    assert first["tables"], "upgrade head created nothing, not even alembic_version"


def _published_ports(service: str) -> list[str]:
    lines = (ROOT / "infra/docker-compose.yml").read_text(encoding="utf-8").splitlines()
    ports: list[str] = []
    in_service = in_ports = False
    for line in lines:
        if re.match(r"^  \S", line):
            in_service = line.strip() == f"{service}:"
            in_ports = False
        elif in_service and re.match(r"^    ports:", line):
            in_ports = True
        elif in_service and in_ports:
            m = re.match(r'^\s+- "?([^"#\s]+)"?', line)
            if m:
                ports.append(m.group(1))
            elif re.match(r"^    \S", line):
                in_ports = False
    return ports


@pytest.mark.parametrize("service", ["db", "s3"])
def test_a1_03_db_and_s3_ports_bind_to_loopback_only(service: str) -> None:
    ports = _published_ports(service)
    assert ports, f"{service} publishes no port; parser or compose file changed"
    for port in ports:
        assert port.startswith("127.0.0.1:"), f"{service} port {port} is not loopback-only"


def test_a1_04_refuses_a_database_that_is_not_a_test_database() -> None:
    url = make_url(os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://l:l@localhost/x"))
    bad = url.set(database="lakshmi").render_as_string(hide_password=False)
    env = {**os.environ, "TEST_DATABASE_URL": bad}
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pytest",
            "../tests/integration/test_smoke.py",
            "-p",
            "no:cacheprovider",
        ],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 2, output
    assert "Refusing to run" in output
    assert " passed" not in output
