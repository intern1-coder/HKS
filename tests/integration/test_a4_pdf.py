"""A4-26 to A4-35, A4-39 and A4-58: the quotation PDF.

Rendering needs Pango (the API image and CI have it). Where it is missing, as on a bare Windows
machine, the rendering tests are skipped; set REQUIRE_PDF=1 to make that a failure instead.
"""

import io
import json
import os
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from pypdf import PdfReader
from support import Api
from test_a4_quotations import act, again, body, error, line, make, pipe, put, reach

from app.config import get_settings
from app.pdf import render
from app.pdf.render import (
    PDF_DIR,
    inr,
    kg_text,
    plan,
    quotation_html,
    render_quotation,
    row_slots,
)
from app.schemas.quotations import Quotation

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pdf"
NOTE = (
    "Pipe and rod amounts are final after weighing (kg.gm) when the bill is made. "
    "Rates are valid for 15 days."
)


def _can_render() -> bool:
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


renders = pytest.mark.skipif(
    not _can_render() and not os.environ.get("REQUIRE_PDF"),
    reason="WeasyPrint's system libraries (Pango) are not installed here",
)


def fixture(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text("utf-8"))
    return data


def laid_out(q: Quotation) -> list[Any]:
    from weasyprint import HTML

    document = HTML(string=quotation_html(q), base_url=str(PDF_DIR / "templates") + "/").render()
    return [sheet._page_box for sheet in document.pages]


def within_the_page(q: Quotation) -> None:
    """The table and the totals end above the footer line (247 mm) on every page."""
    limit = 247 * 96 / 25.4
    for page in laid_out(q):
        found = [b for b in _walk(page) if _has_class(b, "lines") or _has_class(b, "closing")]
        assert found
        for box in found:
            assert box.position_y + box.margin_height() <= limit, box.element.get("class")


def _walk(box: Any) -> Any:
    """The box and everything in it; WeasyPrint wraps a fixed box in a placeholder."""
    box = getattr(box, "_box", box)
    yield box
    for child in getattr(box, "children", ()):
        yield from _walk(child)


def _has_class(box: Any, name: str) -> bool:
    element = getattr(box, "element", None)
    return element is not None and element.get("class") == name


def with_lines(count: int, at: int = 1, **one: Any) -> Quotation:
    data = fixture("quotation-6-lines")
    base = data["items"][3]
    data["items"] = [
        {**base, "id": str(uuid.uuid4()), "position": n, **(one if n == at else {})}
        for n in range(1, count + 1)
    ]
    return Quotation.model_validate(data)


def pages(pdf: bytes) -> list[str]:
    """The text of each page in reading order, with runs of spaces collapsed."""
    reader = PdfReader(io.BytesIO(pdf))
    return [
        re.sub(r"[ \t]+", " ", page.extract_text(extraction_mode="layout")) for page in reader.pages
    ]


def flat(text: str) -> str:
    return " ".join(text.split())


def in_order(text: str, parts: list[str]) -> None:
    at = 0
    for part in parts:
        found = text.find(part, at)
        assert found >= 0, f"{part!r} missing or out of order"
        at = found + len(part)


def no_images(pdf: bytes) -> None:
    assert [i for page in PdfReader(io.BytesIO(pdf)).pages for i in page.images] == []


def test_a4_money_and_weight_text() -> None:
    assert [inr(v) for v in (0, 5, 100000, 6376500, 11869500, 123456789000)] == [
        "0.00",
        "0.05",
        "1,000.00",
        "63,765.00",
        "1,18,695.00",
        "1,23,45,67,890.00",
    ]
    assert inr(-25) == "-0.25"
    assert [kg_text(g) for g in (25000, 180250, 5)] == ["25", "180.250", "0.005"]


def test_a4_31_html_escapes_text_and_names_no_tax() -> None:
    data = fixture("quotation-6-lines")
    data["customer"]["name"] = "<img src=x>"
    data["notes"] = "<script>"
    html = quotation_html(Quotation.model_validate(data))
    assert "<img" not in html and "<script" not in html
    assert "INTERNAL-ONLY-MARKER" not in html
    for word in ("GST", "HSN", "delivery", "Stainless Steel and HPL Sheets"):
        assert word not in html


@renders
def test_a4_26_one_page_a4_with_bundled_fonts() -> None:
    pdf = render_quotation(Quotation.model_validate(fixture("quotation-6-lines")))
    assert pdf.startswith(b"%PDF")
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 1
    box = reader.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (595, 842)
    fonts = {
        str(font.get_object()["/BaseFont"])
        for font in reader.pages[0]["/Resources"]["/Font"].values()
    }
    assert any("Carlito" in f for f in fonts) and any("Tinos" in f for f in fonts)
    assert all("Carlito" in f or "Tinos" in f for f in fonts), fonts


@renders
def test_a4_27_31_39_text_of_the_one_page_template() -> None:
    pdf = render_quotation(Quotation.model_validate(fixture("quotation-6-lines")))
    text = flat(pages(pdf)[0])
    in_order(
        text,
        [
            "Lakshmi Enterprises",
            "QUOTATION",
            "QUOTATION TO",
            "Quotation No",
            "LE/QTN/2026/001",
            "07 December 2026",
            "Quoted by: Salesperson Name",
            "Office Contact:",
            "01 SS Pipe - 304 Grade",
            "285.00 7,125.00",
            "02 SS Rod - 304 Grade",
            "310.00 4,650.00",
            "6,250.00 25,000.00",
            "95.00 1,140.00",
            "1,450.00 11,600.00",
            "06 HPL Sheet - Exterior",
            "2,850.00 14,250.00",
            "Sub Total",
            "₹ 63,765.00",
            "TOTAL",
            "₹ 63,765.00",
            "Terms & Conditions",
            "Phone",
            "Address",
            "Email",
            "office@example.test",
        ],
    )
    for part in NOTE.split():
        assert part in text
    assert "Stainless Steel and HPL Sheets" not in text
    assert "delivery" not in text.lower()
    assert "Page" not in text
    for banned in ("GST", "GSTIN", "HSN", "CGST", "SGST", "IGST", "%", "INTERNAL-ONLY-MARKER"):
        assert banned not in text, banned
    no_images(pdf)


@renders
def test_a4_28_two_pages() -> None:
    pdf = render_quotation(Quotation.model_validate(fixture("quotation-18-lines")))
    first, second = (flat(p) for p in pages(pdf))
    in_order(first, [f"{n:02d} SS" for n in (1, 2, 3, 4)] + ["12 SS Hardware"])
    assert "13 SS" not in first
    in_order(second, [f"{n} SS" for n in range(13, 19)])
    assert "12 SS Hardware" not in second
    for page in (first, second):
        for part in (
            "Lakshmi Enterprises",
            "ITEM DESCRIPTION",
            "office@example.test",
            "+91 90000 00000",
        ):
            assert part in page, part
    for part in ("QUOTATION TO", "Quoted by:", "Quotation No", "Customer Name"):
        assert part in first and part not in second, part
    for part in ("Sub Total", "TOTAL", "NOTE", "Terms & Conditions"):
        assert part not in first and part in second, part
    assert "₹ 1,18,695.00" in second
    assert "Page 1 of 2" in first and "Page 2 of 2" in second
    no_images(pdf)


# Rows per page for so many ordinary lines: 12 on page 1, 16 on each later page; the totals fit
# below 7 rows on page 1 and 11 on a later page. 0 is a page that holds only the totals.
LAYOUT = {
    0: [0],
    1: [1],
    7: [7],
    8: [8, 0],
    12: [12, 0],
    13: [12, 1],
    18: [12, 6],
    23: [12, 11],
    24: [12, 12, 0],
    28: [12, 16, 0],
    29: [12, 16, 1],
    39: [12, 16, 11],
    40: [12, 16, 12, 0],
    45: [12, 16, 16, 1],
}


def rows_on(pages_text: list[str]) -> list[int]:
    return [len(re.findall(r"(?<![\d.,])\d\d (?:SS|WMWM)", page)) for page in pages_text]


@pytest.mark.parametrize(("count", "rows"), LAYOUT.items())
def test_a4_29_rows_per_page(count: int, rows: list[int]) -> None:
    assert (render.ROWS_ON_PAGE_1, render.ROWS_ON_LATER_PAGES) == (12, 16)
    found = render.paginate([1] * count, 7, 11)
    assert [len(page) for page in found] == rows
    assert [i for page in found for i in page] == list(range(count))
    if count:
        q = with_lines(count)
        assert (render.closing_rows(q, 0), render.closing_rows(q, 1)) == (7, 11)


def test_a4_29_long_text_takes_more_rows() -> None:
    q = with_lines(2, description="x" * 150)
    assert [row_slots(item) for item in q.items] == [3, 1]
    q.notes = "y" * 500
    assert render.closing_rows(q, 0) < 7 and render.closing_rows(q, 1) < 11


@renders
@pytest.mark.parametrize("count", [n for n in LAYOUT if n])
def test_a4_29_the_pdf_has_exactly_those_rows(count: int) -> None:
    q = with_lines(count)
    found = [flat(p) for p in pages(render_quotation(q))]
    assert rows_on(found) == LAYOUT[count]
    for part in ("Sub Total", "TOTAL", "NOTE", "Terms & Conditions"):
        assert part in found[-1] and all(part not in p for p in found[:-1]), part
    for number, page in enumerate(found, 1):
        assert (f"Page {number} of {len(found)}" in page) is (len(found) > 1)
        assert ("QUOTATION TO" in page) is (number == 1)
        assert "Lakshmi Enterprises" in page and "office@example.test" in page
        assert ("ITEM DESCRIPTION" in page) is bool(LAYOUT[count][number - 1])
    within_the_page(q)


@renders
@pytest.mark.parametrize("rows", [15, 16, 17, 18])
def test_a4_29_the_owner_may_tune_the_later_rows(
    monkeypatch: pytest.MonkeyPatch, rows: int
) -> None:
    monkeypatch.setattr(render, "ROWS_ON_LATER_PAGES", rows)
    q = with_lines(12 + rows + 1)
    assert rows_on([flat(p) for p in pages(render_quotation(q))]) == [12, rows, 1]
    within_the_page(q)


@renders
@pytest.mark.parametrize("count", [7, 23])
@pytest.mark.parametrize("notes", [None, "word " * 99])
def test_a4_29_the_totals_fit_where_they_are_put(count: int, notes: str | None) -> None:
    q = with_lines(count)
    q.discount_paise, q.round_off_paise, q.notes = 50000, -25, notes
    assert len(pages(render_quotation(q))) == len(plan(q))
    within_the_page(q)


@renders
def test_a4_29_a_tall_row_is_not_split() -> None:
    words = " ".join(["Decorative railing pillar with a long description"] * 6)
    q = with_lines(16, at=12, description=f"BEGINMARK {words} THEEND")
    found = [flat(p) for p in pages(render_quotation(q))]
    assert len(found) == len(plan(q))
    both = [n for n, page in enumerate(found) if "BEGINMARK" in page or "THEEND" in page]
    assert both == [1], both
    assert "BEGINMARK" in found[1] and "THEEND" in found[1]
    within_the_page(q)


@renders
def test_a4_59_large_numbers_are_not_broken() -> None:
    data = fixture("quotation-6-lines")
    big = [(10_000_000, 100_000_000), (99_999_999_900, 10**12), (10**12, 10**12)]
    for item, (rate, amount) in zip(data["items"][3:], big, strict=True):
        item["rate_paise"], item["amount_paise"] = rate, amount
    data["items"][0]["estimated_grams"] = 1_250_500
    data["items"][1]["estimated_grams"] = 999_999_999
    data["items"][2].update(unit="length", pricing_basis="per_unit", quantity="123456789")
    words = pages(render_quotation(Quotation.model_validate(data)))[0].split()
    for text in (
        "1,00,000.00",
        "10,00,000.00",
        "99,99,99,999.00",
        "10,00,00,00,000.00",
        "1250.500",
        "999999.999",
        "lengths",
        "123456789",
    ):
        assert text in words, text


@renders
def test_a4_60_a_long_name_and_town_are_printed_in_full() -> None:
    q = with_lines(13)
    name = ("SRI VENKATESHWARA ENGINEERING AND FABRICATION WORKS " * 3)[:112] + " MYSURU"
    town = "CHAMARAJANAGARA TALUK HEADQUARTERS " * 2 + "NANJANGUD"
    assert (len(name), len(town)) == (119, 79)
    q.customer.name, q.customer.town = name, town
    first, second = (flat(p) for p in pages(render_quotation(q)))
    for word in (name + " " + town).split():
        assert word in first and word not in second, word
    # clipped text is still in the PDF, so also check that every line stays inside its block
    boxes = list(_walk(laid_out(q)[0]))
    block = next(b for b in boxes if _has_class(b, "customer"))
    assert any(type(b).__name__ == "TextBox" for b in _walk(block))
    right, bottom = block.position_x + block.width, block.position_y + block.height
    for box in _walk(block):
        if type(box).__name__ == "TextBox":
            assert box.position_x + box.width <= right + 0.5, box.text
            assert box.position_y + box.height <= bottom + 0.5, box.text


@renders
@pytest.mark.parametrize(
    "change",
    [{"size_label": "1 in OD x 1.2 mm round, polished " * 5}, {"description": "WMWM " * 30}],
)
def test_a4_61_tall_rows_follow_the_plan(change: dict[str, str]) -> None:
    data = with_lines(19).model_dump(mode="json")
    for item in data["items"]:
        item.update(change)
    q = Quotation.model_validate(data)
    assert min(row_slots(item) for item in q.items) > 1
    planned = plan(q)
    found = [flat(p) for p in pages(render_quotation(q))]
    assert rows_on(found) == [len(rows) for rows in planned]
    within_the_page(q)


@renders
def test_a4_35_forty_lines_under_two_seconds() -> None:
    q = with_lines(40)
    render_quotation(q)  # the first call loads the fonts and the template
    # The median of five: a single timing swings between 1 and 3 s when the machine is busy.
    times = []
    for _ in range(5):
        start = time.perf_counter()
        pdf = render_quotation(q)
        times.append(time.perf_counter() - start)
    assert sorted(times)[2] < 2, times
    no_images(pdf)


@renders
async def test_a4_32_34_the_pdf_matches_the_stored_quotation(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    items = [pipe(), line(quantity="1", rate_paise=6195125)]
    q, sent = await reach(c, "confirmed", items=items, discount_paise=50000, round_off=True)
    resp = await c.get(f"/api/quotations/{q['id']}/pdf")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    name = q["number"].replace("/", "-")
    assert resp.headers["content-disposition"] == f'attachment; filename="Quotation-{name}.pdf"'
    text = flat(pages(resp.content)[0])
    in_order(
        text,
        [
            "kg 182.500 245.00 44,712.50",
            "61,951.25",
            "Sub Total",
            f"₹ {inr(q['subtotal_paise'])}",
            "Discount",
            "₹ 500.00",
            "Round off",
            f"₹ {inr(q['round_off_paise'])}",
            "TOTAL",
            f"₹ {inr(q['total_paise'])}",
            "Estimate",
        ],
    )
    assert "lengths" not in text and " 10 245.00" not in text
    events = (await c.get(f"/api/quotations/{q['id']}/events")).json()
    assert events[-1]["type"] == "pdf_generated"

    plain, _ = await reach(c, "confirmed", items=[pipe(estimated_grams=180250)])
    text = flat(pages((await c.get(f"/api/quotations/{plain['id']}/pdf")).content)[0])
    assert "kg 180.250 245.00 44,161.25" in text
    assert "Discount" not in text and "Round off" not in text


async def test_a4_33_draft_has_no_pdf(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await make(c)
    error(await c.get(f"/api/quotations/{q['id']}/pdf"), 409, "pdf_not_available")


@renders
async def test_a4_33_the_accountant_may_download(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    q, _ = await reach(c, "confirmed")
    reader = await signed_in("accountant@example.test", "accountant")
    resp = await reader.get(f"/api/quotations/{q['id']}/pdf")
    assert resp.status_code == 200, resp.text
    no_images(resp.content)


async def test_a4_58_no_pdf_when_not_confirmed(
    api: Api, signed_in: SignedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "quotation_edit_lock", False)
    c = await signed_in("sales@example.test")
    error(await c.get(f"/api/quotations/{uuid.uuid4()}/pdf"), 404, "not_found")
    cancelled, _ = await reach(c, "confirmed")
    assert (await act(c, cancelled, "cancel")).status_code == 200
    error(await c.get(f"/api/quotations/{cancelled['id']}/pdf"), 409, "pdf_not_available")
    q, sent = await reach(c, "confirmed", **{"items": body()["items"]})
    assert (await put(c, again(q, sent, notes="x"), q["id"])).status_code == 200
    error(await c.get(f"/api/quotations/{q['id']}/pdf"), 409, "pdf_not_available")
