"""settings (one row) and job_runs (docs/DATABASE.md). Times are timestamptz in UTC."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SettingsRow(Base):
    """The one settings row: `id` is always 1 (a check constraint keeps it so)."""

    __tablename__ = "settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="single_row"),
        CheckConstraint("auto_delete_days between 1 and 365", name="auto_delete_days_range"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=1)
    company_name: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    phones: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    quotation_terms: Mapped[str] = mapped_column(Text)
    bill_terms: Mapped[str] = mapped_column(Text)
    auto_delete_days: Mapped[int] = mapped_column(Integer, server_default=text("15"))
    show_company_name: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    show_address: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    show_phone: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    show_email: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    logo_key: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class JobRun(Base):
    """One run of a background job: when, how many rows, and the error if it failed."""

    __tablename__ = "job_runs"
    __table_args__ = (Index("ix_job_runs_job_started_at", "job", "started_at"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    job: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rows_affected: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
