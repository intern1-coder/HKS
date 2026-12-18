"""settings, job_runs and the Procrastinate tables (milestone A6)

Revision ID: 0007_settings_jobs
Revises: 0006_bills
Create Date: 2026-12-17

Forward: table settings (one row, `id` always 1, seeded with the company details and terms printed
today), table job_runs (one row per background job run), and the Procrastinate schema (its own
tables, types and functions, named procrastinate_*) in the same database.
Rollback: drops job_runs, settings and every procrastinate_* object. Queued jobs and the owner's
edited settings are lost, so never downgrade a database in use.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from procrastinate.schema import SchemaManager
from sqlalchemy.dialects import postgresql
from sqlalchemy.util import await_only

revision: str = "0007_settings_jobs"
down_revision: str | None = "0006_bills"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

QUOTATION_TERMS = (
    "Please verify grade, size and quantity before confirming the order.\n"
    "Delivery timelines are subject to stock availability.\n"
    "Order confirmation is subject to acceptance of this quotation."
)

DROP_PROCRASTINATE = """
do $$
declare item record;
begin
    drop table if exists procrastinate_events, procrastinate_periodic_defers,
        procrastinate_workers, procrastinate_jobs cascade;
    for item in
        select p.oid::regprocedure as signature
        from pg_proc p join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = current_schema() and p.proname like 'procrastinate\\_%'
    loop
        execute 'drop function if exists ' || item.signature || ' cascade';
    end loop;
    for item in
        select t.typname from pg_type t join pg_namespace n on n.oid = t.typnamespace
        where n.nspname = current_schema() and t.typtype in ('e', 'c') and t.typname like 'procrastinate\\_%'
    loop
        execute 'drop type if exists ' || quote_ident(item.typname) || ' cascade';
    end loop;
end $$
"""


def upgrade() -> None:
    op.create_table(
        "settings",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("company_name", sa.Text(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("phones", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("quotation_terms", sa.Text(), nullable=False),
        sa.Column("bill_terms", sa.Text(), nullable=False),
        sa.Column("auto_delete_days", sa.Integer(), server_default=sa.text("15"), nullable=False),
        sa.Column("logo_key", sa.Text(), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint("id = 1", name=op.f("ck_settings_single_row")),
        sa.ForeignKeyConstraint(
            ["updated_by"], ["users.id"], name=op.f("fk_settings_updated_by_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_settings")),
    )
    op.bulk_insert(
        sa.table(
            "settings",
            sa.column("id", sa.SmallInteger),
            sa.column("company_name", sa.Text),
            sa.column("address", sa.Text),
            sa.column("phones", postgresql.ARRAY(sa.Text)),
            sa.column("quotation_terms", sa.Text),
            sa.column("bill_terms", sa.Text),
        ),
        [
            {
                "id": 1,
                "company_name": "Lakshmi Enterprises",
                "address": (
                    "2844, Halladakeri Main Rd, Lashkar Mohalla,\n"
                    "Mandi Mohalla, Mysuru, Karnataka 570001"
                ),
                "phones": ["+919784656493"],
                "quotation_terms": QUOTATION_TERMS,
                "bill_terms": "Thank you for your business.",
            }
        ],
    )
    op.create_table(
        "job_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("job", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rows_affected", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_runs")),
    )
    op.create_index("ix_job_runs_job_started_at", "job_runs", ["job", "started_at"])
    # The Procrastinate schema is many statements with $$ bodies, so send it to the driver whole.
    driver = op.get_bind().connection.driver_connection
    await_only(driver.execute(SchemaManager.get_schema()))


def downgrade() -> None:
    op.execute(DROP_PROCRASTINATE)
    op.drop_index("ix_job_runs_job_started_at", table_name="job_runs")
    op.drop_table("job_runs")
    op.drop_table("settings")
