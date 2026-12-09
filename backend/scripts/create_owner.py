"""Create the first owner account (any environment, including production).

Reads SEED_OWNER_EMAIL and SEED_OWNER_PASSWORD from the environment (names only in .env.example).
Refuses a synthetic example address and any weak or default password. Never prints the password.
Does nothing when the email already exists.

Usage: SEED_OWNER_EMAIL=... SEED_OWNER_PASSWORD=... uv run python scripts/create_owner.py
"""

import asyncio
import os
import sys

from app.auth.bootstrap import create_user, owner_input_problems
from app.db import SessionLocal, engine


async def run(email: str, password: str) -> bool:
    try:
        async with SessionLocal() as db:
            return await create_user(db, email, "owner", "Owner", password)
    finally:
        await engine.dispose()


def main() -> int:
    email = os.environ.get("SEED_OWNER_EMAIL", "")
    password = os.environ.get("SEED_OWNER_PASSWORD", "")
    if not email or not password:
        print("Refusing: set SEED_OWNER_EMAIL and SEED_OWNER_PASSWORD.", file=sys.stderr)
        return 2
    problems = owner_input_problems(email, password)
    if problems:
        print("Refusing to create the owner:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 2
    created = asyncio.run(run(email, password))
    print(
        "Owner created."
        if created
        else "An account with that email already exists; nothing changed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
