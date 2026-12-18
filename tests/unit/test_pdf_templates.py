"""PDF templates (D61): rows per page, "Page X of N", last-page parts and the logo slot.

The page split and the HTML need no Pango, so they run everywhere. The PDF files are made only
where WeasyPrint's system libraries exist (the API image) or when REQUIRE_PDF is set.
"""

import base64
import io
import json
import os
import re
import uuid
from pathlib import Path

import pytest
from pypdf import PdfReader

from app.pdf import bill, layout, render
from app.schemas.bills import BillSnapshot
from app.schemas.quotations import Quotation

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pdf"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)


def _can_render() -> bool:
    try:
        import weasyprint  # noqa: F401
    except OSError:
        return False
    return True


renders = pytest.mark.skipif(
    not _can_render() and not os.environ.get("REQUIRE_PDF"),
    reason="WeasyPrint's system libraries (Pango) are not installed here",
)


def quotation(count: int) -> Quotation:
    data = json.loads((FIXTURES / "quotation-6-lines.json").read_text("utf-8"))
    base = data["items"][3]
    data["items"] = [{**base, "id": str(uuid.uuid4()), "position": n} for n in range(1, count + 1)]
    return Quotation.model_validate(data)


def a_bill(count: int) -> BillSnapshot:
    data = json.loads((FIXTURES / "bill-6-lines.json").read_text("utf-8"))
    base = data["items"]
    data["items"] = [
        {**base[i % len(base)], "id": str(uuid.uuid4()), "position": i + 1} for i in range(count)
    ]
    total = sum(i["amount_paise"] for i in data["items"])
    data.update(subtotal_paise=total, total_paise=total)
    return BillSnapshot.model_validate(data)


def sections(html: str) -> list[str]:
    """The HTML of each page: every page is one `<section class="page">`."""
    return re.findall(r'<section class="page.*?</section>', html, flags=re.S)


# ---- A4: the constants ---------------------------------------------------------------------


def test_pdf_01_the_row_counts_are_constants_in_one_place() -> None:
    assert layout.ROWS_ON_PAGE_1 == 12
    low, high = layout.LATER_PAGES_RANGE
    assert (low, high) == (16, 18)
    assert low <= layout.ROWS_ON_LATER_PAGES <= high
    # Both PDFs read the same numbers.
    assert render.ROWS_ON_PAGE_1 is layout.ROWS_ON_PAGE_1 or render.ROWS_ON_PAGE_1 == 12
    assert bill.ROWS_ON_PAGE_1 == render.ROWS_ON_PAGE_1
    assert bill.ROWS_ON_LATER_PAGES == render.ROWS_ON_LATER_PAGES


# ---- the page split --------------------------------------------------------------------------


def check_split(pages: list[list[int]], count: int, later: int) -> None:
    flat = [i for page in pages for i in page]
    assert flat == list(range(count)), "every line once, in order"
    if len(pages) > 1:
        assert len(pages[0]) == (12 if count >= 12 else count) or count <= 12
        assert all(len(page) <= later for page in pages[1:])
    if count > 12:
        assert len(pages[0]) == 12, "page 1 holds exactly 12 when the PDF has more pages"


@pytest.mark.parametrize("later", [16, 17, 18])
@pytest.mark.parametrize("count", [13, 20, 28, 29, 30, 31, 34, 40, 46, 60])
def test_pdf_02_quotation_page_split(
    count: int, later: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(render, "ROWS_ON_LATER_PAGES", later)
    pages = render.plan(quotation(count))
    check_split(pages, count, later)
    assert len(pages[0]) == 12


@pytest.mark.parametrize("later", [16, 17, 18])
@pytest.mark.parametrize("count", [13, 20, 28, 29, 30, 31, 34, 40, 46, 60])
def test_pdf_03_bill_page_split(count: int, later: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bill, "ROWS_ON_LATER_PAGES", later)
    pages = bill.plan(a_bill(count))
    check_split(pages, count, later)
    assert len(pages[0]) == 12


@pytest.mark.parametrize("count", [1, 6, 12])
def test_pdf_04_up_to_twelve_lines_can_stay_on_one_page(count: int) -> None:
    """Few lines are one page; the bill never puts more than 12 on its single page."""
    assert len(bill.plan(a_bill(count))) == 1
    assert max(len(page) for page in bill.plan(a_bill(13))) <= 12


# ---- "Page X of N" ----------------------------------------------------------------------------


@pytest.mark.parametrize("count", [1, 6, 13, 30, 46])
def test_pdf_05_every_quotation_page_says_page_x_of_n(count: int) -> None:
    found = sections(render.quotation_html(quotation(count)))
    assert found
    for number, page in enumerate(found, 1):
        assert f"Page {number} of {len(found)}" in page
        assert page.count("Page ") == 1


@pytest.mark.parametrize("count", [1, 6, 13, 30, 46])
def test_pdf_06_every_bill_page_says_page_x_of_n(count: int) -> None:
    found = sections(bill.bill_html(a_bill(count)))
    assert found
    for number, page in enumerate(found, 1):
        assert f"Page {number} of {len(found)}" in page
        assert page.count("Page ") == 1


# ---- the last page only ---------------------------------------------------------------------


@pytest.mark.parametrize("count", [1, 6, 13, 30, 46])
def test_pdf_07_quotation_totals_and_terms_are_on_the_last_page_only(count: int) -> None:
    found = sections(render.quotation_html(quotation(count)))
    for number, page in enumerate(found, 1):
        last = number == len(found)
        for part in (
            "Terms &amp; Conditions",
            'class="totals"',
            "Pipe and rod amounts",
            "Amount in words",
            "Thank You!",
        ):
            assert (part in page) is last, (count, number, part)


@pytest.mark.parametrize("count", [1, 6, 13, 30, 46])
def test_pdf_08_bill_words_and_thank_you_are_on_the_last_page_only(count: int) -> None:
    found = sections(bill.bill_html(a_bill(count)))
    for number, page in enumerate(found, 1):
        last = number == len(found)
        for part in ("Thank You!", "Rupees", "Subtotal"):
            assert (part in page) is last, (count, number, part)
        # The contact row is on every page (D45).
        assert "Halladakeri" in page


# ---- the logo slot ------------------------------------------------------------------------


def test_pdf_09_without_a_logo_file_the_bill_keeps_its_monogram(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(layout, "LOGO_FILE", None)
    assert layout.logo_uri() is None
    assert "logo-image" not in render.quotation_html(quotation(3))
    html = bill.bill_html(a_bill(3))
    assert "logo-image" not in html and "logo-letters" in html


def test_pdf_10_a_logo_file_is_printed_in_its_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    logo = tmp_path / "logo.png"
    logo.write_bytes(PNG)
    monkeypatch.setattr(layout, "LOGO_FILE", logo)
    assert (layout.logo_uri() or "").startswith("data:image/png;base64,")
    for html in (render.quotation_html(quotation(3)), bill.bill_html(a_bill(3))):
        assert html.count('class="logo-image"') == 1
    assert "logo-letters" not in bill.bill_html(a_bill(3))
    assert html.count("data:image/png") == 1


def test_pdf_14_the_owners_logo_is_the_default_and_both_pdfs_print_it() -> None:
    assert layout.LOGO_FILE is not None and layout.LOGO_FILE.is_file()
    assert (layout.logo_uri() or "").startswith("data:image/png;base64,")
    for html in (render.quotation_html(quotation(3)), bill.bill_html(a_bill(3))):
        assert html.count('class="logo-image"') == 1


def test_pdf_15_the_bill_is_labelled_bill_never_invoice() -> None:
    html = bill.bill_html(a_bill(3))
    for part in ("BILL", "Bill No.", "Bill Date", "<title>Bill "):
        assert part in html, part
    assert "nvoice" not in html and "INVOICE" not in html


STAR = "\u2605"
NOTE = "item catalogue mein approved nahi; owner verified item list ke liye bina star."


@pytest.mark.parametrize("count", [6, 13, 30])
def test_pdf_16_a_pending_quotation_line_has_a_star_and_the_page_has_the_note(count: int) -> None:
    q = quotation(count)
    plain = render.quotation_html(q)
    assert STAR not in plain and NOTE not in plain
    q.items[1].item_status = "pending"
    found = sections(render.quotation_html(q))
    assert sum(page.count(f" {STAR}</td>") + page.count(f" {STAR}<") for page in found) >= 1
    assert sum(NOTE in page for page in found) == 1 and NOTE in found[-1]
    assert sum(STAR in page for page in found) >= 2  # the line and the note


@pytest.mark.parametrize("count", [6, 13, 30])
def test_pdf_17_a_pending_bill_line_has_a_star_and_the_page_has_the_note(count: int) -> None:
    snap = a_bill(count)
    plain = bill.bill_html(snap)
    assert STAR not in plain and NOTE not in plain
    snap.items[1].item_status = "pending"
    found = sections(bill.bill_html(snap))
    assert sum(NOTE in page for page in found) == 1 and NOTE in found[-1]
    assert STAR in found[0]


def test_pdf_18_only_the_pending_line_gets_a_star() -> None:
    q = quotation(4)
    q.items[2].item_status = "pending"
    rows = render.quotation_html(q)
    assert rows.count("SS Fitting - Elbow \u2605") == 1
    assert [render.row(line)["description"].endswith(STAR) for line in q.items] == [
        False,
        False,
        True,
        False,
    ]


# ---- PDF files (Pango) ------------------------------------------------------------------------


def text_pages(pdf: bytes) -> list[str]:
    return [" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(pdf)).pages]


@renders
@pytest.mark.parametrize("count", [6, 13, 30])
def test_pdf_11_the_quotation_pdf_is_made_with_page_x_of_n(count: int) -> None:
    q = quotation(count)
    found = text_pages(render.render_quotation(q))
    assert len(found) == len(sections(render.quotation_html(q)))
    for number, page in enumerate(found, 1):
        assert f"Page {number} of {len(found)}" in page
    assert (
        "Terms & Conditions" in found[-1]
        and "Terms & Conditions" not in found[0]
        or (len(found) == 1)
    )


@renders
@pytest.mark.parametrize("count", [6, 13, 30])
def test_pdf_12_the_bill_pdf_is_made_with_page_x_of_n(count: int) -> None:
    snap = a_bill(count)
    found = text_pages(bill.render_bill(snap))
    assert len(found) == len(sections(bill.bill_html(snap)))
    for number, page in enumerate(found, 1):
        assert f"Page {number} of {len(found)}" in page
    assert "Thank You!" in found[-1]
    assert all("Thank You!" not in page for page in found[:-1])


@renders
def test_pdf_13_both_pdfs_are_made_with_a_logo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    logo = tmp_path / "logo.png"
    logo.write_bytes(PNG)
    monkeypatch.setattr(layout, "LOGO_FILE", logo)
    assert render.render_quotation(quotation(13)).startswith(b"%PDF")
    assert bill.render_bill(a_bill(13)).startswith(b"%PDF")
