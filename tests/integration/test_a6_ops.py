"""A6: the 15-day purge, the dashboard and settings, against the real app and the _test database."""

from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from support import Api, alembic
from test_a4_quotations import act, error, fields, make, reach
from test_a5_bills import draft, from_quotation, issued, save, store  # noqa: F401 (autouse)

from app.workers import app as worker_app
from app.workers import purge as purge_module
from app.workers.purge import JOB, run_purge

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
SALES, OWNER, ACCOUNTANT = "sales@example.test", "owner@example.test", "accountant@example.test"


async def age(api: Api, table: str, column: str, row: dict[str, Any], days: int) -> None:
    await api.sql(
        f"update {table} set {column} = now() - make_interval(days => :d) where id = :i",  # noqa: S608
        d=days,
        i=row["id"],
    )


async def make_aged(c: httpx.AsyncClient, api: Api, status: str, days: int) -> dict[str, Any]:
    """A quotation in `status` whose 15 days started `days` days ago."""
    q, _ = await make(c)
    if status in ("confirmed",):
        assert (await act(c, q, "confirm")).status_code == 200
    if status == "cancelled":
        assert (await act(c, q, "cancel", json={"reason": "SAMPLE: test"})).status_code == 200
    await age(api, "quotations", "quoted_at", q, days)
    return q


async def left(api: Api) -> set[str]:
    return {str(r[0]) for r in await api.sql("select id from quotations")}


async def runs(api: Api) -> list[tuple[Any, ...]]:
    rows = await api.sql("select job, rows_affected, error from job_runs order by started_at")
    return [tuple(r) for r in rows]


async def test_a6_01_old_unapproved_quotations_are_deleted(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    old_draft = await make_aged(c, api, "draft", 16)
    young_draft = await make_aged(c, api, "draft", 14)
    old_confirmed = await make_aged(c, api, "confirmed", 16)
    old_cancelled = await make_aged(c, api, "cancelled", 16)
    assert await run_purge(api.maker) == 3
    assert await left(api) == {young_draft["id"]}
    for gone in (old_draft, old_confirmed, old_cancelled):
        assert (await c.get(f"/api/quotations/{gone['id']}")).status_code == 404
    assert await runs(api) == [(JOB, 3, None)]
    # Items and events went with their quotations.
    assert (await api.sql("select count(*) from quotation_items"))[0][0] == 1
    assert (await api.sql("select count(*) from quotation_events"))[0][0] == 1


async def test_a6_01_the_edge_is_fifteen_days(api: Api, signed_in: SignedIn) -> None:
    """Deleted when quoted_at + 15 days < now: 15 days and a minute is gone, 14 d 23 h is kept."""
    c = await signed_in(SALES)
    gone, _ = await make(c)
    kept, _ = await make(c)
    await api.sql(
        "update quotations set quoted_at = now() - interval '15 days 1 minute' where id = :i",
        i=gone["id"],
    )
    await api.sql(
        "update quotations set quoted_at = now() - interval '14 days 23 hours' where id = :i",
        i=kept["id"],
    )
    assert await run_purge(api.maker) == 1
    assert await left(api) == {kept["id"]}


async def test_a6_02_approved_billed_and_billed_before_are_never_deleted(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in(SALES)
    approved, _ = await reach(c, "approved")
    billed, _ = await reach(c, "approved")
    await api.sql("update quotations set status = 'billed' where id = :i", i=billed["id"])
    # An approved quotation that had a bill cancelled, and a cancelled quotation that had one.
    again, bill = await from_quotation(c)
    await issued(c, bill)
    sales_cancel = await c.post(f"/api/bills/{bill['id']}/cancel", json={"reason": "SAMPLE"})
    assert sales_cancel.status_code == 403
    owner = await signed_in(OWNER, "owner")
    owner_cancel = await owner.post(f"/api/bills/{bill['id']}/cancel", json={"reason": "SAMPLE"})
    assert owner_cancel.status_code == 200, owner_cancel.text
    assert owner_cancel.json()["status"] == "cancelled"
    assert (await owner.get(f"/api/bills/{bill['id']}")).json()["status"] == "cancelled"
    cancelled_with_bill = again["id"]
    await api.sql("update quotations set status = 'cancelled' where id = :i", i=cancelled_with_bill)
    everything = await left(api)
    await api.sql("update quotations set quoted_at = now() - interval '30 days'")
    assert await run_purge(api.maker) == 0
    assert await left(api) == everything
    assert await runs(api) == [(JOB, 0, None)]


async def test_a6_07_old_bill_drafts_go_but_issued_bills_stay(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in(SALES)
    q, from_q = await from_quotation(c)
    direct_bill = (await save(c, draft())).json()
    other, issued_bill = await from_quotation(c)
    await issued(c, issued_bill)
    await age(api, "bills", "created_at", from_q, 16)
    await age(api, "bills", "created_at", direct_bill, 16)
    await age(api, "bills", "created_at", issued_bill, 30)
    assert await run_purge(api.maker) == 2
    rows = await api.sql("select id, status from bills")
    assert [(str(r[0]), r[1]) for r in rows] == [(issued_bill["id"], "issued")]
    kept = (await c.get(f"/api/quotations/{q['id']}")).json()
    assert (kept["status"], kept["bill_id"], kept["can_make_bill"]) == ("approved", None, True)
    assert (await c.get(f"/api/quotations/{other['id']}")).json()["status"] == "billed"


async def test_a6_06_a_second_run_deletes_nothing(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    await make_aged(c, api, "draft", 20)
    assert await run_purge(api.maker) == 1
    assert await run_purge(api.maker) == 0
    assert await runs(api) == [(JOB, 1, None), (JOB, 0, None)]


async def test_a6_09_a_failed_run_deletes_nothing_and_is_recorded(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = await signed_in(SALES)
    old = await make_aged(c, api, "draft", 20)

    async def broken(session: Any, now: Any) -> tuple[int, int]:
        await session.execute(text("delete from quotations"))
        raise RuntimeError("SAMPLE failure")

    monkeypatch.setattr(purge_module, "purge", broken)
    with pytest.raises(RuntimeError):
        await run_purge(api.maker)
    assert await left(api) == {old["id"]}
    assert await runs(api) == [(JOB, None, "RuntimeError: SAMPLE failure")]


def test_a6_10_the_purge_is_scheduled_daily_at_two_ist() -> None:
    """02:00 IST is 20:30 UTC; the worker reads the cron in UTC (DATABASE.md, Jobs)."""
    periodic = [(t.task.name, t.cron) for t in worker_app.periodic_registry.periodic_tasks.values()]
    assert periodic == [(JOB, "30 20 * * *")]


async def test_a6_04_the_dashboard_counts(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    assert (await c.get("/api/dashboard")).status_code == 200
    await make(c)  # draft, young
    old, _ = await make(c)  # draft, 13 days old: expires in 2 days
    await age(api, "quotations", "quoted_at", old, 13)
    confirmed, _ = await reach(c, "confirmed")
    await age(api, "quotations", "quoted_at", confirmed, 5)
    await reach(c, "approved")  # to bill
    with_draft, bill = await from_quotation(c)  # approved, has a bill draft
    await save(c, draft())  # a direct bill draft
    got = (await c.get("/api/dashboard")).json()
    assert got == {
        "drafts": 2,
        "confirmed": 1,
        "approved_to_bill": 1,
        "bill_drafts": 2,
        "new_enquiries": 0,
        "expiring_soon": 1,
    }
    assert with_draft["id"] and bill["id"]


async def test_a6_04_who_may_read_the_dashboard(api: Api, signed_in: SignedIn) -> None:
    anonymous = api.client()
    assert (await anonymous.get("/api/dashboard")).status_code == 401
    for email, role in ((ACCOUNTANT, "accountant"), (SALES, "sales")):
        c = await signed_in(email, role)
        assert (await c.get("/api/dashboard")).status_code == 200


async def test_a6_05_only_the_owner_changes_settings(api: Api, signed_in: SignedIn) -> None:
    sales = await signed_in(SALES)
    first = (await sales.get("/api/settings")).json()
    assert first["company_name"] == "Lakshmi Enterprises"
    assert first["auto_delete_days"] == 15
    resp = await sales.patch("/api/settings", json={"company_name": "SAMPLE Changed"})
    error(resp, 403, "forbidden_role")
    assert (await sales.get("/api/settings")).json() == first
    owner = await signed_in(OWNER, "owner")
    resp = await owner.patch(
        "/api/settings",
        json={
            "company_name": "SAMPLE Changed",
            "phones": [" +919876500100 ", ""],
            "bill_terms": "T",
        },
    )
    assert resp.status_code == 200, resp.text
    saved = resp.json()
    assert (saved["company_name"], saved["phones"], saved["bill_terms"]) == (
        "SAMPLE Changed",
        ["+919876500100"],
        "T",
    )
    assert (await sales.get("/api/settings")).json() == saved
    by = await api.sql("select updated_by from settings")
    assert by[0][0] is not None


async def test_a6_05_bad_settings_are_refused(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in(OWNER, "owner")
    before = (await owner.get("/api/settings")).json()
    for bad, field in (
        ({"company_name": ""}, "company_name"),
        ({"company_name": None}, "company_name"),
        ({"auto_delete_days": 0}, "auto_delete_days"),
        ({"auto_delete_days": 366}, "auto_delete_days"),
        ({"auto_delete_days": None}, "auto_delete_days"),
    ):
        resp = await owner.patch("/api/settings", json=bad)
        assert field in fields(resp), (bad, resp.text)
    assert (await owner.patch("/api/settings", json={"auto_delete_days": 15})).status_code == 200
    assert (await owner.get("/api/settings")).json() == before  # nothing was saved by the bad ones


async def test_a6_05_settings_guards(api: Api, signed_in: SignedIn) -> None:
    assert (await api.client().get("/api/settings")).status_code == 401
    owner = await signed_in(OWNER, "owner")
    owner.headers.pop("X-CSRF-Token")
    error(await owner.patch("/api/settings", json={"bill_terms": "T"}), 403, "csrf_failed")


async def test_a6_08_the_same_settings_again_change_nothing(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in(OWNER, "owner")
    await owner.patch("/api/settings", json={"bill_terms": "SAMPLE terms"})
    stamp = (await api.sql("select updated_at from settings"))[0][0]
    resp = await owner.patch("/api/settings", json={"bill_terms": "SAMPLE terms"})
    assert resp.status_code == 200
    assert (await api.sql("select updated_at from settings"))[0][0] == stamp


async def test_a6_11_the_settings_row_comes_back_if_it_is_missing(
    api: Api, signed_in: SignedIn
) -> None:
    await api.sql("delete from settings")
    sales = await signed_in(SALES)
    assert (await sales.get("/api/settings")).status_code == 200
    assert (await api.sql("select count(*) from settings"))[0][0] == 1
    resp = await api.client().get("/api/settings")
    assert resp.status_code == 401


async def test_a6_12_the_ops_migration(
    api: Api, test_engine: AsyncEngine, test_database_url: str
) -> None:
    schema = (
        "select table_name, column_name, data_type from information_schema.columns "
        "where table_schema = 'public' order by 1, 2"
    )
    before = await api.sql(schema)
    functions = "select count(*) from pg_proc where proname like 'procrastinate%'"
    assert (await api.sql(functions))[0][0] > 0
    try:
        alembic(test_database_url, "downgrade", "0006_bills")
        await test_engine.dispose()
        for gone in ("settings", "job_runs", "procrastinate_jobs"):
            assert (await api.sql(f"select to_regclass('{gone}')"))[0][0] is None  # noqa: S608
        assert (await api.sql(functions))[0][0] == 0
        types = "select count(*) from pg_type where typname like 'procrastinate%'"
        assert (await api.sql(types))[0][0] == 0
    finally:
        alembic(test_database_url, "upgrade", "head")
        await test_engine.dispose()
    assert await api.sql(schema) == before
    assert (await api.sql("select company_name, auto_delete_days from settings"))[0][1] == 15
    assert (await api.sql(functions))[0][0] > 0
