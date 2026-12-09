"""A3 cases that need only the database: categories, products, variants, rates, search, public."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from support import Api

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
EDITORS = ("owner", "office")
READERS = ("owner", "sales", "office", "accountant")
NO_EDIT = ("sales", "accountant")


def variant(label: str = '3/4" pipe', **over: Any) -> dict[str, Any]:
    return {"label": label, "length_option": "12ft", "approx_grams_per_unit": 1952, **over}


def pipe(category_id: str, slug: str = "ss-304-round-pipe", **over: Any) -> dict[str, Any]:
    return {
        "category_id": category_id,
        "name": "SS 304 Round Pipe",
        "slug": slug,
        "grade": "304",
        "finish": "Mirror",
        "selling_unit": "length",
        "pricing_basis": "per_kg",
        "default_rate_paise": 26000,
        "is_published": True,
        "variants": [variant()],
        **over,
    }


async def make_category(
    c: httpx.AsyncClient, slug: str = "ss-pipes", **over: Any
) -> dict[str, Any]:
    body = {"name": "SS Pipes", "slug": slug, "is_published": True, **over}
    resp = await c.post("/api/categories", json=body)
    assert resp.status_code == 201, resp.text
    out: dict[str, Any] = resp.json()
    return out


async def make_product(
    c: httpx.AsyncClient, category_id: str, slug: str = "ss-304-round-pipe", **over: Any
) -> dict[str, Any]:
    resp = await c.post("/api/products", json=pipe(category_id, slug, **over))
    assert resp.status_code == 201, resp.text
    out: dict[str, Any] = resp.json()
    return out


def fields(resp: httpx.Response) -> set[str]:
    return {f["field"] for f in resp.json()["error"]["details"]["fields"]}


# ---- A3-01 and A3-02 ---------------------------------------------------------------------------


@pytest.mark.parametrize("role", EDITORS)
async def test_a3_01_editor_creates_category_and_product(
    api: Api, signed_in: SignedIn, role: str
) -> None:
    c = await signed_in(f"{role}@example.test", role)
    parent = await make_category(c, "steel", name="Steel")
    child = await make_category(c, "ss-pipes", parent_id=parent["id"])
    assert child["parent_id"] == parent["id"]
    prod = await make_product(
        c,
        child["id"],
        variants=[variant("A", sort_order=2), variant("B", sort_order=1, length_option="20ft")],
    )
    assert prod["is_active"] is True
    assert prod["variant_count"] == 2
    assert prod["thumbnail_url"] is None
    assert [v["label"] for v in prod["variants"]] == ["B", "A"]  # sort_order decides
    assert all(uuid.UUID(v["id"]) for v in prod["variants"])
    listed = (await c.get(f"/api/products?category={child['id']}")).json()
    assert [p["id"] for p in listed["items"]] == [prod["id"]]
    assert listed["total"] == 1


async def test_a3_02_a3_08_roles_without_catalog_edit_are_refused(
    api: Api, signed_in: SignedIn
) -> None:
    owner = await signed_in("owner@example.test", "owner")
    cat = await make_category(owner)
    prod = await make_product(owner, cat["id"])
    for role in NO_EDIT:
        c = await signed_in(f"{role}@example.test", role)
        calls = [
            await c.post("/api/categories", json={"name": "X", "slug": "x"}),
            await c.patch(f"/api/categories/{cat['id']}", json={"name": "Y"}),
            await c.delete(f"/api/categories/{cat['id']}"),
            await c.post("/api/products", json=pipe(cat["id"], "other")),
            await c.patch(f"/api/products/{prod['id']}", json={"name": "Y"}),
            await c.delete(f"/api/products/{prod['id']}"),
            await c.post(
                f"/api/products/{prod['id']}/images",
                files={"file": ("a.jpg", b"x", "image/jpeg")},
            ),
            await c.delete(f"/api/images/{uuid.uuid4()}"),
            # the permission is checked before the body: an invalid body is still 403
            await c.post("/api/products", json={"nonsense": 1}),
        ]
        for resp in calls:
            assert resp.status_code == 403, (role, resp.request.url, resp.text)
            err = resp.json()["error"]
            assert err["code"] == "forbidden_role"
            assert err["details"] == {"permission": "catalog.edit"}
    assert len(await api.sql("select 1 from categories")) == 1
    assert len(await api.sql("select 1 from products")) == 1
    assert (await api.sql("select name from products"))[0][0] == "SS 304 Round Pipe"


async def test_a3_08_csrf_and_forced_change(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    saved = owner.headers.pop("X-CSRF-Token")
    resp = await owner.post("/api/categories", json={"name": "X", "slug": "x"})
    assert (resp.status_code, resp.json()["error"]["code"]) == (403, "csrf_failed")
    owner.headers["X-CSRF-Token"] = saved
    await api.make_user("flagged@example.test", "owner", must_change=True)
    flagged = api.client()
    await api.login(flagged, "flagged@example.test")
    for resp in (
        await flagged.get("/api/categories"),
        await flagged.get("/api/products"),
        await flagged.post("/api/categories", json={"name": "X", "slug": "x"}),
    ):
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "password_change_required"
    assert await api.sql("select 1 from categories") == []


# ---- A3-07 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", READERS)
async def test_a3_07_every_staff_role_can_read_with_rates(
    api: Api, signed_in: SignedIn, role: str
) -> None:
    owner = await signed_in("boss@example.test", "owner")
    cat = await make_category(owner)
    prod = await make_product(owner, cat["id"], variants=[variant(default_rate_paise=27000)])
    c = owner if role == "owner" else await signed_in(f"{role}@example.test", role)
    assert (await c.get("/api/categories")).status_code == 200
    page = (await c.get("/api/products")).json()
    assert page["items"][0]["default_rate_paise"] == 26000
    detail = await c.get(f"/api/products/{prod['id']}")
    assert detail.status_code == 200
    assert detail.json()["variants"][0]["default_rate_paise"] == 27000
    async with api.client() as anon:
        for url in ("/api/categories", "/api/products", f"/api/products/{prod['id']}"):
            resp = await anon.get(url)
            assert (resp.status_code, resp.json()["error"]["code"]) == (401, "unauthenticated")


# ---- categories ----------------------------------------------------------------------------------


async def test_a3_09_category_rules(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    first = await make_category(c, "ss-pipes")
    dup = await c.post("/api/categories", json={"name": "Other", "slug": "ss-pipes"})
    assert dup.status_code == 400 and fields(dup) == {"slug"}
    bad_parent = await c.post(
        "/api/categories", json={"name": "Z", "slug": "z", "parent_id": str(uuid.uuid4())}
    )
    assert bad_parent.status_code == 400 and fields(bad_parent) == {"parent_id"}
    blank = await c.post("/api/categories", json={"name": "   ", "slug": "blank"})
    assert blank.status_code == 400 and fields(blank) == {"name"}
    bad_slug = await c.post("/api/categories", json={"name": "Z", "slug": "Bad Slug"})
    assert bad_slug.status_code == 400 and fields(bad_slug) == {"slug"}
    assert len(await api.sql("select 1 from categories")) == 1

    patched = await c.patch(
        f"/api/categories/{first['id']}",
        json={"name": "  Pipes  ", "description": "d", "sort_order": 7, "is_published": False},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert (body["name"], body["description"], body["sort_order"], body["is_published"]) == (
        "Pipes",
        "d",
        7,
        False,
    )
    assert body["slug"] == "ss-pipes"  # the slug is not editable
    only = await c.patch(f"/api/categories/{first['id']}", json={"sort_order": 9})
    assert only.json()["name"] == "Pipes" and only.json()["sort_order"] == 9
    missing = await c.patch(f"/api/categories/{uuid.uuid4()}", json={"name": "N"})
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")


async def test_a3_10_delete_category_rules(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    empty = await make_category(c, "empty")
    assert (await c.delete(f"/api/categories/{empty['id']}")).status_code == 204
    assert await api.sql("select 1 from categories") == []

    with_product = await make_category(c, "with-product")
    await make_product(c, with_product["id"])
    resp = await c.delete(f"/api/categories/{with_product['id']}")
    assert resp.status_code == 409
    err = resp.json()["error"]
    assert err["code"] == "in_use"
    assert err["details"] == {"products": 1, "children": 0}

    parent = await make_category(c, "parent")
    await make_category(c, "kid", parent_id=parent["id"])
    resp = await c.delete(f"/api/categories/{parent['id']}")
    assert resp.status_code == 409
    assert resp.json()["error"]["details"] == {"products": 0, "children": 1}
    assert len(await api.sql("select 1 from categories")) == 3
    missing = await c.delete(f"/api/categories/{uuid.uuid4()}")
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")


async def test_a3_24_delete_waits_for_a_product_inserted_at_the_same_time(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in("owner@example.test", "owner")
    cat = await make_category(c)
    async with api.maker() as other:
        await other.execute(
            text(
                "insert into products (category_id, name, slug, selling_unit, pricing_basis) "
                "values (:c, 'Late', 'late', 'pcs', 'per_unit')"
            ),
            {"c": cat["id"]},
        )
        waiting = asyncio.create_task(c.delete(f"/api/categories/{cat['id']}"))
        # commit only once the delete is really blocked on the other transaction's lock
        for _ in range(100):
            if await api.sql("select 1 from pg_locks where not granted"):
                break
            await asyncio.sleep(0.1)
        else:
            raise AssertionError("the delete never waited for the lock")
        await other.commit()
    resp = await waiting
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "in_use"
    assert len(await api.sql("select 1 from categories")) == 1
    assert len(await api.sql("select 1 from products")) == 1


# ---- products ------------------------------------------------------------------------------------


async def test_a3_11_product_validation(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    cid = cat["id"]
    await make_product(c, cid, "taken")

    def sheet(**over: Any) -> dict[str, Any]:
        return {"label": "8x4", **over}

    cases: list[tuple[dict[str, Any], set[str]]] = [
        (
            pipe(cid, "a", variants=[{"label": "x", "approx_grams_per_unit": 5}]),
            {"variants.0.length_option"},
        ),
        (
            pipe(
                cid,
                "b",
                selling_unit="pcs",
                pricing_basis="per_unit",
                variants=[{"label": "x", "length_option": "12ft"}],
            ),
            {"variants.0.length_option"},
        ),
        (
            pipe(cid, "c", selling_unit="sheet", pricing_basis="per_unit", variants=[sheet()]),
            {"variants.0.sheet_width_mm", "variants.0.sheet_length_mm", "variants.0.thickness_mm"},
        ),
        (
            pipe(cid, "d", variants=[{"label": "x", "length_option": "12ft"}]),
            {"variants.0.approx_grams_per_unit"},
        ),
        (pipe(cid, "e", variants=[variant("Same"), variant(" same ")]), {"variants.1.label"}),
        (pipe(str(uuid.uuid4()), "f"), {"category_id"}),
        (pipe(cid, "taken"), {"slug"}),
        (pipe(cid, "g", variants=[]), {"variants"}),
        (pipe(cid, "h", name="   "), {"name"}),
        (pipe(cid, "i", default_rate_paise=10**12 + 1), {"default_rate_paise"}),
        (pipe(cid, "j", default_rate_paise=-1), {"default_rate_paise"}),
        (pipe(cid, "k", variants=[variant(size_mm="1.234")]), {"variants.0.size_mm"}),
        (pipe(cid, "l", variants=[variant(label="  ")]), {"variants.0.label"}),
    ]
    for body, expected in cases:
        resp = await c.post("/api/products", json=body)
        assert resp.status_code == 400, (body["slug"], resp.text)
        assert resp.json()["error"]["code"] == "validation_failed"
        assert expected <= fields(resp), (body["slug"], fields(resp))
    assert len(await api.sql("select 1 from products")) == 1  # only "taken"
    kg = await c.post(
        "/api/products",
        json=pipe(cid, "kg-ok", selling_unit="kg", variants=[{"label": "coil 1.2"}]),
    )
    assert kg.status_code == 201  # a per-kg item sold by kg needs no grams


async def test_a3_12_sizes_are_decimal_strings(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(
        c,
        cat["id"],
        variants=[
            variant("a", size_mm="1.2", thickness_mm="0.9"),
            variant("b", size_mm="19.05", sort_order=1),
            variant("c", size_mm="50", sort_order=2),
            variant("d", size_mm="1.20", sort_order=3),
        ],
    )
    got = {v["label"]: (v["size_mm"], v["thickness_mm"]) for v in prod["variants"]}
    assert got == {
        "a": ("1.2", "0.9"),
        "b": ("19.05", None),
        "c": ("50", None),
        "d": ("1.2", None),
    }
    raw = (await api.sql("select size_mm::text from product_variants where label = 'b'"))[0][0]
    assert raw == "19.05"
    again = (await c.get(f"/api/products/{prod['id']}")).json()
    assert [v["size_mm"] for v in again["variants"]] == ["1.2", "19.05", "50", "1.2"]
    assert all(
        isinstance(v["default_rate_paise"], int | type(None))
        and isinstance(v["approx_grams_per_unit"], int)
        for v in again["variants"]
    )
    for bad in ("123456", "1.234", "-1", "abc", "1e3"):
        resp = await c.post(
            "/api/products",
            json=pipe(cat["id"], f"bad-{bad}", variants=[variant(size_mm=bad)]),
        )
        assert resp.status_code == 400, bad
        assert "variants.0.size_mm" in fields(resp)


async def test_a3_13_patch_product(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(c, cat["id"])
    pid = prod["id"]
    resp = await c.patch(
        f"/api/products/{pid}",
        json={
            "name": "  Pipe 2  ",
            "is_published": False,
            "is_active": False,
            "default_rate_paise": 27050,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert (body["name"], body["is_published"], body["is_active"]) == ("Pipe 2", False, False)
    assert body["default_rate_paise"] == 27050 and isinstance(body["default_rate_paise"], int)
    assert len(body["variants"]) == 1  # the variants are untouched
    public = (await c.get("/api/public/catalog")).json()
    assert [p for cat_ in public["categories"] for p in cat_["products"]] == []
    staff = (await c.get("/api/products")).json()
    assert staff["items"][0]["is_active"] is False
    cleared = await c.patch(f"/api/products/{pid}", json={"default_rate_paise": None})
    assert cleared.json()["default_rate_paise"] is None
    keep = await c.patch(f"/api/products/{pid}", json={"name": None, "is_active": None})
    assert keep.json()["name"] == "Pipe 2" and keep.json()["is_active"] is False
    over = await c.patch(f"/api/products/{pid}", json={"default_rate_paise": 10**12 + 1})
    assert over.status_code == 400 and fields(over) == {"default_rate_paise"}
    blank = await c.patch(f"/api/products/{pid}", json={"name": "  "})
    assert blank.status_code == 400 and fields(blank) == {"name"}
    missing = await c.patch(f"/api/products/{uuid.uuid4()}", json={"name": "N"})
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")


async def test_a3_27_names_are_trimmed_and_blank_ones_refused(
    api: Api, signed_in: SignedIn
) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c, "trim", name="  Trimmed  ")
    assert cat["name"] == "Trimmed"
    prod = await make_product(c, cat["id"], name="  Pipe  ", variants=[variant("  3/4 in  ")])
    assert prod["name"] == "Pipe" and prod["variants"][0]["label"] == "3/4 in"
    for url, body, name in (
        ("/api/categories", {"name": "\t", "slug": "t"}, "name"),
        ("/api/products", pipe(cat["id"], "t", name=" \n "), "name"),
        ("/api/products", pipe(cat["id"], "u", variants=[variant(" ")]), "variants.0.label"),
    ):
        resp = await c.post(url, json=body)
        assert resp.status_code == 400 and name in fields(resp)


async def test_a3_14_delete_product_removes_its_children(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(c, cat["id"], variants=[variant("a"), variant("b")])
    await api.sql(
        "insert into product_images (product_id, storage_path) values (:p, 'products/x/a.jpg')",
        p=uuid.UUID(prod["id"]),
    )
    assert (await c.delete(f"/api/products/{prod['id']}")).status_code == 204
    for table in ("products", "product_variants", "product_images"):
        assert await api.sql(f"select 1 from {table}") == []  # noqa: S608
    again = await c.delete(f"/api/products/{prod['id']}")
    assert (again.status_code, again.json()["error"]["code"]) == (404, "not_found")
    assert (await c.get(f"/api/products/{prod['id']}")).status_code == 404


# ---- list and search -----------------------------------------------------------------------------


async def _search_fixture(c: httpx.AsyncClient) -> dict[str, str]:
    cat = await make_category(c, "pipes")
    other = await make_category(c, "bars", name="Bars")
    ids = {}
    ids["pipe"] = (
        await make_product(
            c,
            cat["id"],
            "pipe-304",
            name="SS 304 Round Pipe",
            grade="304",
            finish="Mirror",
            variants=[
                variant('3/4" OD x 1.2 mm x 12 ft', size_mm="19.05", thickness_mm="1.20"),
                variant('1.5" OD x 1.5 mm', size_mm="38.1", thickness_mm="1.5", sort_order=1),
            ],
        )
    )["id"]
    ids["pipe202"] = (
        await make_product(
            c,
            cat["id"],
            "pipe-202",
            name="SS 202 Pipe",
            grade="202",
            finish="Satin",
            variants=[variant("1 in", size_mm="25.4")],
        )
    )["id"]
    ids["bar"] = (
        await make_product(
            c,
            other["id"],
            "bar-316",
            name="Bright Bar",
            grade="316",
            finish=None,
            variants=[variant("10 mm", size_mm="10", sort_order=0)],
        )
    )["id"]
    ids["cat"] = cat["id"]
    ids["other"] = other["id"]
    return ids


async def _names(c: httpx.AsyncClient, query: str) -> list[str]:
    resp = await c.get(f"/api/products{query}")
    assert resp.status_code == 200, resp.text
    return [p["name"] for p in resp.json()["items"]]


async def test_a3_05_a3_15_search_and_pagination(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test", "sales")
    owner = await signed_in("owner@example.test", "owner")
    ids = await _search_fixture(owner)
    assert await _names(c, f"?category={ids['cat']}") == ["SS 202 Pipe", "SS 304 Round Pipe"]
    assert await _names(c, f"?category={ids['other']}") == ["Bright Bar"]
    assert await _names(c, f"?category={uuid.uuid4()}") == []
    # name, grade, finish, variant label, sizes: case-insensitive
    assert await _names(c, "?q=round") == ["SS 304 Round Pipe"]
    assert await _names(c, "?q=ROUND") == ["SS 304 Round Pipe"]
    assert await _names(c, "?q=202") == ["SS 202 Pipe"]
    assert await _names(c, "?q=satin") == ["SS 202 Pipe"]
    assert await _names(c, "?q=316") == ["Bright Bar"]
    assert await _names(c, "?q=1.5") == ["SS 304 Round Pipe"]  # label 1.5" and thickness 1.5
    assert await _names(c, "?q=19.05") == ["SS 304 Round Pipe"]
    assert await _names(c, "?q=25.4") == ["SS 202 Pipe"]
    assert await _names(c, "?q=10%20mm") == ["Bright Bar"]
    assert await _names(c, "?q=nothing-like-this") == []
    # LIKE wildcards are literal
    assert await _names(c, "?q=%25") == []
    assert await _names(c, "?q=_") == []
    # pages and order
    page1 = (await c.get("/api/products?page_size=2")).json()
    assert [p["name"] for p in page1["items"]] == ["Bright Bar", "SS 202 Pipe"]
    assert (page1["page"], page1["page_size"], page1["total"]) == (1, 2, 3)
    page2 = (await c.get("/api/products?page_size=2&page=2")).json()
    assert [p["name"] for p in page2["items"]] == ["SS 304 Round Pipe"]
    assert (await c.get("/api/products?page=3&page_size=2")).json()["items"] == []
    for bad in ("page_size=101", "page=0", "page_size=0", "q=" + "x" * 101):
        resp = await c.get(f"/api/products?{bad}")
        assert resp.status_code == 400, bad
        assert resp.json()["error"]["code"] == "validation_failed"
    # variant_count is shown on the summary
    summary = {
        p["name"]: p["variant_count"] for p in (await c.get("/api/products")).json()["items"]
    }
    assert summary == {"Bright Bar": 1, "SS 202 Pipe": 1, "SS 304 Round Pipe": 2}


# ---- public catalog ------------------------------------------------------------------------------

FORBIDDEN_KEY_PARTS = ("rate", "price", "paise", "grams", "specs", "is_active")


def keys(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        for k, v in node.items():
            found.add(k)
            found |= keys(v)
    elif isinstance(node, list):
        for item in node:
            found |= keys(item)
    return found


async def test_a3_04_a3_19_public_catalog(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    shown = await make_category(owner, "shown", name="Shown")
    hidden = await make_category(owner, "hidden", name="Hidden", is_published=False)
    await make_product(owner, shown["id"], "pub", name="Published", specs={"secret": 1})
    unpub = await make_product(owner, shown["id"], "unpub", name="Unpublished", is_published=False)
    inactive = await make_product(owner, shown["id"], "inactive", name="Inactive")
    await owner.patch(f"/api/products/{inactive['id']}", json={"is_active": False})
    await make_product(owner, hidden["id"], "in-hidden", name="In Hidden Category")
    assert unpub["is_published"] is False

    async with api.client() as anon:  # no session
        catalog = await anon.get("/api/public/catalog")
        assert catalog.status_code == 200
        body = catalog.json()
        assert [c["slug"] for c in body["categories"]] == ["shown"]
        assert [p["slug"] for p in body["categories"][0]["products"]] == ["pub"]
        found = {k.lower() for k in keys(body)}
        for part in FORBIDDEN_KEY_PARTS:
            assert not any(part in k for k in found), (part, found)
        product = body["categories"][0]["products"][0]
        assert set(product["variants"][0]) == {"label", "size_mm", "thickness_mm", "length_option"}
        assert "26000" not in catalog.text and "27000" not in catalog.text

        one = await anon.get("/api/public/products/pub")
        assert one.status_code == 200
        assert one.json()["category_slug"] == "shown"
        assert not any(p in k.lower() for k in keys(one.json()) for p in FORBIDDEN_KEY_PARTS)
        for slug in ("unpub", "inactive", "in-hidden", "does-not-exist"):
            resp = await anon.get(f"/api/public/products/{slug}")
            assert (resp.status_code, resp.json()["error"]["code"]) == (404, "not_found"), slug


# ---- failures around storage ---------------------------------------------------------------------


async def test_a3_17_upload_rejections_do_not_touch_storage(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.storage as storage

    def boom(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("a rejected upload reached S3")

    monkeypatch.setattr(storage, "put_catalog_object", boom)
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(c, cat["id"])
    url = f"/api/products/{prod['id']}/images"
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
    for name, data in (
        ("a.jpg", b"this is not a picture"),
        ("a.gif", b"GIF89a\x01\x00\x01\x00\x00\x00\x00;"),
        ("a.svg", svg),
        ("empty.jpg", b""),
    ):
        resp = await c.post(url, files={"file": (name, data, "image/jpeg")})
        assert resp.status_code == 400, name
        assert resp.json()["error"]["code"] == "validation_failed"
        assert fields(resp) == {"file"}
        assert "not a picture" not in resp.text
    too_big = await c.post(
        url, files={"file": ("big.jpg", b"\xff\xd8" + b"0" * (10 * 1024 * 1024), "image/jpeg")}
    )
    assert too_big.status_code == 400 and fields(too_big) == {"file"}
    no_file = await c.post(url)
    assert no_file.status_code == 400 and fields(no_file) == {"file"}
    unknown = await c.post(
        f"/api/products/{uuid.uuid4()}/images", files={"file": ("a.jpg", b"x", "image/jpeg")}
    )
    assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "not_found")
    assert await api.sql("select 1 from product_images") == []


async def test_a3_26_failed_put_leaves_no_row(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io

    from PIL import Image

    import app.storage as storage

    def down(*args: Any, **kwargs: Any) -> None:
        raise ConnectionError("storage is down")

    monkeypatch.setattr(storage, "put_catalog_object", down)
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(c, cat["id"])
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(buf, "JPEG")
    quiet = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api.app, raise_app_exceptions=False),
        base_url="http://test",
        cookies=c.cookies,
        headers=c.headers,
    )
    resp = await quiet.post(
        f"/api/products/{prod['id']}/images",
        files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert resp.status_code == 500
    assert await api.sql("select 1 from product_images") == []
    await quiet.aclose()


async def test_a3_26_failed_commit_removes_the_stored_file(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io

    from PIL import Image
    from sqlalchemy.ext.asyncio import AsyncSession

    import app.storage as storage

    stored: list[str] = []
    removed: list[list[str]] = []
    monkeypatch.setattr(storage, "put_catalog_object", lambda key, *_a, **_k: stored.append(key))
    monkeypatch.setattr(storage, "delete_catalog_objects", lambda keys: removed.append(keys))
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(c, cat["id"])
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(buf, "JPEG")

    real_commit = AsyncSession.commit
    calls = {"n": 0}

    async def failing_commit(self: AsyncSession) -> None:
        calls["n"] += 1
        if any(type(o).__name__ == "ProductImage" for o in self.new):
            raise RuntimeError("database went away")
        await real_commit(self)

    monkeypatch.setattr(AsyncSession, "commit", failing_commit)
    quiet = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api.app, raise_app_exceptions=False),
        base_url="http://test",
        cookies=c.cookies,
        headers=c.headers,
    )
    resp = await quiet.post(
        f"/api/products/{prod['id']}/images",
        files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert resp.status_code == 500
    assert len(stored) == 1
    assert removed == [stored]  # the object is deleted again
    monkeypatch.undo()
    assert await api.sql("select 1 from product_images") == []
    await quiet.aclose()


@pytest.mark.parametrize(
    ("variant_over", "field"),
    [
        ({"sheet_width_mm": 0}, "variants.0.sheet_width_mm"),
        ({"sheet_width_mm": -1}, "variants.0.sheet_width_mm"),
        ({"sheet_width_mm": 10_000_000}, "variants.0.sheet_width_mm"),
        ({"sheet_length_mm": 0}, "variants.0.sheet_length_mm"),
        ({"sheet_length_mm": -5}, "variants.0.sheet_length_mm"),
        ({"sheet_length_mm": 10_000_000}, "variants.0.sheet_length_mm"),
        ({"sort_order": 2_000_000}, "variants.0.sort_order"),
        ({"sort_order": -2_000_000}, "variants.0.sort_order"),
        ({"size_mm": "0"}, "variants.0.size_mm"),
        ({"size_mm": "0.00"}, "variants.0.size_mm"),
        ({"thickness_mm": "0"}, "variants.0.thickness_mm"),
        ({"approx_grams_per_unit": 10**9 + 1}, "variants.0.approx_grams_per_unit"),
    ],
)
async def test_a3_29_out_of_range_variant_numbers_are_400(
    api: Api, signed_in: SignedIn, variant_over: dict[str, Any], field: str
) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    resp = await c.post(
        "/api/products", json=pipe(cat["id"], "range", variants=[variant(**variant_over)])
    )
    assert resp.status_code == 400, resp.text
    assert resp.json()["error"]["code"] == "validation_failed"
    assert field in fields(resp)
    assert await api.sql("select 1 from products") == []
    assert await api.sql("select 1 from product_variants") == []


@pytest.mark.parametrize("order", [2_000_000, -2_000_000])
async def test_a3_29_category_sort_order_is_bounded(
    api: Api, signed_in: SignedIn, order: int
) -> None:
    c = await signed_in("office@example.test", "office")
    resp = await c.post("/api/categories", json={"name": "X", "slug": "x", "sort_order": order})
    assert resp.status_code == 400 and fields(resp) == {"sort_order"}
    cat = await make_category(c, "ok")
    resp = await c.patch(f"/api/categories/{cat['id']}", json={"sort_order": order})
    assert resp.status_code == 400 and fields(resp) == {"sort_order"}
    assert len(await api.sql("select 1 from categories")) == 1


async def test_a3_29_a_valid_sheet_still_works(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    resp = await c.post(
        "/api/products",
        json=pipe(
            cat["id"],
            "sheet-ok",
            selling_unit="sheet",
            pricing_basis="per_unit",
            variants=[
                {
                    "label": "8x4 1.2",
                    "sheet_width_mm": 1219,
                    "sheet_length_mm": 2438,
                    "thickness_mm": "1.2",
                }
            ],
        ),
    )
    assert resp.status_code == 201, resp.text
    v = resp.json()["variants"][0]
    assert (v["sheet_width_mm"], v["sheet_length_mm"], v["thickness_mm"]) == (1219, 2438, "1.2")


async def test_a3_31_nul_characters_are_a_400_not_a_500(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("office@example.test", "office")
    cat = await make_category(c)
    prod = await make_product(c, cat["id"])
    bad = "bad\u0000name"
    calls = [
        await c.post("/api/categories", json={"name": bad, "slug": "nul"}),
        await c.post("/api/categories", json={"name": "ok", "slug": "nul2", "description": bad}),
        await c.patch(f"/api/categories/{cat['id']}", json={"description": bad}),
        await c.post("/api/products", json=pipe(cat["id"], "nul-p", name=bad)),
        await c.post("/api/products", json=pipe(cat["id"], "nul-p2", variants=[variant(bad)])),
        await c.patch(f"/api/products/{prod['id']}", json={"description": bad}),
        await c.patch(f"/api/products/{prod['id']}", json={"grade": bad}),
    ]
    for resp in calls:
        assert resp.status_code == 400, (resp.request.url, resp.text)
        assert resp.json()["error"]["code"] == "validation_failed"
    assert len(await api.sql("select 1 from categories")) == 1
    assert len(await api.sql("select 1 from products")) == 1
    assert (await api.sql("select description from products"))[0][0] == ""
