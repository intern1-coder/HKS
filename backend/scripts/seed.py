"""Seed local and preview data (never production).

P0: checks the database connection and validates the DUMMY (SAMPLE) catalog file.
A2 adds one synthetic user per role (local and test only), A3 inserts the catalog (sample
dummy data, local and test only), A4/A5 add quotations and a bill
(docs/DATABASE.md "Seed").

Usage: uv run python scripts/seed.py [--catalog path/to/catalog.json]
"""

import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

from app.auth.bootstrap import create_user, generated_password
from app.config import get_settings
from app.db import SessionLocal, engine, make_engine
from app.domain.permissions import ROLES
from app.seed_catalog import SAMPLE_CATALOG_PATH, insert_catalog, load_catalog


async def check_database() -> str:
    engine = make_engine()
    try:
        async with engine.connect() as conn:
            name = (await conn.execute(text("select current_database()"))).scalar_one()
    finally:
        await engine.dispose()
    return str(name)


async def seed_catalog(path: Path) -> dict[str, int]:
    try:
        async with SessionLocal() as db:
            return await insert_catalog(db, load_catalog(path))
    finally:
        await engine.dispose()


async def seed_users() -> list[tuple[str, str]]:
    """One synthetic user per role. Returns (email, password) for the ones created, so the
    passwords can be shown once; nothing is stored in plain text."""
    created: list[tuple[str, str]] = []
    try:
        async with SessionLocal() as db:
            for role in ROLES:
                email, password = f"{role}@example.test", generated_password()
                if await create_user(
                    db, email, role, f"Sample {role.title()}", password, must_change_password=False
                ):
                    created.append((email, password))
    finally:
        await engine.dispose()
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=SAMPLE_CATALOG_PATH)
    parser.add_argument("--skip-db", action="store_true", help="only validate the catalog file")
    args = parser.parse_args()

    if get_settings().app_env in ("staging", "production"):
        print("Refusing to seed: sample data is for local and test only.", file=sys.stderr)
        print("Create the first owner with scripts/create_owner.py.", file=sys.stderr)
        return 2

    catalog = load_catalog(args.catalog)
    variants = sum(len(p.variants) for p in catalog.products)
    print(
        f"Catalog OK: {len(catalog.categories)} categories, {len(catalog.products)} products, "
        f"{variants} variants ({args.catalog.name})"
    )
    if catalog.is_sample:
        print(
            "NOTE: this is the DUMMY (SAMPLE) catalog (D38), not the owner's item list or prices."
        )

    if not args.skip_db:
        print(f"Database OK: connected to {asyncio.run(check_database())}")
        created = asyncio.run(seed_users())
        for email, password in created:
            print(f"User created: {email}  password (shown once): {password}")
        if not created:
            print("Sample users already exist; nothing changed.")
        made = asyncio.run(seed_catalog(args.catalog))
        print(
            f"Catalog inserted: {made['categories']} categories, {made['products']} products, "
            f"{made['variants']} variants (existing slugs are left alone)."
        )
    print("For demo quotations and bills run scripts/seed_demo.py (see docs/DATABASE.md, Seed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
