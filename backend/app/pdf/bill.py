"""Bill PDF (docs/pdf/bill/README.md): Jinja2 HTML rendered by WeasyPrint (ADR 0007).

Made only from the snapshot frozen at issue. The pages are planned here and every page is one block
with its parts placed on it, as on the quotation (L-015).

Two layouts, as the owner's two templates: a bill that fits one page takes the one-page template
(contact list and "Thank You!" side by side at the foot). A longer one takes the two-page template
on every page, with a contact row at the foot, "Page x of y", and the totals and "Thank You!" on the
last page only.
"""

from functools import lru_cache

from jinja2 import Environment, FileSystemLoader, Template

from app.domain.bill import amount_in_words
from app.domain.quotation import IST
from app.pdf.layout import PDF_DIR, ROWS_ON_LATER_PAGES, ROWS_ON_PAGE_1, logo_uri
from app.pdf.render import (
    LINE_HEIGHT,
    MM_PER_PT,
    STAR,
    STAR_NOTE,
    STAR_NOTE_MM,
    UNIT_LABELS,
    has_pending,
    inr,
    kg_text,
    line_count,
    size_text,
)
from app.schemas.bills import BillLine, BillSnapshot

# Heights in mm, as on the owner's templates: where the footer rule is (higher on the one-page
# template), where the table starts and the header row of the two-page template.
FOOTER_MM, ONE_PAGE_FOOTER_MM, TABLE_TOP_MM, HEAD_MM = 246.0, 225.2, 85.0, 8.2
# Rows are counted for pagination at no less than ROW_MM.
ROW_MM = 8.0
# What follows the table: totals and amount in words, and on a longer bill "Thank You!" too (on the
# one-page template it stands in the footer). Each discount or round-off row adds to it.
CLOSING_MM, ONE_PAGE_CLOSING_MM, CLOSING_ROW_MM = 58.0, 31.0, 6.0
# Extra space above "Thank You!" when the last page has room, as on the two-page template.
ROOMY_CLOSING_MM = 16.0
# The rule under a row, on top of its height (L-018), and the padding of a cell.
RULE_MM, PAD_MM = 0.1, 0.8
BODY_MM = FOOTER_MM - 1.0 - TABLE_TOP_MM - HEAD_MM
ONE_PAGE_BODY_MM = ONE_PAGE_FOOTER_MM - 1.0 - TABLE_TOP_MM - HEAD_MM - 1.6
# Item column width; item names are in Tinos, wider than the Carlito that `line_count` measures, so
# less than the full width is assumed.
ITEM_MM, TINOS_ALLOWANCE = 52.7, 0.85
# The three row styles of the owner's templates: item name size and size-line size (pt), the gap
# between them and the row height (mm). "tall": the one-page template; "roomy": a part-filled page
# of the two-page template; "compact": a full page of rows.
STYLES = {
    "tall": (8.5, 7.2, 1.1, 12.6),
    "roomy": (7.8, 6.2, 1.8, 10.85),
    "compact": (7.0, 5.3, 0.0, 6.95),
}
Page = tuple[str, list[float]]


def line_mm(line: BillLine, style: str = "compact") -> float:
    """The height a line needs for its name, size and note in a row style."""
    name_pt, small_pt, gap, base = STYLES[style]
    height = line_count(line.description, name_pt, ITEM_MM * TINOS_ALLOWANCE) * name_pt
    for text in (size_text(line), line.note):
        if text:
            height += line_count(text, small_pt, ITEM_MM) * small_pt
    return max(base, height * LINE_HEIGHT * MM_PER_PT + gap + PAD_MM)


def closing_mm(snap: BillSnapshot, base: float = CLOSING_MM) -> float:
    extra = bool(snap.discount_paise) + bool(snap.round_off_paise)
    note = STAR_NOTE_MM if has_pending(snap.items) else 0.0
    return base + CLOSING_ROW_MM * extra + note


def _heights(snap: BillSnapshot) -> list[float]:
    return [max(ROW_MM, line_mm(line)) + RULE_MM for line in snap.items]


def _fits_one_page(snap: BillSnapshot, heights: list[float]) -> bool:
    room = ONE_PAGE_BODY_MM - closing_mm(snap, ONE_PAGE_CLOSING_MM)
    return len(heights) <= ROWS_ON_PAGE_1 and sum(heights) <= room


def plan(snap: BillSnapshot) -> list[list[int]]:
    """Line indexes per page. The last page also holds the closing, so it may be listed empty."""
    heights = _heights(snap)
    if _fits_one_page(snap, heights):
        return [list(range(len(heights)))]
    closing = closing_mm(snap)
    pages: list[list[int]] = []
    start = 0
    while True:
        left = heights[start:]
        cap = ROWS_ON_LATER_PAGES if pages else ROWS_ON_PAGE_1
        if pages and len(left) <= cap and sum(left) <= BODY_MM - closing:
            pages.append(list(range(start, len(heights))))
            return pages
        end, used = start, 0.0
        while (
            end < len(heights)
            and end - start < cap
            and (used + heights[end] <= BODY_MM or end == start)
        ):
            used += heights[end]
            end += 1
        # Everything fits here but the closing does not: take one line over with it.
        if end == len(heights) and end - start > 1:
            end -= 1
        pages.append(list(range(start, end)))
        start = end


def page_rows(snap: BillSnapshot, pages: list[list[int]]) -> list[Page]:
    """The row style and row heights of each page: the template's where they fit, else compact."""
    out: list[Page] = []
    for number, page in enumerate(pages, 1):
        if len(pages) == 1:
            style, room = "tall", ONE_PAGE_BODY_MM - closing_mm(snap, ONE_PAGE_CLOSING_MM)
        else:
            style, room = "roomy", BODY_MM
            if number == len(pages):
                room -= closing_mm(snap) + ROOMY_CLOSING_MM
        heights = [line_mm(snap.items[i], style) for i in page]
        if sum(heights) + RULE_MM * len(page) > room or (style == "roomy" and len(page) > 12):
            if style == "roomy" and number == len(pages):
                room += ROOMY_CLOSING_MM
            style = "compact"
            heights = [line_mm(snap.items[i]) for i in page]
            # Fewer lines than a full page are spread out as far as the room allows.
            if page and (len(page) <= 12 or len(pages) == 1):
                base = min(STYLES["roomy"][3], room / len(page) - RULE_MM)
                heights = [max(h, base) for h in heights]
        out.append((style, heights))
    return out


@lru_cache
def _template() -> Template:
    env = Environment(loader=FileSystemLoader(PDF_DIR / "templates"), autoescape=True)
    return env.get_template("bill.html")


def cells(line: BillLine) -> dict[str, str]:
    """Per-kg lines show the weighed kg; there is never an estimate on a bill."""
    if line.pricing_basis == "per_kg":
        unit = "kg"
        quantity = kg_text(line.actual_grams) if line.actual_grams is not None else "-"
    else:
        unit = UNIT_LABELS.get(line.unit, line.unit)
        quantity = line.quantity
    return {
        "number": f"{line.position:02d}",
        "description": line.description + (f" {STAR}" if line.item_status == "pending" else ""),
        "note": line.note or "",
        "size": size_text(line),
        "unit": unit,
        "quantity": quantity,
        "rate": inr(line.rate_paise),
        "amount": inr(line.amount_paise),
    }


def bill_html(snap: BillSnapshot, cancelled: bool = False) -> str:
    rows = [cells(line) for line in snap.items]
    pages = plan(snap)
    return _template().render(
        company=snap.company,
        logo=logo_uri(),
        bill=snap,
        date=snap.issued_at.astimezone(IST).strftime("%d %B %Y"),
        pages=[
            (style, [(rows[i], height) for i, height in zip(page, heights, strict=True)])
            for page, (style, heights) in zip(pages, page_rows(snap, pages), strict=True)
        ],
        subtotal=inr(snap.subtotal_paise),
        discount=inr(snap.discount_paise) if snap.discount_paise else "",
        round_off=inr(snap.round_off_paise) if snap.round_off_paise else "",
        total=inr(snap.total_paise),
        words=amount_in_words(snap.total_paise),
        cancelled=cancelled,
        star_note=STAR_NOTE if has_pending(snap.items) else "",
    )


def render_bill(snap: BillSnapshot, cancelled: bool = False) -> bytes:
    from weasyprint import HTML

    base = str(PDF_DIR / "templates") + "/"
    pdf: bytes = HTML(string=bill_html(snap, cancelled), base_url=base).write_pdf()
    return pdf
