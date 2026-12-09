"""Login, sessions and the user rules (lockout, last-owner guard). Routes commit; this does not."""

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import security
from app.config import get_settings
from app.errors import ApiError
from app.models import User, UserSession

SESSION_LIFETIME = timedelta(days=30)  # FR-03: counter phones stay signed in
LOCK_AFTER_FAILURES = 5
LOCK_FOR = timedelta(minutes=15)
LAST_SEEN_EVERY = timedelta(minutes=5)

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def utcnow() -> datetime:
    return datetime.now(UTC)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def valid_email(email: str) -> bool:
    return len(email) <= 254 and _EMAIL.match(email) is not None


@dataclass
class LoginOutcome:
    status: str  # "ok", "bad_credentials" or "locked"
    user: User | None = None
    token: str | None = None
    csrf: str | None = None
    locked_until: datetime | None = None


async def authenticate(
    db: AsyncSession, email: str, password: str, user_agent: str | None
) -> LoginOutcome:
    """Check a login. The caller commits whatever the outcome (failures are counted)."""
    now = utcnow()
    user = (
        await db.execute(
            select(User)
            .where(User.email == normalize_email(email))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if user is None:
        await security.verify_password_async(security.DUMMY_HASH, password)
        return LoginOutcome("bad_credentials")
    if user.locked_until is not None and user.locked_until > now:
        return LoginOutcome("locked", locked_until=user.locked_until)
    if not user.is_active:
        await security.verify_password_async(security.DUMMY_HASH, password)
        return LoginOutcome("bad_credentials")
    if not await security.verify_password_async(user.password_hash, password):
        user.failed_login_count += 1
        if user.failed_login_count >= LOCK_AFTER_FAILURES:
            user.locked_until = now + LOCK_FOR
            user.failed_login_count = 0
        return LoginOutcome("bad_credentials")

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    key = get_settings().session_key
    token, csrf = security.new_token(), security.new_token()
    db.add(
        UserSession(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=security.digest(key, token),
            csrf_hash=security.digest(key, csrf),
            expires_at=now + SESSION_LIFETIME,
            last_seen_at=now,
            user_agent=user_agent[:255] if user_agent else None,
        )
    )
    return LoginOutcome("ok", user=user, token=token, csrf=csrf)


async def find_session(db: AsyncSession, token: str) -> tuple[UserSession, User] | None:
    """The live session and its active user for a cookie value, or None."""
    row = (
        await db.execute(
            select(UserSession, User)
            .join(User, User.id == UserSession.user_id)
            .where(
                UserSession.token_hash == security.digest(get_settings().session_key, token),
                UserSession.expires_at > utcnow(),
                User.is_active.is_(True),
            )
        )
    ).first()
    return None if row is None else (row[0], row[1])


async def end_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(delete(UserSession).where(UserSession.user_id == user_id))


async def lock_active_owners(db: AsyncSession) -> list[User]:
    """Lock every active owner row in a fixed order so concurrent changes cannot all succeed."""
    return list(
        (
            await db.execute(
                select(User)
                .where(User.role == "owner", User.is_active.is_(True))
                .order_by(User.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalars()
    )


def refuse_owner_change(reason: str) -> ApiError:
    text = {
        "self": "You cannot deactivate your own account",
        "last_owner": "There must always be one active owner",
    }[reason]
    return ApiError(409, "owner_protected", text, {"reason": reason})
