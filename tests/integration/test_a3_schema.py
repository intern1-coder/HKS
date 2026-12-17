"""A3-06, A3-21, A3-22: migration 0003 and the sample catalog seed."""

import json
import os
import re
import subprocess
import sys
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine
from support import BACKEND, Api, alembic
from test_a2_schema import PROD, _snapshot

ROOT = BACKEND.parent
SAMPLE = BACKEND / "scripts" / "data" / "sample_catalog.json"
A3_TABLES = {"categories", "products", "product_variants"}


async def test_a3_21_schema_up_down_up(test_engine: AsyncEngine, test_database_url: str) -> None:
    alembic(test_database_url, "downgrade", "base")
    alembic(test_database_url, "upgrade", "head")
    first = await _snapshot(test_engine)
    assert A3_TABLES <= {t[0] for t in first["tables"]}
    assert "product_images" not in {t[0] for t in first["tables"]}
    enums = {e[0] for e in first["enums"]}
    assert {"selling_unit", "pricing_basis", "length_option"} <= enums
    assert ("selling_unit", "job") in first["enums"]
    cols = {(t, c): (d, n) for t, c, d, n, *_ in first["columns"]}
    assert cols[("product_variants", "size_mm")][0] == "numeric"
    assert cols[("product_variants", "thickness_mm")][0] == "numeric"
    constraints = {(c[1], c[2]) for c in first["constraints"]}
    for expected in (
        ("uq_categories_slug", "UNIQUE"),
        ("uq_products_slug", "UNIQUE"),
        ("fk_products_category_id_categories", "FOREIGN KEY"),
        ("fk_product_variants_product_id_products", "FOREIGN KEY"),
        ("fk_categories_parent_id_categories", "FOREIGN KEY"),
        ("ck_products_rate_range", "CHECK"),
        ("ck_product_variants_rate_range", "CHECK"),
        ("ck_product_variants_grams_range", "CHECK"),
        ("ck_categories_edited_consistent", "CHECK"),
        ("ck_products_edited_consistent", "CHECK"),
        ("ck_product_variants_edited_consistent", "CHECK"),
    ):
        assert expected in constraints, expected
    for table in ("categories", "products", "product_variants"):
        assert cols[(table, "edited")][0] == "boolean"
        assert cols[(table, "edited_at")][0] == "timestamp with time zone"
        assert cols[(table, "edited_by")][0] == "uuid"
    # numeric(7,2): precision and scale
    precision = await scalar(
        test_engine,
        "select numeric_precision || ',' || numeric_scale from information_schema.columns "
        "where table_name = 'product_variants' and column_name = 'size_mm'",
    )
    assert precision == "7,2"

    alembic(test_database_url, "downgrade", "base")
    down = await _snapshot(test_engine)
    assert down["tables"] == [("alembic_version",)]
    assert down["enums"] == [] and down["functions"] == [] and down["triggers"] == []
    alembic(test_database_url, "upgrade", "head")
    second = await _snapshot(test_engine)
    await test_engine.dispose()  # the enum types were recreated: drop pooled connections
    assert second == first


async def test_a3_21_downgrade_one_step_keeps_the_a2_schema(
    test_engine: AsyncEngine, test_database_url: str
) -> None:
    alembic(test_database_url, "upgrade", "head")
    alembic(test_database_url, "downgrade", "0002_users_sessions_events")
    snap = await _snapshot(test_engine)
    tables = {t[0] for t in snap["tables"]}
    assert not A3_TABLES & tables
    assert {"users", "sessions", "quotation_events"} <= tables
    assert {e[0] for e in snap["enums"]} == {"user_role", "quotation_event_type"}
    alembic(test_database_url, "upgrade", "head")
    await test_engine.dispose()


async def test_a3_21_models_match_the_migration(api: Api, test_engine: AsyncEngine) -> None:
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


async def scalar(engine: AsyncEngine, sql: str) -> Any:
    from sqlalchemy import text

    async with engine.connect() as conn:
        return (await conn.execute(text(sql))).scalar_one()


# ---- seed ----------------------------------------------------------------------------------------


def _run(env_extra: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, **env_extra}
    return subprocess.run(  # noqa: S603
        [sys.executable, str(BACKEND / "scripts" / "seed.py"), *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


def _doc_categories() -> list[str]:
    """The category names of the table in docs/PRODUCT_CATALOG.md, in order."""
    text = (ROOT / "docs/PRODUCT_CATALOG.md").read_text(encoding="utf-8")
    names = re.findall(r"^\| (\d+) \| \*\*(.+?)\*\* \|", text, re.M)
    assert [int(n) for n, _ in names] == list(range(1, len(names) + 1))
    return [name for _, name in names]


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", name.lower().replace("/", "&")).strip()


async def test_a3_06_a3_22_seed_loads_the_dummy_catalog(api: Api, test_database_url: str) -> None:
    env = {"DATABASE_URL": test_database_url, "APP_ENV": "test"}
    first = _run(env)
    assert first.returncode == 0, first.stderr
    data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    n_products = len(data["products"])
    n_variants = sum(len(p["variants"]) for p in data["products"])
    assert "DUMMY" in first.stdout and "SAMPLE" in first.stdout
    inserted = f"14 categories, {n_products} products, {n_variants} variants"
    assert f"Catalog inserted: {inserted}" in first.stdout

    cats = await api.sql(
        "select name, slug, sort_order, is_published from categories order by sort_order"
    )
    assert len(cats) == 14
    docs = _doc_categories()
    assert len(docs) == 14
    assert [_norm(c[0]) for c in cats] == [_norm(d) for d in docs]  # A3-06
    assert [c[1] for c in cats] == [c["slug"] for c in data["categories"]]

    assert (await api.sql("select count(*) from products"))[0][0] == n_products
    assert (await api.sql("select count(*) from product_variants"))[0][0] == n_variants
    rows = await api.sql(
        "select p.slug, p.default_rate_paise, p.specs, p.selling_unit::text, "
        "p.pricing_basis::text, "
        "c.slug from products p join categories c on c.id = p.category_id"
    )
    by_slug = {r[0]: r for r in rows}
    for p in data["products"]:
        r = by_slug[p["slug"]]
        assert r[1] == p["default_rate_paise"]
        assert r[2] == p["specs"] and r[2]["sample"] is True
        assert (r[3], r[4], r[5]) == (p["selling_unit"], p["pricing_basis"], p["category"])
    variants = await api.sql(
        "select p.slug, v.label, v.size_mm::text, v.thickness_mm::text, v.length_option::text, "
        "v.sheet_width_mm, v.sheet_length_mm, v.default_rate_paise, v.approx_grams_per_unit, "
        "v.sort_order from product_variants v join products p on p.id = v.product_id"
    )
    by_key = {(v[0], v[1]): v for v in variants}
    assert len(by_key) == n_variants
    for p in data["products"]:
        for v in p["variants"]:
            r = by_key[(p["slug"], v["label"])]
            assert (r[5], r[6], r[7], r[8], r[9]) == (
                v["sheet_width_mm"],
                v["sheet_length_mm"],
                v["default_rate_paise"],
                v["approx_grams_per_unit"],
                v["sort_order"],
            )
            assert r[4] == v["length_option"]
            for col, key in ((2, "size_mm"), (3, "thickness_mm")):
                expected = None if v[key] is None else f"{v[key]:.2f}"
                assert r[col] == expected, (p["slug"], v["label"], key, r[col], v[key])
    assert all(isinstance(r[1], int | type(None)) for r in rows)

    for table in ("categories", "products", "product_variants"):
        assert await api.sql(f"select 1 from {table} where edited") == []  # noqa: S608

    again = _run(env)
    assert again.returncode == 0
    assert "Catalog inserted: 0 categories, 0 products, 0 variants" in again.stdout
    assert (await api.sql("select count(*) from products"))[0][0] == n_products
    assert (await api.sql("select count(*) from categories"))[0][0] == 14


@pytest.mark.parametrize("env_name", ["production", "staging"])
async def test_a3_22_seed_refuses_staging_and_production(env_name: str) -> None:
    out = _run(
        {
            **PROD,
            "APP_ENV": env_name,
            "DATABASE_URL": "postgresql+asyncpg://api_user:Zx81-not-a-real-password@localhost:1/x",
        }
    )
    assert out.returncode == 2
    assert "Refusing to seed" in out.stderr
