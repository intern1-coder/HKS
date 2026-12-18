"""Added items and the star (D62): owner adds go to the catalogue, staff adds stay pending."""

from collections.abc import Awaitable, Callable

import httpx
from support import Api
from test_a4_pdf import flat, pages, renders
from test_a4_quotations import act, again, line, make, put, reach
from test_a5_bills import direct, draft, issued, save, store  # noqa: F401 (autouse)

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
SALES, OWNER, OFFICE = "sales@example.test", "owner@example.test", "office@example.test"
NOTE = "item catalogue mein approved nahi; owner verified item list ke liye bina star."
STAR = "\u2605"


async def catalogue_names(api: Api) -> list[str]:
    rows = await api.sql(
        "select p.name from products p join categories c on c.id = p.category_id "
        "where c.slug = 'new-items' order by p.name"
    )
    return [r[0] for r in rows]


async def products(api: Api) -> int:
    return (await api.sql("select count(*) from products"))[0][0]


async def test_added_01_owner_item_goes_to_the_catalogue_approved(
    api: Api, signed_in: SignedIn
) -> None:
    owner = await signed_in(OWNER, "owner")
    q, _ = await make(owner, items=[line(description="SAMPLE New Valve")])
    (item,) = q["items"]
    assert item["item_status"] == "approved" and item["product_id"] is not None
    assert await catalogue_names(api) == ["SAMPLE New Valve"]
    cats = await api.sql("select is_published from categories where slug = 'new-items'")
    assert cats[0][0] is False  # the website does not show it
    got = await owner.get(f"/api/products/{item['product_id']}")
    assert got.status_code == 200 and got.json()["name"] == "SAMPLE New Valve"


async def test_added_02_staff_item_stays_pending_and_out_of_the_catalogue(
    api: Api, signed_in: SignedIn
) -> None:
    for email, role in ((SALES, "sales"), (OFFICE, "office")):
        c = await signed_in(email, role)
        q, _ = await make(c, items=[line(description=f"SAMPLE Staff {role}")])
        (item,) = q["items"]
        assert item["item_status"] == "pending" and item["product_id"] is None
    assert await catalogue_names(api) == []


async def test_added_03_a_catalogue_line_is_approved(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in(OWNER, "owner")
    first, _ = await make(owner, items=[line(description="SAMPLE Seed Item")])
    product_id = first["items"][0]["product_id"]
    sales = await signed_in(SALES, "sales")
    q, _ = await make(sales, items=[line(product_id=product_id, description="SAMPLE Seed Item")])
    assert q["items"][0]["item_status"] == "approved"


async def test_added_04_the_client_cannot_set_the_status(api: Api, signed_in: SignedIn) -> None:
    sales = await signed_in(SALES, "sales")
    q, _ = await make(sales, items=[line(item_status="approved")])
    assert q["items"][0]["item_status"] == "pending"


async def test_added_05_saving_again_does_not_make_a_second_product(
    api: Api, signed_in: SignedIn
) -> None:
    owner = await signed_in(OWNER, "owner")
    q, sent = await make(owner, items=[line(description="SAMPLE Once")])
    before = await products(api)
    for _ in range(2):
        resp = await put(owner, again(q, sent), q["id"])
        assert resp.status_code == 200, resp.text
        q = resp.json()
    assert await products(api) == before
    assert q["items"][0]["item_status"] == "approved"
    # Sent back by a salesperson, without the product, it stays approved and unchanged.
    sales = await signed_in(SALES, "sales")
    resp = await put(sales, again(q, sent), q["id"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["items"][0]["item_status"] == "approved"
    assert await products(api) == before


async def test_added_06_editing_a_pending_line_leaves_it_pending(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES, "sales")
    q, sent = await make(sales, items=[line(description="SAMPLE Pending")])
    sent["items"][0]["rate_paise"] = 9000
    owner = await signed_in(OWNER, "owner")
    resp = await put(owner, again(q, sent), q["id"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["items"][0]["item_status"] == "pending"
    assert await catalogue_names(api) == []


async def test_added_07_staff_add_pending_then_owner_approves(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES, "sales")
    q, _ = await make(sales, items=[line(description="SAMPLE Approve Me"), line()])
    pending = q["items"][0]
    assert pending["item_status"] == "pending"
    error = await sales.post(f"/api/quotations/{q['id']}/items/{pending['id']}/approve")
    assert error.status_code == 403
    assert (await sales.get(f"/api/quotations/{q['id']}")).json()["items"][0]["item_status"] == (
        "pending"
    )
    owner = await signed_in(OWNER, "owner")
    resp = await owner.post(f"/api/quotations/{q['id']}/items/{pending['id']}/approve")
    assert resp.status_code == 200, resp.text
    first = resp.json()["items"][0]
    assert first["item_status"] == "approved" and first["product_id"] is not None
    assert resp.json()["items"][1]["item_status"] == "pending"  # only that line
    assert await catalogue_names(api) == ["SAMPLE Approve Me"]
    # Approving again changes nothing and makes no second product.
    again_ = await owner.post(f"/api/quotations/{q['id']}/items/{pending['id']}/approve")
    assert again_.status_code == 200 and await catalogue_names(api) == ["SAMPLE Approve Me"]
    stored = (await sales.get(f"/api/quotations/{q['id']}")).json()["items"][0]
    assert stored["item_status"] == "approved"


async def test_added_08_approve_unknown_things_are_404(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in(OWNER, "owner")
    q, _ = await make(owner)
    bad = "00000000-0000-0000-0000-000000000000"
    for path in (
        f"/api/quotations/{bad}/items/{bad}/approve",
        f"/api/quotations/{q['id']}/items/{bad}/approve",
        f"/api/bills/{bad}/items/{bad}/approve",
    ):
        resp = await owner.post(path)
        assert resp.status_code == 404, path


async def test_added_09_a_bill_made_from_the_quotation_keeps_the_status(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES, "sales")
    q, _ = await reach(sales, "approved", items=[line(description="SAMPLE Carry On")])
    resp = await act(sales, q, "bill")
    assert resp.status_code == 201, resp.text
    bill = resp.json()
    assert bill["items"][0]["item_status"] == "pending"
    owner = await signed_in(OWNER, "owner")
    approved = await owner.post(f"/api/bills/{bill['id']}/items/{bill['items'][0]['id']}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["items"][0]["item_status"] == "approved"
    assert await catalogue_names(api) == ["SAMPLE Carry On"]


async def test_added_10_a_direct_bill_follows_who_adds_the_item(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES, "sales")
    bill, _ = await direct(sales, items=[line(description="SAMPLE Direct")])
    assert bill["items"][0]["item_status"] == "pending"
    owner = await signed_in(OWNER, "owner")
    other, _ = await direct(owner, items=[line(description="SAMPLE Owner Direct")])
    assert other["items"][0]["item_status"] == "approved"
    assert await catalogue_names(api) == ["SAMPLE Owner Direct"]


async def test_added_11_an_issued_bill_is_frozen_and_cannot_be_approved(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES, "sales")
    bill, _ = await direct(sales, items=[line(description="SAMPLE Frozen")])
    done = await issued(sales, bill)
    assert done["items"][0]["item_status"] == "pending"
    owner = await signed_in(OWNER, "owner")
    resp = await owner.post(f"/api/bills/{bill['id']}/items/{done['items'][0]['id']}/approve")
    assert resp.status_code == 409 and resp.json()["error"]["code"] == "invalid_transition"
    snap = (await api.sql("select snapshot from bills where id = :i", i=bill["id"]))[0][0]
    assert snap["items"][0]["item_status"] == "pending"


async def test_added_12_the_free_text_line_of_a_draft_bill_resave_is_stable(
    api: Api, signed_in: SignedIn
) -> None:
    owner = await signed_in(OWNER, "owner")
    bill, sent = await direct(owner, items=[line(description="SAMPLE Stable")])
    before = await products(api)
    resp = await save(owner, {**sent, "version": bill["version"]}, bill["id"])
    assert resp.status_code == 200, resp.text
    assert await products(api) == before
    assert resp.json()["items"][0]["product_id"] == bill["items"][0]["product_id"]
    assert draft()["items"]  # the helper is the same one the bill tests use


@renders
async def test_added_13_the_quotation_pdf_shows_the_star_until_the_owner_approves(
    api: Api, signed_in: SignedIn
) -> None:
    sales = await signed_in(SALES, "sales")
    q, _ = await reach(sales, "confirmed", items=[line(description="SAMPLE Star Item"), line()])
    text = flat(" ".join(pages((await sales.get(f"/api/quotations/{q['id']}/pdf")).content)))
    assert f"SAMPLE Star Item {STAR}" in text and NOTE in text
    assert text.count(STAR) == 3  # the two added lines and the note
    owner = await signed_in(OWNER, "owner")
    item = q["items"][0]
    assert (await owner.post(f"/api/quotations/{q['id']}/items/{item['id']}/approve")).status_code
    other = q["items"][1]
    await owner.post(f"/api/quotations/{q['id']}/items/{other['id']}/approve")
    text = flat(" ".join(pages((await sales.get(f"/api/quotations/{q['id']}/pdf")).content)))
    assert STAR not in text and NOTE not in text and "SAMPLE Star Item" in text


@renders
async def test_added_14_the_bill_pdf_shows_the_star(api: Api, signed_in: SignedIn) -> None:
    sales = await signed_in(SALES, "sales")
    bill, _ = await direct(sales, items=[line(description="SAMPLE Star Bill")])
    done = await issued(sales, bill)
    resp = await sales.get(f"/api/bills/{done['id']}/pdf")
    assert resp.status_code == 200
    text = flat(" ".join(pages(resp.content)))
    assert f"SAMPLE Star Bill {STAR}" in text and NOTE in text
    assert resp.headers["content-disposition"] == 'attachment; filename="Bill-LE-B-0001.pdf"'
    # Approving later never changes an issued bill's PDF.
    owner = await signed_in(OWNER, "owner")
    await owner.post(f"/api/bills/{done['id']}/items/{done['items'][0]['id']}/approve")
    assert (await sales.get(f"/api/bills/{done['id']}/pdf")).content == resp.content
