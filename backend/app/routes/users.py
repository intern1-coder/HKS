"""Real user administration (A2): owner only (`users.manage`). Same contract as the mock in
`admin.py`."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service
from app.auth.security import hash_password_async
from app.db import get_session
from app.domain.passwords import password_problems
from app.errors import ApiError
from app.models import User as UserRow
from app.routes.deps import current_user, endpoint
from app.schemas.misc import User, UserCreate, UserPage, UserPatch

router = APIRouter()

_PHONE_OK = re.compile(r"^\+91[6-9]\d{9}$")


def user_out(row: UserRow) -> User:
    return User(
        id=row.id,
        email=row.email,
        full_name=row.full_name,
        phone=row.phone,
        role=row.role,
        is_active=row.is_active,
        last_login_at=row.last_login_at,
        must_change_password=row.must_change_password,
    )


def _invalid(fields: list[dict[str, str]]) -> ApiError:
    return ApiError(400, "validation_failed", "The request is not valid", {"fields": fields})


@endpoint(
    router,
    "GET",
    "/users",
    perm="users.manage",
    tags=["users"],
    response_model=UserPage,
    operation_id="list_users",
    real=True,
)
async def list_users(db: Annotated[AsyncSession, Depends(get_session)]) -> UserPage:
    """All staff accounts."""
    rows = (await db.execute(select(UserRow).order_by(UserRow.created_at, UserRow.id))).scalars()
    items = [user_out(r) for r in rows]
    return UserPage(items=items, page=1, page_size=max(len(items), 1), total=len(items))


@endpoint(
    router,
    "POST",
    "/users",
    perm="users.manage",
    tags=["users"],
    status_code=201,
    response_model=User,
    operation_id="create_user",
    real=True,
)
async def create_user(body: UserCreate, db: Annotated[AsyncSession, Depends(get_session)]) -> User:
    """Create an account with a temporary password (changed at first login)."""
    email = service.normalize_email(body.email)
    fields: list[dict[str, str]] = []
    if not service.valid_email(email):
        fields.append({"field": "email", "message": "Not a valid email address"})
    if body.phone is not None and not _PHONE_OK.match(body.phone):
        fields.append({"field": "phone", "message": "Use +91 and a 10-digit mobile number"})
    fields += [
        {"field": "temporary_password", "message": m}
        for m in password_problems(body.temporary_password, email=email)
    ]
    if fields:
        raise _invalid(fields)
    row = UserRow(
        email=email,
        password_hash=await hash_password_async(body.temporary_password),
        full_name=body.full_name.strip(),
        phone=body.phone,
        role=body.role,
        must_change_password=True,
    )
    db.add(row)
    try:
        await db.commit()
    except IntegrityError as err:
        await db.rollback()
        taken = "uq_users_email" in str(err.orig)
        message = "Already in use" if taken else "Not a valid email address"
        raise _invalid([{"field": "email", "message": message}]) from None
    return user_out(row)


@endpoint(
    router,
    "PATCH",
    "/users/{user_id}",
    perm="users.manage",
    tags=["users"],
    response_model=User,
    operation_id="update_user",
    real=True,
)
async def update_user(
    user_id: UUID,
    body: UserPatch,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    """Role, deactivate, reset password. Sessions of the user end on a role change, a
    deactivation or a password reset (docs/SECURITY.md)."""
    actor = current_user(request)
    # Lock the active owners first (fixed order), then the target: two owners changing each
    # other at the same moment cannot both succeed.
    owners = await service.lock_active_owners(db)
    if actor.id not in {o.id for o in owners}:
        # the acting owner was demoted or deactivated while this request waited for the lock
        raise ApiError(
            403, "forbidden_role", "Your role cannot do this", {"permission": "users.manage"}
        )
    row = (
        await db.execute(
            select(UserRow)
            .where(UserRow.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "User not found")
    changes = body.model_fields_set

    if body.reset_password is not None:
        problems = password_problems(body.reset_password, email=row.email)
        if problems:
            raise _invalid([{"field": "reset_password", "message": m} for m in problems])
    if "phone" in changes and body.phone is not None and not _PHONE_OK.match(body.phone):
        raise _invalid([{"field": "phone", "message": "Use +91 and a 10-digit mobile number"}])

    was_owner = row.role == "owner" and row.is_active
    new_role = body.role if body.role is not None else row.role
    new_active = body.is_active if body.is_active is not None else row.is_active
    if body.is_active is False and row.is_active and row.id == actor.id:
        raise service.refuse_owner_change("self")
    if was_owner and (new_role != "owner" or not new_active) and len(owners) <= 1:
        raise service.refuse_owner_change("last_owner")

    end_sessions = False
    if body.full_name is not None:
        row.full_name = body.full_name.strip()
    if "phone" in changes:
        row.phone = body.phone
    if new_role != row.role:
        row.role = new_role
        end_sessions = True
    if new_active != row.is_active:
        row.is_active = new_active
        end_sessions = True
    if body.reset_password is not None:
        row.password_hash = await hash_password_async(body.reset_password)
        row.must_change_password = True
        row.failed_login_count = 0
        row.locked_until = None
        end_sessions = True
    if end_sessions:
        await service.end_sessions(db, row.id)
    await db.commit()
    return user_out(row)
