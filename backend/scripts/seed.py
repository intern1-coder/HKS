"""Seed local and preview data (never production).

P0: checks the database connection and validates the SAMPLE catalog file.
A2 adds one user per role, A3 inserts the catalog, A4/A5 add quotations and a bill
(docs/DATABASE.md "Seed").

Usage: uv run python scripts/seed.py [--catalog path/to/catalog.json]
"""

import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

from app.config import get_settings
from app.db import make_engine
from app.seed_catalog import SAMPLE_CATALOG_PATH, load_catalog


async def check_database() -> str:
    engine = make_engine()
    try:
        async with engine.connect() as conn:
            name = (await conn.execute(text("select current_database()"))).scalar_one()
    finally:
        await engine.dispose()
    return str(name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=SAMPLE_CATALOG_PATH)
    parser.add_argument("--skip-db", action="store_true", help="only validate the catalog file")
    args = parser.parse_args()

    if get_settings().app_env == "production":
        print("Refusing to seed: APP_ENV is production.", file=sys.stderr)
        return 2

    catalog = load_catalog(args.catalog)
    variants = sum(len(p.variants) for p in catalog.products)
    print(
        f"Catalog OK: {len(catalog.categories)} categories, {len(catalog.products)} products, "
        f"{variants} variants ({args.catalog.name})"
    )
    if catalog.is_sample:
        print("NOTE: this is the SAMPLE placeholder catalog (D38), not the owner's item list.")

    if not args.skip_db:
        print(f"Database OK: connected to {asyncio.run(check_database())}")
    print("Nothing inserted yet: tables arrive in A2 (users) and A3 (catalog).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
