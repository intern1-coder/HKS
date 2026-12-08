"""Procrastinate background jobs. Tasks (purge, PDFs, push) are added in later milestones."""

import procrastinate

from app.config import get_settings


def _conninfo() -> str:
    # Procrastinate uses psycopg 3, so drop the SQLAlchemy driver suffix.
    return get_settings().database_url.replace("postgresql+asyncpg://", "postgresql://")


app = procrastinate.App(connector=procrastinate.PsycopgConnector(conninfo=_conninfo()))


@app.task(name="noop")
async def noop() -> None:
    """Placeholder task so the worker starts with a registered task."""
