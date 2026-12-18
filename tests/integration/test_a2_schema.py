"""A2-23, A2-24, A2-27: migration, insert-only events, seed and first-owner scripts."""

import os
import subprocess
import sys
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from support import BACKEND, STRONG, Api, alembic

A2_TABLES = {"users", "sessions", "quotation_events"}


async def _snapshot(engine: AsyncEngine) -> dict[str, list[Any]]:
    queries = {
        "tables": "select table_name from information_schema.tables "
        "where table_schema='public' order by 1",
        "columns": "select table_name, column_name, data_type, is_nullable, column_default "
        "from information_schema.columns where table_schema='public' order by 1, 2",
        "indexes": "select tablename, indexname, indexdef from pg_indexes "
        "where schemaname='public' order by 1, 2",
        "constraints": "select table_name, constraint_name, constraint_type "
        "from information_schema.table_constraints where table_schema='public' "
        # PostgreSQL names NOT NULL checks after the table's OID, which changes on every create
        "and constraint_name not like '%\\_not\\_null' order by 1, 2",
        "enums": "select t.typname, e.enumlabel from pg_type t "
        "join pg_enum e on e.enumtypid = t.oid order by 1, e.enumsortorder",
        "functions": "select proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
        "where n.nspname = 'public' order by 1",
        "triggers": "select tgname from pg_trigger where not tgisinternal order by 1",
    }
    out: dict[str, list[Any]] = {}
    async with engine.connect() as conn:
        for name, sql in queries.items():
            out[name] = [tuple(r) for r in (await conn.execute(text(sql))).all()]
    return out


async def test_a2_23_schema_up_down_up(test_engine: AsyncEngine, test_database_url: str) -> None:
    alembic(test_database_url, "downgrade", "base")
    alembic(test_database_url, "upgrade", "head")
    first = await _snapshot(test_engine)
    assert A2_TABLES <= {t[0] for t in first["tables"]}
    cols = {(t, c) for t, c, *_ in first["columns"]}
    for column in (
        "id", "email", "password_hash", "full_name", "phone", "role", "is_active",
        "failed_login_count", "locked_until", "last_login_at", "created_at", "updated_at",
    ):  # fmt: skip
        assert ("users", column) in cols, column
    for column in (
        "id", "user_id", "token_hash", "csrf_hash", "created_at", "expires_at", "last_seen_at",
        "user_agent",
    ):  # fmt: skip
        assert ("sessions", column) in cols, column
    for column in ("id", "quotation_id", "actor_id", "type", "payload", "created_at"):
        assert ("quotation_events", column) in cols, column
    assert ("user_role", "owner") in first["enums"]
    assert ("uq_users_email", "UNIQUE") in {(c[1], c[2]) for c in first["constraints"]}
    assert ("quotation_events_insert_only",) in first["triggers"]

    alembic(test_database_url, "downgrade", "base")
    down = await _snapshot(test_engine)
    assert down["tables"] == [("alembic_version",)]
    assert down["enums"] == []
    assert down["functions"] == []
    assert down["triggers"] == []

    alembic(test_database_url, "upgrade", "head")
    second = await _snapshot(test_engine)
    # the migrations recreated the enum types: drop pooled connections that cached the old OIDs
    await test_engine.dispose()
    assert second == first


async def test_a2_23_models_match_the_migration(api: Api, test_engine: AsyncEngine) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    import app.models  # noqa: F401
    from app.db import Base, ignore_procrastinate

    def diff(sync_conn: Any) -> list[Any]:
        ctx = MigrationContext.configure(
            sync_conn, opts={"compare_type": True, "include_object": ignore_procrastinate}
        )
        return list(compare_metadata(ctx, Base.metadata))

    async with test_engine.connect() as conn:
        found = await conn.run_sync(diff)
    assert found == [], f"models and migration differ: {found}"


async def _bare_quotation(api: Api, quotation_id: uuid.UUID, user_id: uuid.UUID) -> None:
    customer = uuid.uuid4()
    await api.sql(
        "insert into customers (id, name, phone, town) values (:i, 'Sample', '+919000000000', 'X')",
        i=customer,
    )
    await api.sql(
        "insert into quotations (id, number, customer_id, customer_name, customer_phone, "
        "customer_town, status, salesperson_id, subtotal_paise, discount_paise, round_off, "
        "round_off_paise, total_paise, has_estimates, quoted_at) values (:q, 'LE/QTN/2026/900', "
        ":c, 'Sample', '+919000000000', 'X', 'draft', :u, 0, 0, false, 0, 0, false, now())",
        q=quotation_id,
        c=customer,
        u=user_id,
    )


async def test_a2_24_quotation_events_are_insert_only(api: Api) -> None:
    user = await api.make_user("owner@example.test", "owner")
    event_id, quotation_id = uuid.uuid4(), uuid.uuid4()
    await _bare_quotation(api, quotation_id, user.id)  # events belong to a quotation from A4
    await api.sql(
        "insert into quotation_events (id, quotation_id, actor_id, type, payload) "
        "values (:i, :q, :a, 'created', '{\"note\": \"first\"}')",
        i=event_id,
        q=quotation_id,
        a=user.id,
    )
    assert len(await api.sql("select 1 from quotation_events")) == 1
    with pytest.raises(DBAPIError, match="quotation_events is insert-only"):
        await api.sql("update quotation_events set type = 'edited' where id = :i", i=event_id)
    with pytest.raises(DBAPIError, match="quotation_event_type"):
        await api.sql(
            "insert into quotation_events (quotation_id, actor_id, type) values (:q, :a, 'bogus')",
            q=quotation_id,
            a=user.id,
        )
    # an actor with events cannot be deleted
    with pytest.raises(DBAPIError):
        await api.sql("delete from users where id = :a", a=user.id)
    assert (await api.sql("select type from quotation_events"))[0][0] == "created"


# ---- A2-27: scripts ----------------------------------------------------------------------------


def _run(script: str, env_extra: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, **env_extra}
    return subprocess.run(  # noqa: S603
        [sys.executable, str(BACKEND / "scripts" / script), *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


PROD = {
    "APP_ENV": "production",
    "MOCK_API": "false",
    "COOKIE_SECURE": "true",
    "SESSION_SECRET": "k3Jd9sLq0Vx7mWz2Pn8RtYb5HcAe1UfG",
    "S3_ACCESS_KEY_ID": "key-id-for-tests",
    "S3_SECRET_ACCESS_KEY": "secret-for-tests",
}


async def test_a2_27_seed_creates_one_user_per_role_once(api: Api, test_database_url: str) -> None:
    env = {"DATABASE_URL": test_database_url, "APP_ENV": "test"}
    first = _run("seed.py", env)
    assert first.returncode == 0, first.stderr
    rows = await api.sql("select email, role, password_hash from users order by role")
    assert {r[1] for r in rows} == {"owner", "sales", "office", "accountant"}
    assert all(r[2].startswith("$argon2id$") for r in rows)
    shown = [ln for ln in first.stdout.splitlines() if "password (shown once)" in ln]
    assert len(shown) == 4
    shown_email = shown_password = ""
    for line in shown:
        email = line.split("User created: ")[1].split()[0]
        password = line.split("password (shown once): ")[1].strip()
        if email == "owner@example.test":
            shown_email, shown_password = email, password
        stored = next(r[2] for r in rows if r[0] == email)
        assert password not in stored
        async with api.client() as c:
            assert (await api.login(c, email, password)).status_code == 200
    again = _run("seed.py", env)
    assert again.returncode == 0
    assert "password (shown once)" not in again.stdout
    assert len(await api.sql("select 1 from users")) == 4
    # A2-36: the synthetic sample users work at once
    assert await api.sql("select 1 from users where must_change_password") == []
    async with api.client() as c:
        await api.login(c, shown_email, shown_password)
        assert (await c.get("/api/users")).status_code in (200, 403)


@pytest.mark.parametrize("env_name", ["production", "staging"])
async def test_a2_27_seed_refuses_staging_and_production(
    api: Api, test_database_url: str, env_name: str
) -> None:
    out = _run(
        "seed.py",
        {
            **PROD,
            "APP_ENV": env_name,
            "DATABASE_URL": "postgresql+asyncpg://api_user:Zx81-not-a-real-password@localhost:1/x",
        },
    )
    assert out.returncode == 2
    assert "Refusing to seed" in out.stderr


@pytest.mark.parametrize(
    ("email", "password", "needle"),
    [
        ("owner@example.test", STRONG, "synthetic"),
        ("ram@trader.invalid", "lakshmi12345", "common or default"),
        ("ram@trader.invalid", "short", "at least 12"),
        ("", "", "Refusing"),
    ],
)
async def test_a2_27_create_owner_refuses_bad_input(
    api: Api, test_database_url: str, email: str, password: str, needle: str
) -> None:
    env = {
        "APP_ENV": "test",  # the owner checks apply in every environment
        "DATABASE_URL": test_database_url,
        "SEED_OWNER_EMAIL": email,
        "SEED_OWNER_PASSWORD": password,
    }
    out = _run("create_owner.py", env)
    assert out.returncode == 2, out.stdout + out.stderr
    assert needle in out.stderr
    assert password not in out.stderr + out.stdout or password == ""
    assert await api.sql("select 1 from users") == []


async def test_a2_27_create_owner_with_a_strong_password(api: Api, test_database_url: str) -> None:
    env = {
        "APP_ENV": "test",
        "DATABASE_URL": test_database_url,
        "SEED_OWNER_EMAIL": "Ram.Kumar@trader.invalid",
        "SEED_OWNER_PASSWORD": "Teakwood-Lantern-Quartz-882",
    }
    out = _run("create_owner.py", env)
    assert out.returncode == 0, out.stderr
    assert "Teakwood" not in out.stdout + out.stderr
    rows = await api.sql("select email, role from users")
    assert rows == [("ram.kumar@trader.invalid", "owner")]
    again = _run("create_owner.py", env)
    assert again.returncode == 0
    assert "nothing changed" in again.stdout
    assert len(await api.sql("select 1 from users")) == 1
    async with api.client() as c:
        resp = await api.login(c, "ram.kumar@trader.invalid", "Teakwood-Lantern-Quartz-882")
        assert resp.status_code == 200
        assert resp.json()["user"]["role"] == "owner"
        # A2-36: a password typed on a command line must be changed at once
        assert resp.json()["user"]["must_change_password"] is True
        assert (await c.get("/api/users")).json()["error"]["code"] == "password_change_required"
