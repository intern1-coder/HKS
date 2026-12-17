"""A5: bills against the real app and the _test database (PDF layout is in test_a5_pdf.py).

Object storage is replaced by a dictionary. Where Pango is missing the renderer is replaced too, so
the rules still run; with Pango (API image, CI) the real renderer is used.
"""

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from support import Api, alembic
from test_a4_quotations import act, again, error, fields, get, line, pipe, put, reach

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
IST = timezone(timedelta(hours=5, minutes=30))
SALES, OWNER = "sales@example.test", "owner@example.test"


def _can_render() -> bool:
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


@pytest.fixture(autouse=True)
def store(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """The private bucket, in memory."""
    kept: dict[str, bytes] = {}
    monkeypatch.setattr("app.routes.bill_api.put_pdf", kept.__setitem__)
    monkeypatch.setattr("app.routes.bill_api.get_pdf", kept.__getitem__)
    if not _can_render() and not os.environ.get("REQUIRE_PDF"):
        monkeypatch.setattr(
            "app.routes.bill_api.render_bill",
            lambda snap, cancelled=False: f"%PDF {snap.number} {cancelled}".encode(),
        )
    return kept


def set_clock(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr("app.routes.bill_api.clock", lambda: moment)


def item(**over: Any) -> dict[str, Any]:
    return line(**over)


def draft(**over: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "customer": {"name": "Sample Walk-in", "phone": "+919876500002", "town": "Mysuru"},
        "items": [item()],
    }
    out.update(over)
    return out


def kg_pipe(**over: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "description": "SAMPLE SS Pipe",
        "unit": "length",
        "quantity": "10",
        "length_option": "20ft",
        "pricing_basis": "per_kg",
        "rate_paise": 24500,
    }
    values.update(over)
    return line(**values)


async def save(
    c: httpx.AsyncClient, payload: dict[str, Any], bill_id: str | None = None
) -> httpx.Response:
    return await c.put(f"/api/bills/{bill_id or uuid.uuid4()}", json=payload)


async def direct(c: httpx.AsyncClient, **over: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    sent = draft(**over)
    resp = await save(c, sent)
    assert resp.status_code == 201, resp.text
    return resp.json(), sent


def resend(bill: dict[str, Any], **over: Any) -> dict[str, Any]:
    """The next save of a draft as a client would send it back."""
    keep = (
        "id product_id variant_id description unit quantity length_option sheet_width_mm "
        "sheet_length_mm thickness_mm pricing_basis rate_paise actual_grams note"
    ).split()
    body = {
        "version": bill["version"],
        "customer": {k: v for k, v in bill["customer"].items() if k != "customer_id"},
        "items": [{k: i[k] for k in keep} for i in bill["items"]],
        "discount_paise": bill["discount_paise"],
        "round_off": bill["round_off_paise"] != 0,
    }
    body.update(over)
    return body


async def from_quotation(
    c: httpx.AsyncClient, **over: Any
) -> tuple[dict[str, Any], dict[str, Any]]:
    q, _ = await reach(c, "approved", **over)
    resp = await act(c, q, "bill")
    assert resp.status_code == 201, resp.text
    return await get(c, q), resp.json()


async def issue(
    c: httpx.AsyncClient, bill: dict[str, Any], *, checked: Any = True, version: int | None = None
) -> httpx.Response:
    return await c.post(
        f"/api/bills/{bill['id']}/issue",
        json={"version": version or bill["version"], "checked": checked},
    )


async def issued(c: httpx.AsyncClient, bill: dict[str, Any]) -> dict[str, Any]:
    resp = await issue(c, bill)
    assert resp.status_code == 200, resp.text
    out: dict[str, Any] = resp.json()
    return out


async def cancel(c: httpx.AsyncClient, bill: dict[str, Any]) -> httpx.Response:
    return await c.post(f"/api/bills/{bill['id']}/cancel", json={"reason": "SAMPLE: wrong item"})


async def read(c: httpx.AsyncClient, bill: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = (await c.get(f"/api/bills/{bill['id']}")).json()
    return out


async def bill_events(api: Api, bill: dict[str, Any]) -> list[str]:
    rows = await api.sql(
        "select type from bill_events where bill_id = :b order by created_at, id", b=bill["id"]
    )
    return [r[0] for r in rows]


async def test_a5_01_make_bill_copies_the_lines(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    q, bill = await from_quotation(c, items=[line(), pipe()])
    assert (bill["status"], bill["number"], bill["quotation_id"]) == ("draft", None, q["id"])
    assert bill["quotation_number"] == q["number"]
    assert bill["customer"] == q["customer"]
    same = (
        "position description size_label unit quantity length_option pricing_basis rate_paise note"
    ).split()
    for mine, theirs in zip(bill["items"], q["items"], strict=True):
        assert {k: mine[k] for k in same} == {k: theirs[k] for k in same}
        assert mine["actual_grams"] is None
    assert [i["amount_paise"] for i in bill["items"]] == [204000, 0]
    assert bill["total_paise"] == 204000
    assert bill["has_pdf"] is False


async def test_a5_02_draft_edits_leave_the_quotation_alone(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    q, bill = await from_quotation(c, items=[line(), line(description="SAMPLE SS Tee")])
    sent = resend(bill)
    sent["items"] = [{**sent["items"][1], "quantity": "5", "rate_paise": 9000}, item()]
    resp = await save(c, sent, bill["id"])
    assert resp.status_code == 200, resp.text
    saved = resp.json()
    assert [i["amount_paise"] for i in saved["items"]] == [45000, 204000]
    assert (saved["total_paise"], saved["version"]) == (249000, bill["version"] + 1)
    after = await get(c, q)
    assert (after["items"], after["total_paise"], after["version"]) == (
        q["items"],
        q["total_paise"],
        q["version"],
    )


async def test_a5_03_weights_set_the_amount(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    bill, _ = await direct(c, items=[kg_pipe()])
    assert bill["total_paise"] == 0
    sent = resend(bill)
    sent["items"][0]["actual_grams"] = 180250
    saved = (await save(c, sent, bill["id"])).json()
    assert saved["items"][0]["amount_paise"] == 4416125
    assert saved["total_paise"] == 4416125
    assert await bill_events(api, bill) == ["created", "weights_entered"]


@pytest.mark.parametrize("status", ["draft", "confirmed"])
async def test_a5_04_only_approved_quotations_are_billed(
    api: Api, signed_in: SignedIn, status: str
) -> None:
    c = await signed_in(SALES)
    q, _ = await reach(c, status)
    details = error(await act(c, q, "bill"), 409, "invalid_transition")
    assert details == {"from": status, "to": "billed"}


async def test_a5_05_and_06_issue_needs_the_tick_and_weights(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    bill, _ = await direct(c, items=[item(), kg_pipe()])
    error(await issue(c, bill, checked=False), 409, "not_checked")
    details = error(await issue(c, bill), 409, "weights_missing")
    assert details["item_ids"] == [bill["items"][1]["id"]]
    assert (await read(c, bill))["status"] == "draft"


async def test_a5_07_issue_freezes_the_bill(
    api: Api, signed_in: SignedIn, store: dict[str, bytes]
) -> None:
    c = await signed_in(SALES)
    q, bill = await from_quotation(c)
    done = await issued(c, bill)
    assert (done["status"], done["number"]) == ("issued", "LE/B/0001")
    assert done["items"] == bill["items"]
    assert done["checked_confirmed"] and done["has_pdf"] and done["issued_by"]
    age = datetime.now(UTC) - datetime.fromisoformat(done["issued_at"])
    assert abs(age.total_seconds()) < 60
    rows = await api.sql("select snapshot, pdf_key from bills where id = :b", b=bill["id"])
    snapshot, key = rows[0]
    assert snapshot["number"] == "LE/B/0001"
    assert snapshot["quotation_number"] == q["number"]
    assert snapshot["items"] == done["items"]
    assert snapshot["total_paise"] == done["total_paise"]
    assert list(store) == [key]
    after = await get(c, q)
    assert after["status"] == "billed" and after["billed_at"]


async def test_a5_08_one_live_bill_per_quotation(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    q, bill = await from_quotation(c)
    assert error(await act(c, q, "bill"), 409, "bill_exists") == {"bill_id": bill["id"]}
    await issued(c, bill)
    assert error(await act(c, q, "bill"), 409, "bill_exists") == {"bill_id": bill["id"]}


async def test_a5_09_and_37_a_bill_locks_the_quotation(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(OWNER, "owner")
    q, sent = await reach(c, "approved")
    q = (await act(c, q, "lock", json={"locked": False})).json()
    bill = (await act(c, q, "bill")).json()
    held = await get(c, q)
    assert held["bill_id"] == bill["id"]
    assert held["locked"] is True and held["can_make_bill"] is False
    changed = again(held, sent, items=[*sent["items"], line()])
    error(await put(c, changed, q["id"]), 409, "quotation_locked")
    error(await act(c, held, "lock", json={"locked": False}), 409, "quotation_locked")
    error(await act(c, held, "cancel"), 409, "quotation_locked")
    assert (await put(c, again(held, sent), q["id"])).status_code == 200
    assert (await c.get("/api/quotations")).json()["items"][0]["bill_number"] is None

    assert (await c.delete(f"/api/bills/{bill['id']}")).status_code == 204
    free = await get(c, q)
    assert (free["bill_id"], free["can_make_bill"], free["status"]) == (None, True, "approved")
    changed = again(free, changed)
    assert (await put(c, changed, q["id"])).status_code == 200

    done = await issued(c, (await act(c, q, "bill")).json())
    billed = await get(c, q)
    error(await put(c, again(billed, sent), q["id"]), 409, "quotation_locked")
    error(await act(c, billed, "cancel"), 409, "quotation_locked")
    assert (await c.get("/api/quotations")).json()["items"][0]["bill_number"] == done["number"]


async def test_a5_10_and_38_cancel_and_bill_again(api: Api, signed_in: SignedIn) -> None:
    sales = await signed_in(SALES)
    owner = await signed_in(OWNER, "owner")
    q, bill = await from_quotation(sales)
    error(await cancel(owner, bill), 409, "invalid_transition")
    first = await issued(sales, bill)
    assert error(await cancel(sales, first), 403, "forbidden_role") == {
        "permission": "bills.cancel"
    }
    resp = await cancel(owner, first)
    assert resp.status_code == 200, resp.text
    gone = resp.json()
    assert (gone["status"], gone["number"], gone["cancel_reason"]) == (
        "cancelled",
        "LE/B/0001",
        "SAMPLE: wrong item",
    )
    assert gone["cancelled_at"]
    error(await cancel(owner, gone), 409, "invalid_transition")
    back = await get(sales, q)
    assert (back["status"], back["billed_at"], back["bill_id"]) == ("approved", None, None)
    assert back["can_make_bill"] is True

    second = await issued(sales, (await act(sales, q, "bill")).json())
    assert second["number"] == "LE/B/0002"
    events = (await sales.get(f"/api/quotations/{q['id']}/events")).json()
    kinds = [e["type"] for e in events]
    assert kinds.count("billed") == 2 and kinds.count("bill_cancelled") == 1
    who = (await sales.get(f"/api/customers/{q['customer']['customer_id']}")).json()
    assert sorted(b["number"] for b in who["bills"]) == ["LE/B/0001", "LE/B/0002"]


async def test_a5_11_the_issued_bill_ignores_the_catalog(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(OWNER, "owner")
    from test_a3_catalog import make_category, make_product

    product = await make_product(c, (await make_category(c))["id"])
    variant = product["variants"][0]
    sold = item(
        product_id=product["id"],
        variant_id=variant["id"],
        description=product["name"],
        unit=product["selling_unit"],
        pricing_basis=product["pricing_basis"],
        quantity="2",
        length_option=variant["length_option"],
        actual_grams=1000 if product["pricing_basis"] == "per_kg" else None,
    )
    bill, _ = await direct(c, items=[sold])
    done = await issued(c, bill)
    assert done["items"][0]["size_label"] == variant["label"]
    resp = await c.patch(f"/api/products/{product['id']}", json={"name": "SAMPLE Renamed"})
    assert resp.status_code == 200, resp.text
    assert (await read(c, done))["items"] == done["items"]


async def test_a5_12_and_34_issue_refusals(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(OWNER, "owner")
    empty, _ = await direct(c, items=[])
    assert fields(await issue(c, empty)) == ["items"]
    bill, _ = await direct(c)
    saved = (await save(c, resend(bill, items=[item()]), bill["id"])).json()
    details = error(await issue(c, saved, version=bill["version"]), 409, "version_conflict")
    assert details["server"]["version"] == saved["version"]
    assert fields(await issue(c, saved, checked="true")) == ["checked"]
    done = await issued(c, saved)
    error(await issue(c, done), 409, "invalid_transition")
    gone = (await cancel(c, done)).json()
    error(await issue(c, gone), 409, "invalid_transition")


async def test_a5_14_issued_bills_cannot_be_changed(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    _, bill = await from_quotation(c)
    done = await issued(c, bill)
    error(await save(c, resend(done), done["id"]), 409, "invalid_transition")
    details = error(await c.delete(f"/api/bills/{done['id']}"), 409, "invalid_transition")
    assert details == {"from": "issued"}
    q, second = await from_quotation(c)
    assert (await c.delete(f"/api/bills/{second['id']}")).status_code == 204
    assert (await get(c, q))["status"] == "approved"


async def test_a5_21_and_22_direct_bills(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    accountant = await signed_in("accountant@example.test", "accountant")
    bill, _ = await direct(c)
    assert (bill["quotation_id"], bill["quotation_number"], bill["status"]) == (None, None, "draft")
    assert bill["customer"]["customer_id"]
    assert (await c.get("/api/quotations")).json()["total"] == 0
    error(await save(accountant, draft()), 403, "forbidden_role")


async def test_a5_23_and_24_direct_bill_issue(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    _, linked = await from_quotation(c)
    await issued(c, linked)
    bill, _ = await direct(c, items=[kg_pipe()])
    error(await issue(c, bill), 409, "weights_missing")
    error(await issue(c, bill, checked=False), 409, "not_checked")
    sent = resend(bill)
    sent["items"][0]["actual_grams"] = 180250
    done = await issued(c, (await save(c, sent, bill["id"])).json())
    assert done["number"] == "LE/B/0002"
    rows = await api.sql("select snapshot from bills where id = :b", b=bill["id"])
    assert rows[0][0]["quotation_number"] is None


async def test_a5_25_and_41_list_filters(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = await signed_in(SALES)
    set_clock(monkeypatch, datetime(2026, 12, 31, 23, 59, 30, tzinfo=IST))
    q, linked = await from_quotation(c)
    done = await issued(c, linked)
    set_clock(monkeypatch, datetime(2027, 1, 1, 0, 0, 30, tzinfo=IST))
    walk_in, _ = await direct(c)

    async def ids(**params: Any) -> list[str]:
        found = (await c.get("/api/bills", params=params)).json()
        assert found["total"] == len(found["items"])
        return [b["id"] for b in found["items"]]

    assert await ids() == [walk_in["id"], done["id"]]
    assert await ids(source="direct") == [walk_in["id"]]
    assert await ids(source="quotation") == [done["id"]]
    assert await ids(status="draft") == [walk_in["id"]]
    assert await ids(status="issued") == [done["id"]]
    assert await ids(to="2026-12-31") == [done["id"]]
    assert await ids(**{"from": "2027-01-01"}) == [walk_in["id"]]
    assert await ids(q=done["number"]) == [done["id"]]
    assert await ids(q=q["number"]) == [done["id"]]
    assert await ids(q="walk-in") == [walk_in["id"]]
    assert await ids(q="9876500002") == [walk_in["id"]]
    assert await ids(q="%") == []


async def test_a5_27_one_series_that_never_resets(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = await signed_in(SALES)

    async def number_at(moment: datetime) -> str:
        set_clock(monkeypatch, moment)
        bill, _ = await direct(c)
        return str((await issued(c, bill))["number"])

    await api.sql("insert into counters (series, period, next_value) values ('bill', 0, 16)")
    assert await number_at(datetime(2026, 12, 31, 23, 59, 30, tzinfo=IST)) == "LE/B/0016"
    assert await number_at(datetime(2027, 1, 1, 0, 0, 30, tzinfo=IST)) == "LE/B/0017"
    await api.sql("update counters set next_value = 9999 where series = 'bill'")
    assert await number_at(datetime(2027, 3, 1, tzinfo=IST)) == "LE/B/9999"
    assert await number_at(datetime(2027, 3, 2, tzinfo=IST)) == "LE/B/10000"


async def test_a5_28_numbers_have_no_gaps_or_duplicates(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch, store: dict[str, bytes]
) -> None:
    c = await signed_in(SALES)
    bills = []
    for n in range(12):
        who = {"name": f"Sample {n}", "phone": f"+9198765001{n:02d}", "town": "Mysuru"}
        bills.append((await direct(c, customer=who))[0])
    first = await issued(c, (await direct(c))[0])

    def broken(key: str, data: bytes) -> None:
        raise OSError("SAMPLE: storage is down")

    monkeypatch.setattr("app.routes.bill_api.put_pdf", broken)
    with pytest.raises(OSError, match="storage is down"):
        await issue(c, bills[0])
    assert (await read(c, bills[0]))["status"] == "draft"
    monkeypatch.setattr("app.routes.bill_api.put_pdf", store.__setitem__)
    done = await asyncio.gather(*(issued(c, b) for b in bills))
    numbers = sorted([first["number"], *(d["number"] for d in done)])
    assert numbers == [f"LE/B/{n:04d}" for n in range(1, 14)]


async def test_a5_29_make_bill_at_the_same_time(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    q, _ = await reach(c, "approved")
    answers = await asyncio.gather(*(act(c, q, "bill") for _ in range(8)))
    assert sorted(a.status_code for a in answers) == [201] + [409] * 7
    assert (await api.sql("select count(*) from bills"))[0][0] == 1


async def test_a5_30_saving_a_draft_is_idempotent(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    bill, sent = await direct(c)
    resp = await save(c, sent, bill["id"])
    assert (resp.status_code, resp.json()["version"]) == (200, 1)
    assert await bill_events(api, bill) == ["created"]
    changed = {**sent, "items": [item()], "version": 7}
    details = error(await save(c, changed, bill["id"]), 409, "version_conflict")
    assert details["server"]["id"] == bill["id"]
    assert (await save(c, {**sent, "version": 1})).status_code == 404
    empty, _ = await direct(c, items=[])
    assert (empty["items"], empty["total_paise"]) == ([], 0)


async def test_a5_31_bad_lines_are_refused(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    bad = await save(c, draft(items=[kg_pipe(actual_grams=0)]))
    assert fields(bad) == ["items.0.actual_grams"]
    bad = await save(c, draft(items=[item(actual_grams=5)]))
    assert fields(bad) == ["items.0.actual_grams"]
    twice = item()
    assert fields(await save(c, draft(items=[twice, twice]))) == ["items"]
    _, sent = await direct(c)
    assert fields(await save(c, draft(items=sent["items"]))) == ["items.0.id"]
    assert fields(await save(c, draft(discount_paise=204001))) == ["discount_paise"]
    resp = await save(c, {**draft(items=[item(amount_paise=1)]), "total_paise": 1})
    assert (resp.status_code, resp.json()["total_paise"]) == (201, 204000)


async def test_a5_32_kg_lines_are_weighed_too(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    coil = line(
        description="SAMPLE SS Coil",
        unit="kg",
        quantity="12.5",
        pricing_basis="per_kg",
        rate_paise=20000,
    )
    _, bill = await from_quotation(c, items=[coil, pipe()])
    assert [(i["actual_grams"], i["amount_paise"]) for i in bill["items"]] == [(None, 0)] * 2
    details = error(await issue(c, bill), 409, "weights_missing")
    assert details["item_ids"] == [i["id"] for i in bill["items"]]
    sent = resend(bill)
    sent["items"][0]["actual_grams"] = 12400
    sent["items"][1]["actual_grams"] = 180250
    saved = (await save(c, sent, bill["id"])).json()
    assert [i["amount_paise"] for i in saved["items"]] == [248000, 4416125]
    assert (await issued(c, saved))["total_paise"] == 4664125


async def test_a5_33_discount_and_round_off_carry_over(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    _, bill = await from_quotation(c, items=[line(), pipe()], discount_paise=300050, round_off=True)
    assert (bill["discount_paise"], bill["subtotal_paise"], bill["total_paise"]) == (
        300050,
        204000,
        0,
    )
    sent = resend(bill, round_off=True)
    sent["items"][1]["actual_grams"] = 180250
    saved = (await save(c, sent, bill["id"])).json()
    assert (saved["round_off_paise"], saved["total_paise"]) == (25, 4320100)

    cheap, _ = await direct(c, items=[kg_pipe()], discount_paise=100)
    weighed = resend(cheap)
    weighed["items"][0]["actual_grams"] = 1  # 25 paise, less than the discount
    assert fields(await save(c, weighed, cheap["id"])) == ["discount_paise"]

    over, _ = await direct(c, items=[item(), kg_pipe()], discount_paise=900000)
    weighed = resend(over)
    weighed["items"][1]["actual_grams"] = 1000
    assert fields(await save(c, weighed, over["id"])) == ["discount_paise"]


async def test_a5_35_who_may_discard(api: Api, signed_in: SignedIn) -> None:
    sales = await signed_in(SALES)
    office = await signed_in("office@example.test", "office")
    owner = await signed_in(OWNER, "owner")
    mine, _ = await direct(sales)
    details = error(await office.delete(f"/api/bills/{mine['id']}"), 403, "forbidden_role")
    assert details == {"permission": "bills.issue", "reason": "creator_or_owner_only"}
    assert (await owner.delete(f"/api/bills/{mine['id']}")).status_code == 204
    own, _ = await direct(sales)
    assert (await sales.delete(f"/api/bills/{own['id']}")).status_code == 204
    assert (await sales.get(f"/api/bills/{own['id']}")).status_code == 404
    assert await bill_events(api, own) == ["created", "discarded"]
    done = await issued(sales, (await direct(sales))[0])
    error(await owner.delete(f"/api/bills/{done['id']}"), 409, "invalid_transition")
    gone = (await cancel(owner, done)).json()
    error(await owner.delete(f"/api/bills/{gone['id']}"), 409, "invalid_transition")


async def test_a5_36_permissions(api: Api, signed_in: SignedIn) -> None:
    sales = await signed_in(SALES)
    office = await signed_in("office@example.test", "office")
    accountant = await signed_in("accountant@example.test", "accountant")
    bill, _ = await direct(sales)
    done = await issued(sales, (await direct(sales))[0])
    q, _ = await reach(sales, "approved")
    one = f"/api/bills/{bill['id']}"
    writes: list[tuple[str, str, Any]] = [
        ("POST", f"/api/quotations/{q['id']}/bill", None),
        ("PUT", one, draft()),
        ("POST", f"{one}/issue", {"version": 1, "checked": True}),
        ("DELETE", one, None),
        ("POST", f"/api/bills/{done['id']}/cancel", {"reason": "x"}),
    ]
    reads = ["/api/bills", one, f"/api/bills/{done['id']}/pdf"]
    nobody = api.client()
    for method, url, sent in writes:
        error(await nobody.request(method, url, json=sent), 401, "unauthenticated")
        no_csrf = await sales.request(method, url, json=sent, headers={"X-CSRF-Token": "no"})
        error(no_csrf, 403, "csrf_failed")
        error(await accountant.request(method, url, json=sent), 403, "forbidden_role")
    for url in reads:
        error(await nobody.get(url), 401, "unauthenticated")
        assert (await accountant.get(url)).status_code == 200
    error(await cancel(office, done), 403, "forbidden_role")
    ghost = f"/api/bills/{uuid.uuid4()}"
    for method, url, sent in [
        ("GET", ghost, None),
        ("GET", f"{ghost}/pdf", None),
        ("DELETE", ghost, None),
        ("POST", f"{ghost}/issue", {"version": 1, "checked": True}),
        ("POST", f"/api/quotations/{uuid.uuid4()}/bill", None),
    ]:
        error(await sales.request(method, url, json=sent), 404, "not_found")


async def test_a5_39_every_change_is_logged(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(OWNER, "owner")
    bill, _ = await direct(c, items=[kg_pipe()])
    sent = resend(bill)
    sent["items"][0]["actual_grams"] = 1000
    bill = (await save(c, sent, bill["id"])).json()
    more = [*resend(bill)["items"], item()]
    bill = (await save(c, resend(bill, items=more), bill["id"])).json()
    await cancel(c, await issued(c, bill))
    assert await bill_events(api, bill) == [
        "created",
        "weights_entered",
        "edited",
        "issued",
        "cancelled",
    ]
    assert (await api.sql("select count(*) from bill_events where actor_id is null"))[0][0] == 0
    with pytest.raises(DBAPIError, match="insert-only"):
        await api.sql("update bill_events set type = 'edited'")


async def test_a5_40_a_quotation_bill_keeps_the_customer(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in(SALES)
    _, bill = await from_quotation(c)
    for key, value in (("name", "Other"), ("phone", "+919876500009"), ("town", "Hassan")):
        sent = resend(bill)
        sent["customer"][key] = value
        assert fields(await save(c, sent, bill["id"])) == ["customer"]
    assert (await read(c, bill))["customer"] == bill["customer"]


async def test_a5_42_the_bill_migration(
    api: Api, signed_in: SignedIn, test_engine: AsyncEngine, test_database_url: str
) -> None:
    c = await signed_in(SALES)
    q, bill = await from_quotation(c)
    await issued(c, bill)
    schema = (
        "select table_name, column_name, data_type from information_schema.columns "
        "where table_schema = 'public' order by 1, 2"
    )
    before = await api.sql(schema)
    try:
        alembic(test_database_url, "downgrade", "0005_quotation_lock")
        await test_engine.dispose()
        assert (await api.sql("select to_regclass('bills')"))[0][0] is None
        assert (await api.sql("select count(*) from counters where series = 'bill'"))[0][0] == 0
        rows = await api.sql("select status, billed_at from quotations where id = :q", q=q["id"])
        assert tuple(rows[0]) == ("approved", None)
    finally:
        alembic(test_database_url, "upgrade", "head")
        await test_engine.dispose()
    assert await api.sql(schema) == before
