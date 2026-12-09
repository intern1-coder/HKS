"""Creating accounts outside the API: the first owner (any environment) and the local seed users."""

import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service
from app.auth.security import hash_password_async
from app.domain.passwords import password_problems
from app.models import User

# Domains that only belong in synthetic data; a real owner account never uses them.
SYNTHETIC_DOMAINS = ("example.test", "example.com", "example.org", "example.net", "localhost")


def owner_input_problems(email: str, password: str) -> list[str]:
    """Why these values must not become the first owner's login (no values in the messages)."""
    found: list[str] = []
    normal = service.normalize_email(email)
    if not service.valid_email(normal):
        found.append("SEED_OWNER_EMAIL is not a valid email address")
    elif normal.rsplit("@", 1)[1] in SYNTHETIC_DOMAINS or normal.endswith(".test"):
        found.append("SEED_OWNER_EMAIL must be a real address, not a synthetic example domain")
    found += [f"SEED_OWNER_PASSWORD {m}" for m in password_problems(password, email=normal)]
    return found


async def create_user(
    db: AsyncSession,
    email: str,
    role: str,
    full_name: str,
    password: str,
    *,
    must_change_password: bool = True,
) -> bool:
    """Insert the user unless the email exists. Returns True when it was created."""
    normal = service.normalize_email(email)
    if (await db.execute(select(User.id).where(User.email == normal))).first() is not None:
        return False
    db.add(
        User(
            email=normal,
            password_hash=await hash_password_async(password),
            full_name=full_name,
            role=role,
            must_change_password=must_change_password,
        )
    )
    await db.commit()
    return True


def generated_password() -> str:
    return secrets.token_urlsafe(18)
