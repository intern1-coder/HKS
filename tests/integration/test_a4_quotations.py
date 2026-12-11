"""A4: quotations against the real app and the _test database (PDF cases are in test_a4_pdf.py)."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from support import Api, alembic
from test_a3_catalog import make_category, make_product

from app.config import get_settings

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
IST = timezone(timedelta(hours=5, minutes=30))


def line(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "description": "SAMPLE SS Elbow",
        "unit": "pcs",
        "quantity": "24",
        "pricing_basis": "per_unit",
        "rate_paise": 8500,
    }
    body.update(over)
    return body


def pipe(**over: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "description": "SAMPLE SS Pipe",
        "unit": "length",
        "quantity": "10",
        "length_option": "20ft",
        "pricing_basis": "per_kg",
        "rate_paise": 24500,
        "estimated_grams": 182500,
    }
    fields.update(over)
    return line(**fields)


def body(**over: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "customer": {"name": "Sample Customer", "phone": "+919876500001", "town": "Mysuru"},
        "items": [line()],
    }
    out.update(over)
    return out


def again(saved: dict[str, Any], sent: dict[str, Any], **over: Any) -> dict[str, Any]:
    """The next save of a quotation: what was sent, with the version it now has."""
    return {**sent, "version": saved["version"], **over}


async def put(
    c: httpx.AsyncClient, payload: dict[str, Any], quotation_id: str | None = None
) -> httpx.Response:
    return await c.put(f"/api/quotations/{quotation_id or uuid.uuid4()}", json=payload)


async def make(c: httpx.AsyncClient, **over: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    sent = body(**over)
    resp = await put(c, sent)
    assert resp.status_code == 201, resp.text
    return resp.json(), sent


async def act(c: httpx.AsyncClient, q: dict[str, Any], what: str, **kw: Any) -> httpx.Response:
    return await c.post(f"/api/quotations/{q['id']}/{what}", **kw)


async def reach(c: httpx.AsyncClient, status: str, **over: Any) -> tuple[dict, dict]:
    """A new quotation in the wanted status."""
    q, sent = await make(c, **over)
    steps = {"draft": [], "confirmed": ["confirm"], "approved": ["confirm", "approve"]}
    for step in steps[status]:
        resp = await act(c, q, step)
        assert resp.status_code == 200, resp.text
        q = resp.json()
    return q, sent


async def get(c: httpx.AsyncClient, q: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = (await c.get(f"/api/quotations/{q['id']}")).json()
    return out


async def events(c: httpx.AsyncClient, q: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = (await c.get(f"/api/quotations/{q['id']}/events")).json()
    return out


def error(resp: httpx.Response, status: int, code: str) -> dict[str, Any]:
    assert resp.status_code == status, resp.text
    assert resp.json()["error"]["code"] == code, resp.text
    details: dict[str, Any] = resp.json()["error"]["details"]
    return details


def fields(resp: httpx.Response) -> list[str]:
    return [f["field"] for f in error(resp, 400, "validation_failed")["fields"]]


def when(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def recent(value: str) -> bool:
    return abs((datetime.now(UTC) - when(value)).total_seconds()) < 10


@pytest.fixture
def lock_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "quotation_edit_lock", False)


def set_clock(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr("app.routes.quotation_api.clock", lambda: moment)


async def counts(api: Api) -> tuple[int, int, int]:
    found = []
    for table in ("quotations", "customers", "counters"):
        found.append((await api.sql(f"select count(*) from {table}"))[0][0])  # noqa: S608
    return found[0], found[1], found[2]


# ---- creating ------------------------------------------------------------------------------------


async def test_a4_07_phone_is_normalised_and_town_required(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    customer = {"name": "Sample Customer", "phone": "98765 43210", "town": "Mysuru"}
    q, _ = await make(c, customer=customer)
    assert q["customer"]["phone"] == "+919876543210"
    del customer["town"]
    assert fields(await put(c, body(customer=customer))) == ["customer.town"]


async def test_a4_08_number_time_and_salesperson(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await make(c)
    year = datetime.now(IST).year
    assert q["number"] == f"LE/QTN/{year}/001"
    assert recent(q["quoted_at"])
    me = (await c.get("/api/me")).json()
    assert q["salesperson"] == {"id": me["id"], "name": me["full_name"]}
    assert (q["status"], q["version"], q["revision"]) == ("draft", 1, 0)
    assert (q["edited"], q["edited_at"], q["edited_by"]) == (False, None, None)
    assert (await make(c))[0]["number"] == f"LE/QTN/{year}/002"


async def test_a4_09_twenty_parallel_creates(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    # one phone each: a shared customer row would queue the saves before the counter is reached
    sent = [
        body(customer={"name": f"Sample {n}", "phone": f"+9198765{n:05d}", "town": "Mysuru"})
        for n in range(20)
    ]
    answers = await asyncio.gather(*(put(c, one) for one in sent))
    assert [r.status_code for r in answers] == [201] * 20
    numbers = sorted(int(r.json()["number"].rsplit("/", 1)[1]) for r in answers)
    assert numbers == list(range(1, 21))


@pytest.mark.parametrize(
    ("moment", "last_2026", "expected"),
    [
        (datetime(2026, 12, 31, 23, 59, 30, tzinfo=IST), 42, "LE/QTN/2026/043"),
        (datetime(2026, 12, 31, 18, 45, tzinfo=UTC), 42, "LE/QTN/2027/001"),
        (datetime(2027, 1, 1, 0, 0, 30, tzinfo=IST), 42, "LE/QTN/2027/001"),
        (datetime(2026, 6, 1, tzinfo=IST), 998, "LE/QTN/2026/999"),
        (datetime(2026, 6, 1, tzinfo=IST), 999, "LE/QTN/2026/1000"),
    ],
)
async def test_a4_36_37_38_the_ist_year_and_the_counter(
    api: Api,
    signed_in: SignedIn,
    monkeypatch: pytest.MonkeyPatch,
    moment: datetime,
    last_2026: int,
    expected: str,
) -> None:
    c = await signed_in("sales@example.test")
    await api.sql(
        "insert into counters (series, period, next_value) values ('quotation', 2026, :n)",
        n=last_2026 + 1,
    )
    set_clock(monkeypatch, moment)
    assert (await make(c))[0]["number"] == expected
    in_2026 = (await api.sql("select next_value from counters where period = 2026"))[0][0]
    assert in_2026 == last_2026 + (2 if "/2026/" in expected else 1)


async def test_a4_10_client_totals_are_ignored(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await make(
        c,
        items=[line(amount_paise=1, is_estimate=True), pipe(amount_paise=2)],
        total_paise=5,
        subtotal_paise=5,
        round_off_paise=5,
    )
    assert [i["amount_paise"] for i in q["items"]] == [204000, 4471250]
    assert (q["subtotal_paise"], q["total_paise"], q["has_estimates"]) == (4675250, 4675250, True)
    assert [i["is_estimate"] for i in q["items"]] == [False, True]
    stored = await api.sql("select total_paise from quotations")
    assert stored[0][0] == 4675250


async def test_a4_05_discount_and_round_off_through_the_api(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    items = [line(quantity="1", rate_paise=6195125)]
    q, _ = await make(c, items=items, discount_paise=50000, round_off=True)
    assert (q["subtotal_paise"], q["round_off_paise"], q["total_paise"]) == (6195125, -25, 6145100)


async def test_a4_19_the_same_put_three_times(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    qid, sent = str(uuid.uuid4()), body(items=[line(), pipe()])
    answers = await asyncio.gather(*(put(c, sent, qid) for _ in range(3)))
    assert sorted(r.status_code for r in answers) == [200, 200, 201]
    assert {r.json()["number"] for r in answers} == {answers[0].json()["number"]}
    assert {r.json()["version"] for r in answers} == {1}
    assert (await counts(api))[0] == 1
    assert [e["type"] for e in await events(c, answers[0].json())] == ["created"]
    # a replayed update is not applied twice either
    changed = again(answers[0].json(), sent, notes="changed")
    first, second = await put(c, changed, qid), await put(c, changed, qid)
    assert (first.json()["version"], second.json()["version"]) == (2, 2)


async def test_a4_53_version_for_an_unknown_id(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    error(await put(c, body(version=1)), 404, "not_found")
    assert await counts(api) == (0, 0, 0)


# ---- validation ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"phone": "12345"}, "customer.phone"),
        ({"phone": "+9158765432"}, "customer.phone"),
        ({"phone": "abcdefghij"}, "customer.phone"),
        ({"name": ""}, "customer.name"),
        ({"name": "   "}, "customer.name"),
        ({"name": "x" * 121}, "customer.name"),
        ({"town": "  "}, "customer.town"),
        ({"name": "a\x00b"}, "customer.name"),
    ],
)
async def test_a4_45_customer_validation(
    api: Api, signed_in: SignedIn, change: dict[str, str], field: str
) -> None:
    c = await signed_in("sales@example.test")
    sent = body()
    sent["customer"].update(change)
    assert field in fields(await put(c, sent))
    assert await counts(api) == (0, 0, 0)


@pytest.mark.parametrize(
    ("items", "field"),
    [
        ([line(quantity="0")], "items.0"),
        ([line(quantity="2.5")], "items.0"),
        ([line(unit="sqft", quantity="1.234")], "items.0.quantity"),
        ([line(unit="kg", quantity="1.2345")], "items.0.quantity"),
        ([pipe(length_option=None)], "items.0.length_option"),
        ([line(length_option="20ft")], "items.0.length_option"),
        ([line(rate_paise=-1)], "items.0.rate_paise"),
        ([line(rate_paise=850.5)], "items.0.rate_paise"),
        ([line(rate_paise="850")], "items.0.rate_paise"),
        ([line(estimated_grams=100)], "items.0.estimated_grams"),
        (
            [line(unit="kg", quantity="2", pricing_basis="per_kg", estimated_grams=2001)],
            "items.0.estimated_grams",
        ),
        ([line(description="  ")], "items.0.description"),
        ([line(note="a\x00b")], "items.0.note"),
    ],
)
async def test_a4_46_line_validation(
    api: Api, signed_in: SignedIn, items: list[dict[str, Any]], field: str
) -> None:
    c = await signed_in("sales@example.test")
    assert field in fields(await put(c, body(items=items)))
    assert await counts(api) == (0, 0, 0)


async def test_a4_46_line_ids(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    one = line()
    assert fields(await put(c, body(items=[one, one]))) == ["items"]
    await make(c, items=[one])
    assert fields(await put(c, body(items=[line(), one]))) == ["items.1.id"]
    assert (await counts(api))[0] == 1


async def test_a4_46_a_kg_line_is_weighed_by_its_quantity(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    item = line(unit="kg", quantity="12.345", pricing_basis="per_kg", rate_paise=20000)
    q, _ = await make(c, items=[item])
    got = q["items"][0]
    assert (got["estimated_grams"], got["amount_paise"], got["is_estimate"]) == (
        12345,
        246900,
        True,
    )


@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({"discount_paise": 204001}, "discount_paise"),
        ({"items": [line(quantity="999999999", rate_paise=10**12)]}, "items.0.rate_paise"),
        (
            {"items": [line(quantity="1", rate_paise=10**12), line(quantity="1")]},
            "items",
        ),
        ({"notes": "a\x00b"}, "notes"),
        ({"internal_notes": "x" * 2001}, "internal_notes"),
        ({"notes": "x" * 501}, "notes"),
    ],
)
async def test_a4_47_57_totals_and_text(
    api: Api, signed_in: SignedIn, over: dict[str, Any], field: str
) -> None:
    c = await signed_in("sales@example.test")
    assert field in fields(await put(c, body(**over)))
    assert await counts(api) == (0, 0, 0)


# ---- catalog lines -------------------------------------------------------------------------------


async def catalog_setup(signed_in: SignedIn) -> tuple[httpx.AsyncClient, dict, dict]:
    owner = await signed_in("boss@example.test", "owner")
    cat = await make_category(owner)
    sheet = {
        "label": "8x4 1.2",
        "sheet_width_mm": 1219,
        "sheet_length_mm": 2438,
        "thickness_mm": "1.2",
    }
    prod = await make_product(
        owner,
        cat["id"],
        selling_unit="sheet",
        pricing_basis="per_unit",
        variants=[sheet],
    )
    return owner, cat, prod


def sheet_line(prod: dict[str, Any], **over: Any) -> dict[str, Any]:
    fields_: dict[str, Any] = {
        "unit": "sheet",
        "quantity": "5",
        "rate_paise": 315000,
        "product_id": prod["id"],
        "variant_id": prod["variants"][0]["id"],
    }
    fields_.update(over)
    return line(**fields_)


async def test_a4_48_sizes_come_from_the_catalog(api: Api, signed_in: SignedIn) -> None:
    c, _, prod = await catalog_setup(signed_in)
    q, _ = await make(c, items=[sheet_line(prod)])
    got = q["items"][0]
    assert (got["sheet_width_mm"], got["sheet_length_mm"], got["thickness_mm"]) == (
        1219,
        2438,
        "1.2",
    )
    assert (got["size_label"], got["amount_paise"]) == ("8x4 1.2", 1575000)


async def test_a4_48_catalog_mismatches(api: Api, signed_in: SignedIn) -> None:
    c, cat, prod = await catalog_setup(signed_in)
    other = await make_product(c, cat["id"], slug="other-product")
    cases: list[tuple[dict[str, Any], str]] = [
        ({"unit": "pcs"}, "items.0.unit"),
        ({"pricing_basis": "per_kg"}, "items.0.pricing_basis"),
        ({"length_option": "12ft"}, "items.0.length_option"),
        ({"sheet_width_mm": 1000}, "items.0.sheet_width_mm"),
        ({"sheet_length_mm": 3000}, "items.0.sheet_length_mm"),
        ({"thickness_mm": "2"}, "items.0.thickness_mm"),
        ({"product_id": str(uuid.uuid4())}, "items.0.product_id"),
        ({"product_id": None}, "items.0.product_id"),
        ({"variant_id": str(uuid.uuid4())}, "items.0.variant_id"),
        ({"variant_id": other["variants"][0]["id"]}, "items.0.variant_id"),
    ]
    for change, field in cases:
        assert field in fields(await put(c, body(items=[sheet_line(prod, **change)]))), change
    assert (await counts(api))[0] == 0


async def test_a4_48_a_stored_line_survives_catalog_changes(api: Api, signed_in: SignedIn) -> None:
    c, _, prod = await catalog_setup(signed_in)
    q, sent = await make(c, items=[sheet_line(prod)])
    url = f"/api/products/{prod['id']}"
    assert (
        await c.patch(f"{url}/variants/{prod['variants'][0]['id']}", json={"thickness_mm": "2"})
    ).status_code == 200
    assert (await c.patch(url, json={"is_active": False})).status_code == 200
    resp = await put(c, again(q, sent, notes="still the same sheet"), q["id"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["items"][0]["thickness_mm"] == "1.2"
    # a new line cannot use the inactive product
    assert fields(await put(c, body(items=[sheet_line(prod)]))) == ["items.0.product_id"]
    # deleting the product leaves the quotation with its line
    assert (await c.delete(url)).status_code == 204
    kept = (await get(c, q))["items"][0]
    assert (kept["product_id"], kept["variant_id"], kept["size_label"]) == (None, None, "8x4 1.2")


@pytest.mark.parametrize("status", ["draft", "confirmed"])
async def test_a4_62_a_deleted_product_keeps_the_quoted_line(
    api: Api, signed_in: SignedIn, status: str
) -> None:
    c, _, prod = await catalog_setup(signed_in)
    q, sent = await reach(c, status, items=[sheet_line(prod)])
    assert (await c.delete(f"/api/products/{prod['id']}")).status_code == 204
    stored = await get(c, q)
    kept = stored["items"][0]
    keys = set(sent["items"][0]) | {"sheet_width_mm", "sheet_length_mm", "thickness_mm"}
    echoed = {**sent, "version": q["version"], "items": [{k: kept[k] for k in keys}]}
    for same in (sent, echoed):
        resp = await put(c, same, q["id"])
        assert resp.status_code == 200, resp.text
        assert resp.json() == stored
    resp = await put(c, {**echoed, "notes": "changed"}, q["id"])
    if status == "confirmed":
        error(resp, 409, "quotation_locked")
    else:
        assert resp.status_code == 200, resp.text
        assert resp.json()["items"][0]["size_label"] == "8x4 1.2"
    # a new line still cannot name a product that does not exist
    assert fields(await put(c, body(items=[sheet_line(prod)]))) == ["items.0.product_id"]


@pytest.mark.parametrize("missing", ["sheet_width_mm", "sheet_length_mm", "thickness_mm"])
async def test_a4_63_a_free_text_sheet_needs_its_sizes(
    api: Api, signed_in: SignedIn, missing: str
) -> None:
    c = await signed_in("sales@example.test")
    sizes: dict[str, Any] = {"sheet_width_mm": 1219, "sheet_length_mm": 2438, "thickness_mm": "1.2"}
    del sizes[missing]
    item = line(unit="sheet", quantity="1", **sizes)
    assert fields(await put(c, body(items=[item]))) == [f"items.0.{missing}"]


# ---- editing and the lock ------------------------------------------------------------------------


async def test_a4_13_editing_a_confirmed_quotation_lock_off(
    api: Api, signed_in: SignedIn, lock_off: None
) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "confirmed")
    resp = await put(c, again(q, sent, notes="changed"), q["id"])
    assert resp.status_code == 200, resp.text
    got = resp.json()
    assert (got["status"], got["version"], got["confirmed_at"], got["revision"]) == (
        "draft",
        q["version"] + 1,
        None,
        0,
    )


async def test_a4_16_editing_an_approved_quotation_lock_off(
    api: Api, signed_in: SignedIn, lock_off: None
) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "approved")
    resp = await put(c, again(q, sent, items=[line(quantity="30")]), q["id"])
    assert resp.status_code == 200, resp.text
    got = resp.json()
    assert (got["status"], got["revision"], got["approved_at"]) == (
        "approved",
        1,
        q["approved_at"],
    )
    last = (await events(c, q))[-1]
    assert last["type"] == "revised"
    assert last["payload"]["before"]["items"][0]["quantity"] == "24"
    assert last["payload"]["after"]["items"][0]["quantity"] == "30"


@pytest.mark.parametrize("status", ["confirmed", "approved"])
async def test_a4_40_41_43_the_lock(api: Api, signed_in: SignedIn, status: str) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, status)
    log = await events(c, q)
    changed = again(q, sent, notes="changed")
    details = error(await put(c, changed, q["id"]), 409, "quotation_locked")
    assert details == {"status": status}
    assert await get(c, q) == q
    assert await events(c, q) == log
    # saving what is already there is not an edit
    for same in (sent, again(q, sent)):
        resp = await put(c, same, q["id"])
        assert resp.status_code == 200, resp.text
        assert resp.json() == q
    assert await events(c, q) == log


@pytest.mark.parametrize("locked", [True, False])
@pytest.mark.parametrize("status", ["billed", "cancelled"])
async def test_a4_42_billed_and_cancelled_are_always_locked(
    api: Api,
    signed_in: SignedIn,
    monkeypatch: pytest.MonkeyPatch,
    locked: bool,
    status: str,
) -> None:
    monkeypatch.setattr(get_settings(), "quotation_edit_lock", locked)
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "approved")
    # bills arrive in A5; the status is set directly
    await api.sql(
        "update quotations set status = cast(:s as quotation_status) where id = :i",
        s=status,
        i=q["id"],
    )
    q = await get(c, q)
    error(await put(c, again(q, sent, notes="changed"), q["id"]), 409, "quotation_locked")


async def test_a4_18_stale_version(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await make(c)
    second = await put(c, again(q, sent, notes="first device"), q["id"])
    assert second.status_code == 200
    stale = again(q, sent, notes="second device")
    for payload in (stale, {k: v for k, v in stale.items() if k != "version"}):
        details = error(await put(c, payload, q["id"]), 409, "version_conflict")
        assert details["server"]["notes"] == "first device"
        assert details["server"]["version"] == 2


async def test_a4_44_the_edited_mark(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await make(c)
    assert (q["edited"], q["edited_at"], q["edited_by"]) == (False, None, None)
    office = await signed_in("office@example.test", "office")
    sent = {**sent, "items": [{**sent["items"][0], "quantity": "25"}]}
    changed = (await put(office, again(q, sent), q["id"])).json()
    me = (await office.get("/api/me")).json()["id"]
    assert changed["edited"] is True and recent(changed["edited_at"])
    assert changed["edited_by"] == me
    assert changed["salesperson"] == q["salesperson"]
    same = (await put(c, again(changed, sent), q["id"])).json()
    confirmed = (await act(c, q, "confirm")).json()
    for later in (same, confirmed):
        assert (later["edited_at"], later["edited_by"]) == (changed["edited_at"], me)
    listed = (await c.get("/api/quotations")).json()["items"][0]
    assert (listed["edited"], listed["edited_by"]) == (True, me)


# ---- locking and unlocking -----------------------------------------------------------------------


async def toggle(c: httpx.AsyncClient, q: dict[str, Any], locked: Any) -> httpx.Response:
    return await act(c, q, "lock", json={"locked": locked})


async def lock_events(c: httpx.AsyncClient, q: dict[str, Any]) -> list[tuple[str, bool]]:
    return [
        (e["type"], e["payload"]["locked"])
        for e in await events(c, q)
        if e["type"] in ("locked", "unlocked")
    ]


async def test_a4_65_unlock_a_confirmed_quotation(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "confirmed")
    assert q["locked"] is True
    changed = again(q, sent, notes="changed")
    error(await put(c, changed, q["id"]), 409, "quotation_locked")
    assert await get(c, q) == q
    opened = (await toggle(c, q, False)).json()
    assert (opened["locked"], opened["version"], opened["edited"]) == (
        False,
        q["version"] + 1,
        False,
    )
    last = (await events(c, q))[-1]
    me = (await c.get("/api/me")).json()["id"]
    assert (last["type"], last["actor"]["id"]) == ("unlocked", me)
    assert last["payload"] == {"locked": False, "status": "confirmed"}
    assert recent(last["created_at"])
    edited = (await put(c, again(opened, sent, notes="changed"), q["id"])).json()
    assert (edited["status"], edited["locked"], edited["confirmed_at"]) == ("draft", False, None)
    assert (await act(c, q, "confirm")).json()["locked"] is True


async def test_a4_66_unlock_an_approved_quotation(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "approved")
    assert q["locked"] is True
    error(await put(c, again(q, sent, notes="one"), q["id"]), 409, "quotation_locked")
    opened = (await toggle(c, q, False)).json()
    got = (await put(c, again(opened, sent, notes="one"), q["id"])).json()
    assert (got["status"], got["revision"], got["locked"]) == ("approved", 1, False)
    assert (got["approved_at"], got["approved_by"]) == (q["approved_at"], q["approved_by"])
    closed = (await toggle(c, q, True)).json()
    assert closed["locked"] is True
    error(await put(c, again(closed, sent, notes="two"), q["id"]), 409, "quotation_locked")
    assert await lock_events(c, q) == [("unlocked", False), ("locked", True)]


async def test_a4_74_an_unlocked_approved_quotation_keeps_priced_lines(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "approved")
    opened = (await toggle(c, q, False)).json()
    resp = await put(c, again(opened, sent, items=[]), q["id"])
    assert fields(resp) == ["items"]
    resp = await put(c, again(opened, sent, items=[line(), line(rate_paise=0)]), q["id"])
    assert fields(resp) == ["items.1.rate_paise"]
    after = await get(c, q)
    assert (after["status"], after["revision"], after["version"]) == (
        "approved",
        0,
        opened["version"],
    )
    assert "revised" not in [e["type"] for e in await events(c, q)]
    got = (await put(c, again(opened, sent, notes="priced"), q["id"])).json()
    assert (got["status"], got["revision"]) == ("approved", 1)


async def test_a4_67_one_event_per_toggle(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    office = await signed_in("office@example.test", "office")
    q, _ = await reach(c, "confirmed")
    versions = []
    for who, locked in ((c, False), (c, False), (office, True), (office, True)):
        resp = await toggle(who, q, locked)
        assert resp.status_code == 200, resp.text
        assert resp.json()["locked"] is locked
        versions.append(resp.json()["version"] - q["version"])
    assert versions == [1, 1, 2, 2]
    assert await lock_events(c, q) == [("unlocked", False), ("locked", True)]
    actors = [e["actor"]["id"] for e in (await events(c, q))[-2:]]
    assert len(set(actors)) == 2


async def test_a4_68_toggle_refusals(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await reach(c, "approved")
    reader = await signed_in("accountant@example.test", "accountant")
    error(await toggle(reader, q, False), 403, "forbidden_role")
    error(await toggle(api.client(), q, False), 401, "unauthenticated")
    token = c.headers.pop("X-CSRF-Token")
    error(await toggle(c, q, False), 403, "csrf_failed")
    c.headers["X-CSRF-Token"] = token
    error(await toggle(c, {"id": str(uuid.uuid4())}, False), 404, "not_found")
    assert fields(await act(c, q, "lock", json={})) == ["locked"]
    assert fields(await toggle(c, q, "false")) == ["locked"]
    assert await get(c, q) == q
    draft, _ = await make(c)
    for locked in (True, False):
        error(await toggle(c, draft, locked), 409, "invalid_transition")
    assert draft["locked"] is False
    for status in ("billed", "cancelled"):
        done, _ = await reach(c, "approved")
        await api.sql(
            "update quotations set status = cast(:s as quotation_status) where id = :i",
            s=status,
            i=done["id"],
        )
        error(await toggle(c, done, False), 409, "quotation_locked")
        assert (await get(c, done))["locked"] is True
        assert await lock_events(c, done) == []
    assert await lock_events(c, q) == await lock_events(c, draft) == []


async def test_a4_69_the_setting_is_only_the_default_of_new_quotations(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = await signed_in("sales@example.test")
    monkeypatch.setattr(get_settings(), "quotation_edit_lock", False)
    old, sent = await reach(c, "confirmed")
    assert old["locked"] is False
    monkeypatch.setattr(get_settings(), "quotation_edit_lock", True)
    resp = await put(c, again(old, sent, notes="changed"), old["id"])
    assert resp.status_code == 200, resp.text
    assert (await act(c, old, "confirm")).json()["locked"] is False
    new, _ = await reach(c, "confirmed")
    assert new["locked"] is True
    monkeypatch.setattr(get_settings(), "quotation_edit_lock", False)
    assert (await get(c, new))["locked"] is True


# ---- confirm, approve, cancel --------------------------------------------------------------------


async def test_a4_11_and_49_confirm_refusals(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    empty, _ = await make(c, items=[])
    details = error(await act(c, empty, "confirm"), 409, "invalid_transition")
    assert details == {"from": "draft", "to": "confirmed", "reason": "no_lines"}
    unpriced, _ = await make(c, items=[line(), line(rate_paise=0)])
    details = error(await act(c, unpriced, "confirm"), 409, "invalid_transition")
    assert details["reason"] == "unpriced_lines"
    assert (await get(c, unpriced))["status"] == "draft"
    for status in ("confirmed", "approved"):
        q, _ = await reach(c, status)
        details = error(await act(c, q, "confirm"), 409, "invalid_transition")
        assert details == {"from": status, "to": "confirmed"}
        assert await get(c, q) == q
    q, _ = await make(c)
    assert (await act(c, q, "cancel")).status_code == 200
    error(await act(c, q, "confirm"), 409, "invalid_transition")


async def test_a4_12_confirm(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await make(c)
    got = (await act(c, q, "confirm")).json()
    assert (got["status"], got["version"]) == ("confirmed", 2)
    assert recent(got["confirmed_at"])
    last = (await events(c, q))[-1]
    assert (last["type"], last["payload"]) == (
        "confirmed",
        {"from": "draft", "to": "confirmed"},
    )


@pytest.mark.parametrize("role", ["sales", "office", "owner"])
async def test_a4_14_and_25_approve(api: Api, signed_in: SignedIn, role: str) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await reach(c, "confirmed")
    assert q["can_make_bill"] is False
    approver = await signed_in("approver@example.test", role)
    resp = await act(approver, q, "approve", json={"approved_at": "2000-01-01T00:00:00Z"})
    assert resp.status_code == 200, resp.text
    got = resp.json()
    me = (await approver.get("/api/me")).json()
    assert got["status"] == "approved" and recent(got["approved_at"])
    assert got["approved_by"] == {"id": me["id"], "name": me["full_name"]}
    assert (got["can_make_bill"], got["expires_in_days"]) == (True, None)
    assert (got["quoted_at"], got["edited"]) == (q["quoted_at"], False)


async def test_a4_15_and_23_accountant_reads_only(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "confirmed")
    reader = await signed_in("accountant@example.test", "accountant")
    for resp in (
        await act(reader, q, "approve"),
        await act(reader, q, "confirm"),
        await act(reader, q, "cancel"),
        await put(reader, body()),
        await put(reader, again(q, sent), q["id"]),
    ):
        error(resp, 403, "forbidden_role")
    assert (await get(reader, q))["number"] == q["number"]


async def test_a4_50_approve_refusals(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    draft, _ = await make(c)
    approved, _ = await reach(c, "approved")
    cancelled, _ = await make(c)
    await act(c, cancelled, "cancel")
    for q in (draft, approved, cancelled):
        before = await get(c, q)
        error(await act(c, q, "approve"), 409, "invalid_transition")
        assert await get(c, q) == before


async def test_a4_51_cancel(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    owner = await signed_in("owner@example.test", "owner")
    for status in ("draft", "confirmed"):
        q, _ = await reach(c, status)
        got = (await act(c, q, "cancel", json={"reason": "customer left"})).json()
        assert got["status"] == "cancelled" and recent(got["cancelled_at"])
        assert (await events(c, q))[-1]["payload"] == {
            "from": status,
            "to": "cancelled",
            "reason": "customer left",
        }
        error(await act(c, got, "cancel"), 409, "invalid_transition")
    q, _ = await reach(c, "approved")
    details = error(await act(c, q, "cancel"), 403, "forbidden_role")
    assert details == {"permission": "quotations.cancel_approved"}
    assert (await act(owner, q, "cancel")).json()["status"] == "cancelled"
    billed, _ = await reach(c, "approved")
    await api.sql("update quotations set status = 'billed' where id = :i", i=billed["id"])
    error(await act(owner, billed, "cancel"), 409, "quotation_locked")


async def test_a4_17_one_event_per_action(api: Api, signed_in: SignedIn, lock_off: None) -> None:
    c = await signed_in("sales@example.test")
    q, sent = await reach(c, "confirmed")
    q = (await put(c, again(q, sent, notes="one"), q["id"])).json()
    q = (await act(c, q, "confirm")).json()
    q = (await act(c, q, "approve")).json()
    q = (await put(c, again(q, sent, notes="two"), q["id"])).json()
    log = await events(c, q)
    assert [e["type"] for e in log] == [
        "created",
        "confirmed",
        "edited",
        "confirmed",
        "approved",
        "revised",
    ]
    me = (await c.get("/api/me")).json()["id"]
    assert all(e["actor"]["id"] == me and recent(e["created_at"]) for e in log)
    assert log[2]["payload"]["before"]["status"] == "confirmed"
    assert log[2]["payload"]["after"]["notes"] == "one"


# ---- reading -------------------------------------------------------------------------------------


async def listing(c: httpx.AsyncClient, **params: Any) -> list[str]:
    resp = await c.get("/api/quotations", params=params)
    assert resp.status_code == 200, resp.text
    return [x["number"][-3:] for x in resp.json()["items"]]


async def test_a4_20_and_54_list_filters(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = await signed_in("sales@example.test")
    other = await signed_in("office@example.test", "office")
    people = [
        (c, "Asha Traders", "+919876500011", "Mysuru", datetime(2026, 12, 1, 23, 30, tzinfo=IST)),
        (c, "Beta 100%", "+919876500022", "Hunsur", datetime(2026, 12, 2, 0, 30, tzinfo=IST)),
        (other, "Gamma_Works", "+919876500033", "mysuru", datetime(2026, 12, 3, tzinfo=IST)),
    ]
    for client, name, phone, town, moment in people:
        set_clock(monkeypatch, moment)
        await make(client, customer={"name": name, "phone": phone, "town": town})
    assert await listing(c) == ["003", "002", "001"]
    assert await listing(c, page=2, page_size=1) == ["002"]
    assert (await c.get("/api/quotations", params={"page_size": 1})).json()["total"] == 3
    # IST dates, both ends included
    assert await listing(c, **{"from": "2026-12-02", "to": "2026-12-02"}) == ["002"]
    assert await listing(c, to="2026-12-01") == ["001"]
    assert await listing(c, **{"from": "2026-12-03"}) == ["003"]
    assert await listing(c, **{"from": "0001-01-01", "to": "9999-12-31"}) == ["003", "002", "001"]
    assert await listing(c, town="MYSURU") == ["003", "001"]
    me = (await other.get("/api/me")).json()["id"]
    assert await listing(c, salesperson=me) == ["003"]
    assert await listing(c, q="98765 00022") == ["002"]
    assert await listing(c, q="+91 98765-00033") == ["003"]
    assert await listing(c, q="2026/001") == ["001"]
    assert await listing(c, q="asha") == ["001"]
    assert await listing(c, q="%") == ["002"]
    assert await listing(c, q="_") == ["003"]
    ids = (await c.get("/api/quotations")).json()["items"]
    assert (await act(c, {"id": ids[0]["id"]}, "confirm")).status_code == 200
    assert await listing(c, status="confirmed") == ["003"]
    assert await listing(c, status="draft") == ["002", "001"]
    for params in ({"status": "lost"}, {"page": 0}, {"page_size": 101}, {"q": "a\x00b"}):
        error(await c.get("/api/quotations", params=params), 400, "validation_failed")


async def test_a4_21_make_bill_flag_and_no_deliveries(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    approved, _ = await reach(c, "approved")
    confirmed, _ = await reach(c, "confirmed")
    assert (await get(c, approved))["can_make_bill"] is True
    assert (await get(c, confirmed))["can_make_bill"] is False
    assert (await c.get("/api/deliveries")).status_code == 404


async def test_a4_22_and_24_no_images_and_no_tax_fields(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await make(c)
    customer = (await c.get("/api/customers")).json()["items"][0]
    names: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            names.update(value)
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk([q, customer])
    for banned in ("image", "photo", "gst", "hsn", "tax"):
        assert not [n for n in names if banned in n.lower()], banned


async def test_a4_55_customers(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    first = {"name": "Old Name", "phone": "+919876500044", "town": "Mysuru", "address": "Lane 1"}
    a, _ = await make(c, customer=first)
    b, _ = await make(c, customer={"name": "New Name", "phone": "98765 00044", "town": "Hassan"})
    assert a["customer"]["customer_id"] == b["customer"]["customer_id"]
    assert (await get(c, a))["customer"]["name"] == "Old Name"
    found = (await c.get("/api/customers", params={"phone": "+919876500044"})).json()
    assert found["total"] == 1
    person = found["items"][0]
    assert (person["name"], person["town"], person["address"]) == ("New Name", "Hassan", "Lane 1")
    assert (await c.get("/api/customers", params={"q": "hass"})).json()["total"] == 1
    assert (await c.get("/api/customers", params={"q": "%"})).json()["total"] == 0
    error(await c.get("/api/customers", params={"phone": "123"}), 400, "validation_failed")
    detail = (await c.get(f"/api/customers/{person['id']}")).json()
    assert [x["number"] for x in detail["quotations"]] == [b["number"], a["number"]]
    assert detail["bills"] == []
    reader = await signed_in("accountant@example.test", "accountant")
    assert (await reader.get(f"/api/customers/{person['id']}")).status_code == 200
    error(await c.get(f"/api/customers/{uuid.uuid4()}"), 404, "not_found")


# ---- guards --------------------------------------------------------------------------------------

ROUTES = [
    ("GET", "/api/customers"),
    ("GET", "/api/customers/{id}"),
    ("GET", "/api/quotations"),
    ("GET", "/api/quotations/{id}"),
    ("GET", "/api/quotations/{id}/events"),
    ("GET", "/api/quotations/{id}/pdf"),
    ("PUT", "/api/quotations/{id}"),
    ("POST", "/api/quotations/{id}/confirm"),
    ("POST", "/api/quotations/{id}/approve"),
    ("POST", "/api/quotations/{id}/cancel"),
    ("POST", "/api/quotations/{id}/lock"),
]


async def test_a4_52_guard_order(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    nobody = api.client()
    await api.make_user("new@example.test", "sales", must_change=True)
    temporary = api.client()
    assert (await api.login(temporary, "new@example.test")).status_code == 200
    reader = await signed_in("accountant@example.test", "accountant")
    for method, path in ROUTES:
        url = path.format(id=uuid.uuid4())
        error(await nobody.request(method, url, json={}), 401, "unauthenticated")
        error(await temporary.request(method, url, json={}), 403, "password_change_required")
        if method == "GET":
            if "{id}" in path:
                error(await c.get(url), 404, "not_found")
            continue
        # an invalid body from a role without the permission is still 403
        error(await reader.request(method, url, json={"nonsense": 1}), 403, "forbidden_role")
        token = c.headers.pop("X-CSRF-Token")
        error(await c.request(method, url, json={}), 403, "csrf_failed")
        c.headers["X-CSRF-Token"] = token
        if method == "POST":
            valid = {"locked": True} if url.endswith("/lock") else None
            error(await c.request(method, url, json=valid), 404, "not_found")


# ---- database ------------------------------------------------------------------------------------


async def test_a4_56_database_checks(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await make(c)
    for statement in (
        "update quotations set total_paise = total_paise + 1 where id = :i",
        "update quotations set status = 'approved' where id = :i",
        "update quotations set edited = true where id = :i",
    ):
        with pytest.raises(DBAPIError, match="ck_quotations_"):
            await api.sql(statement, i=q["id"])
    # lines and events go with their quotation
    await api.sql("delete from quotations where id = :i", i=q["id"])
    assert (await api.sql("select count(*) from quotation_items"))[0][0] == 0
    assert (await api.sql("select count(*) from quotation_events"))[0][0] == 0


async def test_a4_56_migration_down_and_up(
    api: Api, test_database_url: str, test_engine: AsyncEngine
) -> None:
    async def schema() -> list[Any]:
        return await api.sql(
            "select table_name, column_name, data_type from information_schema.columns "
            "where table_schema = 'public' order by 1, 2"
        )

    before = await schema()
    alembic(test_database_url, "downgrade", "0003_catalog")
    try:
        await test_engine.dispose()
        names = {row[0] for row in await schema()}
        assert not names & {"quotations", "quotation_items", "customers", "counters"}
        assert "quotation_events" in names
    finally:
        alembic(test_database_url, "upgrade", "head")
        await test_engine.dispose()
    assert await schema() == before


async def test_a4_70_the_lock_migration(
    api: Api, signed_in: SignedIn, test_database_url: str, test_engine: AsyncEngine
) -> None:
    async def schema() -> list[Any]:
        columns = await api.sql(
            "select table_name, column_name, data_type from information_schema.columns "
            "where table_schema = 'public' order by 1, 2"
        )
        values = await api.sql("select unnest(enum_range(null::quotation_event_type))::text")
        return [*columns, *values]

    c = await signed_in("sales@example.test")
    q, _ = await reach(c, "confirmed")
    assert (await toggle(c, q, False)).status_code == 200
    assert (await toggle(c, q, True)).status_code == 200
    before = await schema()
    alembic(test_database_url, "downgrade", "0004_quotations")
    try:
        await test_engine.dispose()
        left = await api.sql("select type::text from quotation_events order by created_at")
        assert [row[0] for row in left] == ["created", "confirmed"]
        names = {tuple(row)[1] for row in await schema() if len(row) > 1}
        assert not names & {"locked", "locks_by_default"}
    finally:
        alembic(test_database_url, "upgrade", "head")
        await test_engine.dispose()
    assert await schema() == before
