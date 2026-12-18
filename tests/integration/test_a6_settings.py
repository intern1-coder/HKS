"""A6, decision D60: the owner sets the auto-delete days and chooses which company details print."""

from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import DBAPIError
from support import Api
from test_a4_pdf import flat, pages, renders
from test_a4_quotations import fields, make, reach
from test_a5_bills import direct, issued, store  # noqa: F401 (autouse)

from app.workers.purge import run_purge

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
SALES, OWNER = "sales@example.test", "owner@example.test"
SWITCHES = ("show_company_name", "show_address", "show_phone", "show_email")
PHONE, ADDRESS, EMAIL = "9784656493", "Halladakeri", "lakshmienterprises8998@gmail.com"


async def set_days(api: Api, days: int) -> None:
    await api.sql("update settings set auto_delete_days = :d", d=days)


async def old(api: Api, q: dict[str, Any], days: int) -> None:
    await api.sql(
        "update quotations set quoted_at = now() - make_interval(days => :d) where id = :i",
        d=days,
        i=q["id"],
    )


async def test_a6_13_days_from_one_to_365_are_saved(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in(OWNER, "owner")
    assert (await owner.get("/api/settings")).json()["auto_delete_days"] == 15
    for days in (1, 30, 365, 15):
        resp = await owner.patch("/api/settings", json={"auto_delete_days": days})
        assert resp.status_code == 200, resp.text
        assert resp.json()["auto_delete_days"] == days
        assert (await owner.get("/api/settings")).json()["auto_delete_days"] == days
    for bad in (0, -1, 366, 1.5, "30"):
        resp = await owner.patch("/api/settings", json={"auto_delete_days": bad})
        assert "auto_delete_days" in fields(resp), (bad, resp.text)
    assert (await owner.get("/api/settings")).json()["auto_delete_days"] == 15


async def test_a6_14_the_database_refuses_days_outside_the_range(api: Api) -> None:
    insert = (
        "insert into settings (id, company_name, address, quotation_terms, bill_terms, "
        "auto_delete_days) values (1, 'SAMPLE', 'SAMPLE', '', '', :d)"
    )
    for bad in (0, 366):
        with pytest.raises(DBAPIError):
            await api.sql(insert, d=bad)
    assert (await api.sql("select count(*) from settings"))[0][0] == 0
    await api.sql(insert, d=365)
    with pytest.raises(DBAPIError):
        await api.sql("update settings set auto_delete_days = 0")


async def test_a6_15_the_purge_uses_the_saved_days(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    owner = await signed_in(OWNER, "owner")
    six, _ = await make(c)
    four, _ = await make(c)
    await old(api, six, 6)
    await old(api, four, 4)
    assert (await owner.patch("/api/settings", json={"auto_delete_days": 5})).status_code == 200
    assert await run_purge(api.maker) == 1
    left = {str(r[0]) for r in await api.sql("select id from quotations")}
    assert left == {four["id"]}
    # A longer keep time keeps what the default 15 days would delete.
    sixteen, _ = await make(c)
    await old(api, sixteen, 16)
    await set_days(api, 30)
    assert await run_purge(api.maker) == 0
    await set_days(api, 15)
    assert await run_purge(api.maker) == 1


async def test_a6_16_approved_quotations_stay_however_short_the_days(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in(SALES)
    approved, _ = await reach(c, "approved")
    await old(api, approved, 100)
    await set_days(api, 1)
    assert await run_purge(api.maker) == 0
    assert (await c.get(f"/api/quotations/{approved['id']}")).status_code == 200


async def test_a6_17_expires_in_and_the_dashboard_follow_the_saved_days(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in(SALES)
    owner = await signed_in(OWNER, "owner")
    q, _ = await make(c)
    assert (await c.get(f"/api/quotations/{q['id']}")).json()["expires_in_days"] == 15
    assert (await c.get("/api/dashboard")).json()["expiring_soon"] == 0
    await owner.patch("/api/settings", json={"auto_delete_days": 30})
    detail = (await c.get(f"/api/quotations/{q['id']}")).json()
    assert detail["expires_in_days"] == 30
    listed = (await c.get("/api/quotations")).json()["items"]
    assert [i["expires_in_days"] for i in listed] == [30]
    await old(api, q, 27)  # 3 days left of 30
    assert (await c.get("/api/dashboard")).json()["expiring_soon"] == 1
    await old(api, q, 12)  # 18 days left of 30
    assert (await c.get("/api/dashboard")).json()["expiring_soon"] == 0
    await owner.patch("/api/settings", json={"auto_delete_days": 15})
    assert (await c.get("/api/dashboard")).json()["expiring_soon"] == 1  # 3 days left of 15


async def test_a6_18_the_print_switches_default_on_and_are_saved(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES)
    owner = await signed_in(OWNER, "owner")
    first = (await sales.get("/api/settings")).json()
    assert [first[s] for s in SWITCHES] == [True] * 4
    error = await sales.patch("/api/settings", json={"show_phone": False})
    assert error.status_code == 403
    resp = await owner.patch("/api/settings", json={"show_phone": False, "show_email": False})
    assert resp.status_code == 200, resp.text
    assert [resp.json()[s] for s in SWITCHES] == [True, True, False, False]
    assert (await sales.get("/api/settings")).json() == resp.json()
    for bad in ({"show_phone": None}, {"show_address": "maybe"}):
        assert fields(await owner.patch("/api/settings", json=bad))
    # The company details themselves are not part of the switches and stay as they are.
    assert resp.json()["company_name"] == first["company_name"]


async def quotation_text(c: httpx.AsyncClient, q: dict[str, Any]) -> str:
    resp = await c.get(f"/api/quotations/{q['id']}/pdf")
    assert resp.status_code == 200, resp.text
    return flat(" ".join(pages(resp.content)))


MARKS = {
    "show_company_name": "lakshmi enterprises",
    "show_address": ADDRESS.lower(),
    "show_phone": PHONE,
    "show_email": EMAIL,
}


@renders
@pytest.mark.parametrize("off", SWITCHES)
async def test_a6_19_the_quotation_pdf_hides_what_is_switched_off(
    api: Api, signed_in: SignedIn, off: str
) -> None:
    c = await signed_in(SALES)
    q, _ = await reach(c, "confirmed")
    everything = (await quotation_text(c, q)).lower()
    assert all(mark in everything for mark in MARKS.values())
    await api.sql(f"update settings set {off} = false")  # noqa: S608
    text = (await quotation_text(c, q)).lower()
    for switch, mark in MARKS.items():
        assert (mark in text) == (switch != off), (off, mark)
    # The number and the total are not touched by the switches.
    assert q["number"].lower() in text and "total" in text


@renders
async def test_a6_20_every_switch_off_still_gives_a_complete_quotation(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in(SALES)
    q, _ = await reach(c, "confirmed")
    await c.get("/api/settings")  # the tests start without the row; this makes it
    await api.sql(
        "update settings set show_company_name = false, show_address = false, "
        "show_phone = false, show_email = false"
    )
    text = await quotation_text(c, q)
    for part in (PHONE, ADDRESS, EMAIL):
        assert part not in text
    assert q["number"] in text and "TOTAL" in text


@renders
async def test_a6_21_a_bill_keeps_the_switches_it_was_issued_with(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in(OWNER, "owner")
    await c.get("/api/settings")  # the tests start without the row; this makes it
    await api.sql("update settings set show_email = false, show_address = false")
    bill, _ = await direct(c)
    done = await issued(c, bill)
    text = flat(" ".join(pages((await c.get(f"/api/bills/{done['id']}/pdf")).content)))
    assert PHONE in text and EMAIL not in text and ADDRESS not in text
    snap = (await api.sql("select snapshot from bills where id = :i", i=done["id"]))[0][0]
    assert snap["company"]["show_email"] is False and snap["company"]["show_phone"] is True
    # Turning them on afterwards does not touch the issued bill.
    await api.sql("update settings set show_email = true, show_address = true")
    again = flat(" ".join(pages((await c.get(f"/api/bills/{done['id']}/pdf")).content)))
    assert again == text
    # A later bill picks up the new choice.
    later, _ = await direct(c)
    done2 = await issued(c, later)
    both = flat(" ".join(pages((await c.get(f"/api/bills/{done2['id']}/pdf")).content)))
    assert EMAIL in both and ADDRESS in both


def test_a6_22_an_old_snapshot_without_switches_prints_everything() -> None:
    from app.schemas.bills import CompanySnapshot

    old_snapshot = CompanySnapshot.model_validate(
        {"name": "N", "phone": "1", "address": ["a", "b"], "email": "e"}
    )
    assert (old_snapshot.show_name, old_snapshot.show_address) == (True, True)
    assert (old_snapshot.show_phone, old_snapshot.show_email) == (True, True)
