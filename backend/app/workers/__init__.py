"""Procrastinate background jobs. A6 adds the daily purge; PDFs and push come later.

The worker is `procrastinate --app=app.workers.app worker`. Its tables are installed by Alembic
migration 0007, so the worker container starts after `alembic upgrade head`.
"""

import procrastinate

from app.config import get_settings


def _conninfo() -> str:
    # Procrastinate uses psycopg 3, so drop the SQLAlchemy driver suffix.
    return get_settings().database_url.replace("postgresql+asyncpg://", "postgresql://")


app = procrastinate.App(connector=procrastinate.PsycopgConnector(conninfo=_conninfo()))


@app.task(name="noop")
async def noop() -> None:
    """Placeholder task so the worker starts with a registered task."""


# 02:00 IST is 20:30 UTC of the day before; Procrastinate reads the cron expression in UTC.
@app.periodic(cron="30 20 * * *")
@app.task(name="purge_unapproved_quotations", queueing_lock="purge_unapproved_quotations")
async def purge_unapproved_quotations(timestamp: int) -> int:
    """Delete quotations and bill drafts older than 15 days (BUSINESS_RULES section 7)."""
    from app.db import SessionLocal
    from app.workers.purge import run_purge

    return await run_purge(SessionLocal)
