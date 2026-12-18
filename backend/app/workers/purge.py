"""The auto-delete (docs/BUSINESS_RULES.md section 7, FR-85 to FR-87, D19, D60).

The keep days come from Settings (`auto_delete_days`, 15 by default). One run is one transaction.
It deletes quotations that were never approved (`draft`, `confirmed` or `cancelled`) whose
`quoted_at` is older than the keep days, and bill drafts created more than the keep days ago.
It never deletes an approved or billed quotation, a quotation that has any bill, or an issued or
cancelled bill. Deleting a bill draft leaves its quotation approved. Running it
twice gives the same result: the second run finds nothing left to delete.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.quotation import KEEP_DAYS
from app.models import Bill, JobRun, Quotation, SettingsRow

JOB = "purge_unapproved_quotations"
PURGED_STATUSES = ("draft", "confirmed", "cancelled")


async def purge(session: AsyncSession, now: datetime) -> tuple[int, int]:
    """Delete what is past the keep days; return (quotations deleted, bill drafts deleted).

    The caller commits. Items and events go with their quotation or bill (cascade).
    """
    days = await session.scalar(select(SettingsRow.auto_delete_days)) or KEEP_DAYS
    cutoff = now - timedelta(days=days)
    quotations = await session.execute(
        delete(Quotation)
        .where(
            Quotation.status.in_(PURGED_STATUSES),
            Quotation.quoted_at < cutoff,
            ~exists(select(Bill.id).where(Bill.quotation_id == Quotation.id)),
        )
        .returning(Quotation.id)
    )
    bills = await session.execute(
        delete(Bill).where(Bill.status == "draft", Bill.created_at < cutoff).returning(Bill.id)
    )
    return len(quotations.all()), len(bills.all())


async def run_purge(maker: async_sessionmaker[AsyncSession], now: datetime | None = None) -> int:
    """Purge in one transaction and record a `job_runs` row; return the rows deleted."""
    started = now or datetime.now(UTC)
    try:
        async with maker() as session, session.begin():
            quotations, bills = await purge(session, started)
            session.add(
                JobRun(
                    job=JOB,
                    started_at=started,
                    finished_at=datetime.now(UTC),
                    rows_affected=quotations + bills,
                )
            )
        return quotations + bills
    except Exception as error:
        # The deletes rolled back; keep a record that the run failed, then let the worker log it.
        async with maker() as session, session.begin():
            session.add(
                JobRun(
                    job=JOB,
                    started_at=started,
                    finished_at=datetime.now(UTC),
                    error=f"{type(error).__name__}: {error}"[:500],
                )
            )
        raise
