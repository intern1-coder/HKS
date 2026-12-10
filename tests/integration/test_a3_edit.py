"""A3-32 to A3-43: editing categories, products and variants, and the `edited` mark."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from support import Api
from test_a3_catalog import READERS, fields, make_category, make_product, variant

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
SHEET = {
    "label": "8x4 1.2",
    "sheet_width_mm": 1219,
    "sheet_length_mm": 2438,
    "thickness_mm": "1.2",
}
PCS = {"selling_unit": "pcs", "pricing_basis": "per_kg"}
UNEDITED = (False, None, None)


def mark(row: dict[str, Any]) -> tuple[Any, Any, Any]:
    return row["edited"], row["edited_at"], row["edited_by"]


def when(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def vurl(prod: dict[str, Any], index: int = 0) -> str:
    return f"/api/products/{prod['id']}/variants/{prod['variants'][index]['id']}"


async def user_id(api: Api, email: str) -> str:
    return str((await api.sql("select id from users where email = :e", e=email))[0][0])


async def setup(signed_in: SignedIn, **product: Any) -> tuple[httpx.AsyncClient, dict, dict]:
    owner = await signed_in("boss@example.test", "owner")
    cat = await make_category(owner)
    prod = await make_product(owner, cat["id"], **product)
    return owner, cat, prod


async def detail(c: httpx.AsyncClient, prod: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = (await c.get(f"/api/products/{prod['id']}")).json()
    return out


@pytest.mark.parametrize("role", READERS)
async def test_a3_32_every_role_edits_a_category(api: Api, signed_in: SignedIn, role: str) -> None:
    _, cat, _ = await setup(signed_in)
    assert mark(cat) == UNEDITED
    c = await signed_in(f"{role}@example.test", role)
    resp = await c.patch(
        f"/api/categories/{cat['id']}",
        json={"name": "New", "description": "d", "sort_order": 3, "is_published": False},
    )
    assert resp.status_code == 200, resp.text
    listed = (await c.get("/api/categories")).json()[0]
    for row in (resp.json(), listed):
        assert (row["name"], row["slug"], row["edited"]) == ("New", cat["slug"], True)
        assert abs((datetime.now(UTC) - when(row["edited_at"])).total_seconds()) < 10
        assert row["edited_by"] == await user_id(api, f"{role}@example.test")


async def test_a3_33_edit_every_product_field(api: Api, signed_in: SignedIn) -> None:
    owner, _, prod = await setup(signed_in)
    other = await make_category(owner, "other")
    c = await signed_in("sales@example.test", "sales")
    url = f"/api/products/{prod['id']}"
    change = {
        "name": "  Edited  ",
        "description": "d",
        "grade": "316",
        "finish": "Satin",
        "default_rate_paise": 27050,
        "is_published": False,
        "is_active": False,
        "specs": {"a": 1},
        "category_id": other["id"],
    }
    resp = await c.patch(url, json=change)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for key, value in {**change, "name": "Edited"}.items():
        assert body[key] == value, key
    assert body["edited"] is True
    assert body["edited_by"] == await user_id(api, "sales@example.test")
    assert mark(body["variants"][0]) == UNEDITED
    cleared = await c.patch(url, json={"grade": None, "finish": None, "default_rate_paise": None})
    assert [cleared.json()[k] for k in ("grade", "finish", "default_rate_paise")] == [None] * 3
    kept = await c.patch(url, json={"name": None})
    assert kept.status_code == 200 and kept.json()["name"] == "Edited"
    assert kept.json()["edited_at"] == cleared.json()["edited_at"]


async def test_a3_34_edit_every_variant_field(api: Api, signed_in: SignedIn) -> None:
    owner, cat, prod = await setup(signed_in, variants=[variant("a"), variant("b", sort_order=1)])
    c = await signed_in("accountant@example.test", "accountant")
    change = {
        "label": "  a2  ",
        "size_mm": "19.05",
        "thickness_mm": "1.2",
        "length_option": "20ft",
        "default_rate_paise": 31000,
        "approx_grams_per_unit": 4410,
        "sort_order": 5,
    }
    resp = await c.patch(vurl(prod), json=change)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for key, value in {**change, "label": "a2"}.items():
        assert body[key] == value, key
    assert body["edited"] is True
    assert body["edited_by"] == await user_id(api, "accountant@example.test")
    after = await detail(c, prod)
    assert mark(after) == UNEDITED
    got = {v["label"]: v["edited"] for v in after["variants"]}
    assert got == {"a2": True, "b": False}
    shown = next(v for v in after["variants"] if v["label"] == "a2")
    assert shown == body
    nulled = await c.patch(vurl(prod), json={"default_rate_paise": None})
    assert nulled.json()["default_rate_paise"] is None

    sheet = await make_product(
        owner, cat["id"], "sheet", selling_unit="sheet", pricing_basis="per_unit", variants=[SHEET]
    )
    resp = await c.patch(vurl(sheet), json={"sheet_width_mm": 1000, "sheet_length_mm": 2000})
    assert (resp.json()["sheet_width_mm"], resp.json()["sheet_length_mm"]) == (1000, 2000)


async def test_a3_35_no_change_is_not_an_edit(api: Api, signed_in: SignedIn) -> None:
    c, cat, prod = await setup(
        signed_in, variants=[variant(size_mm="19.05", default_rate_paise=27000)]
    )
    cases = [
        (f"/api/categories/{cat['id']}", {"name": cat["name"]}, {"name": None}),
        (f"/api/products/{prod['id']}", {"name": prod["name"], "grade": "304"}, {"name": None}),
        (vurl(prod), {"size_mm": "19.050"[:5], "default_rate_paise": 27000}, {"label": None}),
    ]
    for url, same, nulls in cases:
        for body in (same, nulls):
            resp = await c.patch(url, json=body)
            assert resp.status_code == 200, resp.text
            assert mark(resp.json()) == UNEDITED, (url, body)
        empty = await c.patch(url, json={})
        assert empty.status_code == 400 and fields(empty) == {"body"}
    resp = await c.patch(vurl(prod), json={"default_rate_paise": 28000})
    assert resp.json()["edited"] is True


async def test_a3_36_a_later_edit_moves_time_and_editor(api: Api, signed_in: SignedIn) -> None:
    _, _, prod = await setup(signed_in)
    sales = await signed_in("sales@example.test", "sales")
    office = await signed_in("office@example.test", "office")
    first = (await sales.patch(vurl(prod), json={"default_rate_paise": 1})).json()
    second = (await office.patch(vurl(prod), json={"default_rate_paise": 2})).json()
    assert first["edited_by"] == await user_id(api, "sales@example.test")
    office_id = await user_id(api, "office@example.test")
    assert second["edited_by"] == office_id
    assert when(second["edited_at"]) > when(first["edited_at"])
    created = (await api.sql("select created_at from product_variants"))[0][0]
    # two clocks (database and application): allow a little skew
    assert when(first["edited_at"]) >= created - timedelta(seconds=5)
    await api.sql("update users set is_active = false where id = :i", i=uuid.UUID(office_id))
    assert (await detail(sales, prod))["variants"][0]["edited_by"] == office_id


async def test_a3_37_variant_edit_validation(api: Api, signed_in: SignedIn) -> None:
    c, cat, prod = await setup(signed_in, variants=[variant("a"), variant("Same", sort_order=1)])
    sheet = await make_product(
        c, cat["id"], "sheet", selling_unit="sheet", pricing_basis="per_unit", variants=[SHEET]
    )
    pcs = await make_product(
        c, cat["id"], "pcs", **PCS, variants=[{"label": "x", "approx_grams_per_unit": 5}]
    )
    cases: list[tuple[str, dict[str, Any], str]] = [
        (vurl(prod), {"label": " same "}, "label"),
        (vurl(prod), {"label": "  "}, "label"),
        (vurl(prod), {"length_option": None}, "length_option"),
        (vurl(pcs), {"length_option": "12ft"}, "length_option"),
        (vurl(sheet), {"sheet_width_mm": None}, "sheet_width_mm"),
        (vurl(sheet), {"thickness_mm": None}, "thickness_mm"),
        (vurl(prod), {"size_mm": "0"}, "size_mm"),
        (vurl(prod), {"size_mm": "1.234"}, "size_mm"),
        (vurl(prod), {"size_mm": "123456"}, "size_mm"),
        (vurl(prod), {"default_rate_paise": -1}, "default_rate_paise"),
        (vurl(prod), {"default_rate_paise": "5"}, "default_rate_paise"),
        (vurl(prod), {"default_rate_paise": 10**12 + 1}, "default_rate_paise"),
        (vurl(prod), {"approx_grams_per_unit": 0}, "approx_grams_per_unit"),
        (vurl(prod), {"approx_grams_per_unit": 10**9 + 1}, "approx_grams_per_unit"),
        (vurl(prod), {"sort_order": 2_000_000}, "sort_order"),
        (vurl(pcs), {"approx_grams_per_unit": None}, "approx_grams_per_unit"),
    ]
    before = await api.sql("select * from product_variants order by id")
    for url, body, field in cases:
        resp = await c.patch(url, json=body)
        assert resp.status_code == 400, (body, resp.text)
        assert resp.json()["error"]["code"] == "validation_failed"
        assert field in fields(resp), (body, fields(resp))
    assert await api.sql("select * from product_variants order by id") == before


async def test_a3_38_product_edit_validation(api: Api, signed_in: SignedIn) -> None:
    c, cat, prod = await setup(signed_in)
    pcs = await make_product(c, cat["id"], "pcs", selling_unit="pcs", pricing_basis="per_unit",
                             variants=[{"label": "x"}])  # fmt: skip
    url = f"/api/products/{prod['id']}"
    cases: list[tuple[str, dict[str, Any], str]] = [
        (url, {"selling_unit": "sheet"}, "selling_unit"),
        (url, {"selling_unit": "pcs"}, "selling_unit"),
        (f"/api/products/{pcs['id']}", {"pricing_basis": "per_kg"}, "pricing_basis"),
        (url, {"category_id": str(uuid.uuid4())}, "category_id"),
        (url, {"default_rate_paise": -1}, "default_rate_paise"),
        (url, {"default_rate_paise": 10**12 + 1}, "default_rate_paise"),
        (url, {"default_rate_paise": 27050.0}, "default_rate_paise"),
        (url, {"default_rate_paise": True}, "default_rate_paise"),
        (url, {"name": "  "}, "name"),
    ]
    before = await api.sql("select * from products order by id")
    for target, body, field in cases:
        resp = await c.patch(target, json=body)
        assert resp.status_code == 400, (body, resp.text)
        assert fields(resp) == {field}, (body, fields(resp))
        for problem in resp.json()["error"]["details"]["fields"]:
            assert prod["variants"][0]["label"] not in problem["message"]
            if field in ("selling_unit", "pricing_basis"):
                assert "1 size(s)" in problem["message"]
    assert await api.sql("select * from products order by id") == before
    coil = await make_product(c, cat["id"], "coil", selling_unit="pcs", pricing_basis="per_kg",
                              variants=[{"label": "c", "approx_grams_per_unit": 5}])  # fmt: skip
    resp = await c.patch(f"/api/products/{coil['id']}", json={"selling_unit": "kg"})
    assert resp.status_code == 200 and resp.json()["edited"] is True


async def test_a3_39_not_found_and_guard_order(api: Api, signed_in: SignedIn) -> None:
    c, cat, prod = await setup(signed_in)
    other = await make_product(c, cat["id"], "other")
    foreign = f"/api/products/{prod['id']}/variants/{other['variants'][0]['id']}"
    missing = [
        f"/api/categories/{uuid.uuid4()}",
        f"/api/products/{uuid.uuid4()}",
        f"/api/products/{uuid.uuid4()}/variants/{prod['variants'][0]['id']}",
        f"/api/products/{prod['id']}/variants/{uuid.uuid4()}",
        foreign,
    ]
    for url in missing:
        resp = await c.patch(url, json={"sort_order": 1} if "variants" in url else {"name": "N"})
        assert (resp.status_code, resp.json()["error"]["code"]) == (404, "not_found"), url
    urls = [f"/api/categories/{cat['id']}", f"/api/products/{prod['id']}", vurl(prod)]
    await api.make_user("flagged@example.test", "owner", must_change=True)
    flagged = api.client()
    await api.login(flagged, "flagged@example.test")
    bad = {"nonsense": 1}
    async with api.client() as anon:
        for url in urls:
            resp = await anon.patch(url, json=bad)
            assert (resp.status_code, resp.json()["error"]["code"]) == (401, "unauthenticated")
            resp = await flagged.patch(url, json=bad)
            assert resp.json()["error"]["code"] == "password_change_required", resp.text
            token = flagged.headers.pop("X-CSRF-Token")
            resp = await flagged.patch(url, json=bad)
            assert (resp.status_code, resp.json()["error"]["code"]) == (403, "csrf_failed")
            flagged.headers["X-CSRF-Token"] = token
    for table in ("categories", "products", "product_variants"):
        assert await api.sql(f"select 1 from {table} where edited") == []  # noqa: S608


async def _blocked(api: Api) -> None:
    for _ in range(100):
        if await api.sql("select 1 from pg_locks where not granted"):
            return
        await asyncio.sleep(0.1)
    raise AssertionError("the edit never waited for the lock")


async def test_a3_40_concurrent_edits(api: Api, signed_in: SignedIn) -> None:
    c, _, prod = await setup(signed_in)
    vid = uuid.UUID(prod["variants"][0]["id"])
    async with api.maker() as other:
        await other.execute(
            text("update product_variants set default_rate_paise = 500 where id = :i"), {"i": vid}
        )
        waiting = asyncio.create_task(c.patch(vurl(prod), json={"default_rate_paise": 500}))
        await _blocked(api)
        await other.commit()
    resp = await waiting
    assert resp.status_code == 200 and resp.json()["default_rate_paise"] == 500
    assert mark(resp.json()) == UNEDITED  # equal to the committed value: not an edit

    sales = await signed_in("sales@example.test", "sales")
    pairs = [("one", 111), ("two", 222)]
    done = await asyncio.gather(
        *(
            client.patch(vurl(prod), json={"label": label, "default_rate_paise": rate})
            for client, (label, rate) in zip((c, sales), pairs, strict=True)
        )
    )
    assert [r.status_code for r in done] == [200, 200]
    row = (await detail(c, prod))["variants"][0]
    later = max((r.json() for r in done), key=lambda b: when(b["edited_at"]))
    assert (row["label"], row["default_rate_paise"]) in pairs
    assert row == later


async def test_a3_40_a_size_edit_waits_for_the_product_lock(api: Api, signed_in: SignedIn) -> None:
    c, _, prod = await setup(signed_in, variants=[variant("a"), variant("b", sort_order=1)])
    ids = {"p": uuid.UUID(prod["id"]), "v": uuid.UUID(prod["variants"][1]["id"])}
    async with api.maker() as other:
        await other.execute(text("select 1 from products where id = :p for update"), ids)
        await other.execute(text("update product_variants set label = 'z' where id = :v"), ids)
        waiting = asyncio.create_task(c.patch(vurl(prod), json={"label": "z"}))
        await _blocked(api)
        await other.commit()
    resp = await waiting
    assert resp.status_code == 400 and fields(resp) == {"label"}


async def test_a3_41_public_catalog_after_edits(api: Api, signed_in: SignedIn) -> None:
    c, _, prod = await setup(signed_in)
    await c.patch(f"/api/products/{prod['id']}", json={"name": "Shown Name"})
    await c.patch(vurl(prod), json={"size_mm": "25.4"})
    async with api.client() as anon:
        for url in ("/api/public/catalog", f"/api/public/products/{prod['slug']}"):
            resp = await anon.get(url)
            assert resp.status_code == 200
            assert "Shown Name" in resp.text and "25.4" in resp.text
            assert "edited" not in resp.text
        await c.patch(f"/api/products/{prod['id']}", json={"is_published": False})
        assert "Shown Name" not in (await anon.get("/api/public/catalog")).text
        assert (await anon.get(f"/api/public/products/{prod['slug']}")).status_code == 404


async def test_a3_43_edited_and_time_must_agree(api: Api, signed_in: SignedIn) -> None:
    c, _, prod = await setup(signed_in)
    for table in ("categories", "products", "product_variants"):
        for bad in ("edited = true", "edited_at = now()"):
            with pytest.raises(IntegrityError, match="edited_consistent"):
                await api.sql(f"update {table} set {bad}")  # noqa: S608
    editor = await signed_in("sales@example.test", "sales")
    await editor.patch(vurl(prod), json={"default_rate_paise": 1})
    uid = uuid.UUID(await user_id(api, "sales@example.test"))
    await api.sql("delete from sessions where user_id = :i", i=uid)
    await api.sql("delete from users where id = :i", i=uid)
    row = (await detail(c, prod))["variants"][0]
    assert row["edited"] is True and row["edited_at"] and row["edited_by"] is None
    for table in ("categories", "products"):
        await api.make_user(f"{table}@example.test", "sales")
        gone = uuid.UUID(await user_id(api, f"{table}@example.test"))
        await api.sql(
            f"update {table} set edited = true, edited_at = now(), edited_by = :i",  # noqa: S608
            i=gone,
        )
        await api.sql("delete from users where id = :i", i=gone)
        assert (await api.sql(f"select edited, edited_by from {table}"))[0] == (True, None)  # noqa: S608
