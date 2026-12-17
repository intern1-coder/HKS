"""Real dashboard and settings (A6). Same contract as the mock in `system.py` and `admin.py`.

The dashboard counts what the Home screen shows. `new_enquiries` is 0 until the enquiries inbox
exists (A7). Settings is one row; any signed-in staff user reads it, only the owner changes it.
The 15-day auto-delete is fixed at 15 days (D19, BUSINESS_RULES section 7): `auto_delete_days` is
stored and returned, but a value other than 15 is refused until the owner decides otherwise.
"""

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.domain.quotation import KEEP_DAYS
from app.errors import ApiError
from app.models import Bill, Quotation, SettingsRow
from app.routes import quotation_api as quotations
from app.routes.deps import current_user, endpoint
from app.schemas.misc import DashboardCounts, Settings, SettingsPatch

router = APIRouter(tags=["dashboard", "settings"])
Db = Annotated[AsyncSession, Depends(get_session)]
EXPIRING_DAYS = 3  # FR-87: "expires in N days" from N <= 3
DEFAULTS = {
    "company_name": "Lakshmi Enterprises",
    "address": "Mysuru, Karnataka",
    "phones": [],
    "quotation_terms": "",
    "bill_terms": "",
}


async def _count(db: AsyncSession, *conditions: ColumnElement[bool]) -> int:
    return await db.scalar(select(func.count()).select_from(Quotation).where(*conditions)) or 0


@endpoint(
    router,
    "GET",
    "/dashboard",
    perm="quotations.view",
    response_model=DashboardCounts,
    operation_id="get_dashboard",
    real=True,
)
async def get_dashboard(db: Db) -> DashboardCounts:
    """Counts for the Home screen."""
    now: datetime = quotations.clock()
    live_bill = exists(
        select(Bill.id).where(Bill.quotation_id == Quotation.id, Bill.status != "cancelled")
    )
    bill_drafts = await db.scalar(
        select(func.count()).select_from(Bill).where(Bill.status == "draft")
    )
    return DashboardCounts(
        drafts=await _count(db, Quotation.status == "draft"),
        confirmed=await _count(db, Quotation.status == "confirmed"),
        approved_to_bill=await _count(db, Quotation.status == "approved", ~live_bill),
        bill_drafts=bill_drafts or 0,
        new_enquiries=0,
        expiring_soon=await _count(
            db,
            Quotation.status.in_(("draft", "confirmed")),
            Quotation.quoted_at <= now - timedelta(days=KEEP_DAYS - EXPIRING_DAYS),
        ),
    )


async def _row(db: AsyncSession) -> SettingsRow:
    row = await db.get(SettingsRow, 1)
    if row is None:  # the migration seeds it; recreate it if it was ever removed
        row = SettingsRow(id=1, **DEFAULTS)
        db.add(row)
        await db.flush()
    return row


def _out(row: SettingsRow) -> Settings:
    return Settings(
        company_name=row.company_name,
        address=row.address,
        phones=list(row.phones),
        quotation_terms=row.quotation_terms,
        bill_terms=row.bill_terms,
        auto_delete_days=row.auto_delete_days,
        logo_url=None,
    )


@endpoint(
    router,
    "GET",
    "/settings",
    perm="any",
    response_model=Settings,
    operation_id="get_settings",
    real=True,
)
async def get_settings(db: Db) -> Settings:
    """Company details and terms."""
    row = await _row(db)
    await db.commit()
    return _out(row)


@endpoint(
    router,
    "PATCH",
    "/settings",
    perm="settings.edit",
    response_model=Settings,
    operation_id="update_settings",
    real=True,
)
async def update_settings(body: SettingsPatch, request: Request, db: Db) -> Settings:
    """Owner only. Send only the fields to change; the same values again change nothing."""
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is None:
            raise _invalid(field, "Cannot be empty")
    days = changes.get("auto_delete_days")
    if days is not None and days != KEEP_DAYS:
        raise _invalid("auto_delete_days", f"Fixed at {KEEP_DAYS} days until the owner decides")
    if "phones" in changes:
        changes["phones"] = [p.strip() for p in changes["phones"] if p.strip()]
    row = await _row(db)
    changed = {k: v for k, v in changes.items() if getattr(row, k) != v}
    if changed:
        for field, value in changed.items():
            setattr(row, field, value)
        row.updated_at = quotations.clock()
        row.updated_by = current_user(request).id
    await db.commit()
    return _out(row)


def _invalid(field: str, message: str) -> ApiError:
    return ApiError(
        400,
        "validation_failed",
        "The request is not valid",
        {"fields": [{"field": field, "message": message}]},
    )
