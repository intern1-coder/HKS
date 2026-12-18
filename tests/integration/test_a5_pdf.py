"""A5: the bill PDF (docs/pdf/bill/README.md). Rendering needs Pango, as the quotation PDF does."""

import io
import json
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from pypdf import PdfReader
from support import Api
from test_a4_pdf import FIXTURES, renders
from test_a5_bills import cancel, direct, issued, item, kg_pipe, resend, save

from app.pdf.bill import (
    FOOTER_MM,
    ONE_PAGE_FOOTER_MM,
    PDF_DIR,
    bill_html,
    render_bill,
)
from app.schemas.bills import BillSnapshot

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
CONTACT = ("9784656493", "Halladakeri", "lakshmienterprises8998@gmail.com")


@pytest.fixture(autouse=True)
def store(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    kept: dict[str, bytes] = {}
    monkeypatch.setattr("app.routes.bill_api.put_pdf", kept.__setitem__)
    monkeypatch.setattr("app.routes.bill_api.get_pdf", kept.__getitem__)
    return kept


def snapshot(count: int = 6, **over: Any) -> BillSnapshot:
    name = "bill-24-lines" if count > 6 else "bill-6-lines"
    data = json.loads((FIXTURES / f"{name}.json").read_text("utf-8"))
    base = data["items"]
    data["items"] = [
        {**base[i % len(base)], "id": str(uuid.uuid4()), "position": i + 1} for i in range(count)
    ]
    total = sum(i["amount_paise"] for i in data["items"])
    data.update(subtotal_paise=total, total_paise=total)
    data.update(over)
    return BillSnapshot.model_validate(data)


def pages(pdf: bytes) -> list[str]:
    return [" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(pdf)).pages]


def in_order(text: str, *parts: str) -> None:
    at = 0
    for part in parts:
        found = text.find(part, at)
        assert found >= 0, f"{part!r} not found after position {at} in {text!r}"
        at = found + len(part)


def row_numbers(text: str, last: int) -> list[int]:
    words = text.split()
    return [n for n in range(1, last + 1) if f"{n:02d}" in words]


@renders
def test_a5_15_the_one_page_bill() -> None:
    found = pages(render_bill(snapshot(6)))
    assert len(found) == 1
    text = found[0]
    for part in (
        "Lakshmi Enterprises",
        "2844, Halladakeri Main Rd, Lashkar Mohalla,",
        "Phone: 9784656493",
        "LE",
        "Billed To:",
        "Customer Name",
        "LE/B/0001",
        "07 December 2026",
        "Subtotal",
        "₹ 63,765.00",
        "Rupees Sixty-Three Thousand Seven Hundred Sixty-Five Only",
        "Thank You!",
        "BILL",
        *CONTACT,
    ):
        assert part in text, part
    assert row_numbers(text, 6) == [1, 2, 3, 4, 5, 6]
    assert "Stainless Steel and HPL Sheets" not in text
    assert "Quotation No" not in text and "Page 1 of 1" in text  # D61
    in_order(text, "Rupees", "Contact Details", "Phone", "Address", "Email", "Thank You!")


@renders
def test_a5_16_the_multi_page_bill() -> None:
    first, second, third = pages(render_bill(snapshot(24)))
    for text in (first, second, third):
        for part in ("Billed To:", "Item Description", "BILL", "LE/B/0001", *CONTACT):
            assert part in text, part
    # Page 1 holds 12 rows; the totals need the last page (D61), which here takes the 24th line.
    assert row_numbers(first, 12) == list(range(1, 13))
    assert all(f"{n:02d}" in second.split() for n in range(13, 24))
    assert "24" not in second.split()
    in_order(third, "24", "SS Wall Bracket")
    for part in ("Total", "Rupees", "Thank You!"):
        assert part in third and part not in first and part not in second
    assert "₹ 1,31,275.00" in third
    assert "Rupees One Lakh Thirty-One Thousand Two Hundred Seventy-Five Only" in third
    assert "Page 1 of 3" in first and "Page 3 of 3" in third


@renders
@pytest.mark.parametrize(("count", "total"), [(24, 3), (40, 4)])
def test_a5_45_pages_of_a_longer_bill(count: int, total: int) -> None:
    found = pages(render_bill(snapshot(count)))
    assert len(found) == total
    for number, text in enumerate(found, 1):
        assert f"Page {number} of {total}" in text
        assert "Contact Details" not in text
        for part in CONTACT:
            assert part in text
        for part in ("Subtotal", "Amount in words", "Thank You!"):
            assert (part in text) == (number == total), (part, number)


@renders
def test_a5_17_weighed_pipe() -> None:
    snap = snapshot(1)
    snap.items[0].actual_grams = 180250
    text = pages(render_bill(snap))[0]
    assert "180.250" in text
    assert "estimate" not in text.lower() and "weigh" not in text.lower()


@renders
@pytest.mark.parametrize("count", [6, 24])
def test_a5_18_no_tax_words_and_no_images(count: int) -> None:
    pdf = render_bill(snapshot(count))
    text = " ".join(pages(pdf))
    for word in ("GST", "GSTIN", "HSN", "CGST", "SGST", "IGST", "%"):
        assert word not in text
    assert [len(p.images) for p in PdfReader(io.BytesIO(pdf)).pages] == [1] * len(
        pages(pdf)
    )  # the logo


@renders
def test_a5_26_quotation_number_only_when_there_is_one() -> None:
    linked = pages(render_bill(snapshot(6, quotation_number="LE/QTN/2026/007")))[0]
    in_order(linked, "Bill Date", "Quotation No.", "LE/QTN/2026/007")
    assert "Quotation No" not in pages(render_bill(snapshot(6)))[0]


@renders
def test_a5_43_discount_and_round_off_rows() -> None:
    plain = pages(render_bill(snapshot(6)))[0]
    assert "Discount" not in plain and "Round off" not in plain
    cut = snapshot(6, discount_paise=10050, round_off_paise=50, total_paise=6366500)
    text = pages(render_bill(cut))[0]
    in_order(text, "Subtotal", "Discount", "100.50", "Round off", "0.50", "63,665.00")


def _walk(box: Any) -> Any:
    box = getattr(box, "_box", box)
    yield box
    for child in getattr(box, "children", ()):
        yield from _walk(child)


def within_the_page(snap: BillSnapshot) -> list[str]:
    """The table and the closing end above the footer rule on every page; returns the page texts."""
    from weasyprint import HTML

    document = HTML(string=bill_html(snap), base_url=str(PDF_DIR / "templates") + "/").render()
    # The one-page template's footer starts higher than the one of longer bills.
    footer = ONE_PAGE_FOOTER_MM if len(document.pages) == 1 else FOOTER_MM
    limit = footer * 96 / 25.4
    for sheet in document.pages:
        checked = 0
        for box in _walk(sheet._page_box):
            element = getattr(box, "element", None)
            classes = (element.get("class") or "").split() if element is not None else []
            if "lines" in classes or "closing" in classes:
                checked += 1
                assert box.position_y + box.margin_height() <= limit + 0.5, classes
        assert checked
    return pages(document.write_pdf())


@renders
@pytest.mark.parametrize("count", [1, 7, 12, 13, 18, 19, 30, 36, 40])
def test_a5_43_every_length_fits(count: int) -> None:
    snap = snapshot(count)
    for i, entry in enumerate(snap.items, 1):
        entry.description = f"Item{i}x"
    text = " ".join(within_the_page(snap))
    assert [i for i in range(1, count + 1) if text.count(f"Item{i}x") != 1] == []
    assert text.count("Thank You!") == 1


@renders
def test_a5_43_long_text_stays_on_the_page() -> None:
    snap = snapshot(24)
    snap.customer.name = "Sri Venkateshwara Engineering and Fabrication Works " * 2
    snap.customer.town = "Krishnarajanagara " * 4
    for i, entry in enumerate(snap.items, 1):
        entry.description = f"Mark{i}x " + "SS Pipe heavy duty mirror finish " * 3
        entry.note = "cut to size on site " * 4
    text = " ".join(within_the_page(snap))
    assert [i for i in range(1, 25) if text.count(f"Mark{i}x") != 1] == []
    assert "Works" in text


@renders
async def test_a5_13_the_stored_pdf_never_changes(
    api: Api, signed_in: SignedIn, store: dict[str, bytes]
) -> None:
    c = await signed_in("owner@example.test", "owner")
    bill, _ = await direct(c)
    early = await c.get(f"/api/bills/{bill['id']}/pdf")
    assert (early.status_code, early.json()["error"]["code"]) == (409, "pdf_not_available")
    done = await issued(c, bill)
    first = await c.get(f"/api/bills/{done['id']}/pdf")
    assert first.status_code == 200 and first.content.startswith(b"%PDF")
    assert first.headers["content-disposition"] == 'attachment; filename="Bill-LE-B-0001.pdf"'
    (kept,) = store.values()
    assert first.content == kept
    other, _ = await direct(c, items=[item(), kg_pipe()])
    await save(c, resend(other, items=[]), other["id"])
    assert (await c.get(f"/api/bills/{done['id']}/pdf")).content == first.content


@renders
async def test_a5_19_cancelled_bill_has_a_watermark(
    api: Api, signed_in: SignedIn, store: dict[str, bytes]
) -> None:
    c = await signed_in("owner@example.test", "owner")
    done = await issued(c, (await direct(c))[0])
    original = dict(store)
    await cancel(c, done)
    marked = (await c.get(f"/api/bills/{done['id']}/pdf")).content
    assert "CANCELLED" in pages(marked)[0]
    assert "CANCELLED" not in pages(next(iter(original.values())))[0]
    assert store == original
