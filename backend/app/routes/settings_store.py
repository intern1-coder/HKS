"""Reads of the one settings row, shared by the settings, quotation and bill routes."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.quotation import KEEP_DAYS
from app.models import SettingsRow

DEFAULTS = {
    "company_name": "Lakshmi Enterprises",
    "address": "Mysuru, Karnataka",
    "phones": [],
    "quotation_terms": "",
    "bill_terms": "",
}


async def settings_row(db: AsyncSession) -> SettingsRow:
    """The settings row. The migration seeds it; it is recreated if it was ever removed."""
    row = await db.get(SettingsRow, 1)
    if row is None:
        row = SettingsRow(id=1, **DEFAULTS)
        db.add(row)
        await db.flush()
    return row


async def keep_days(db: AsyncSession) -> int:
    """Days before the auto-delete, from Settings (D60); 15 if the row is missing."""
    return await db.scalar(select(SettingsRow.auto_delete_days)) or KEEP_DAYS
