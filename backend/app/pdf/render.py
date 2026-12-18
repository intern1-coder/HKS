"""Quotation PDF (docs/pdf/quotation/README.md): Jinja2 HTML rendered by WeasyPrint (ADR 0007).

Every number printed comes from the stored quotation; nothing is calculated here but formatting.
WeasyPrint needs Pango, which the API image installs; it is imported only when a PDF is made, so
the rest of the API runs without it.
"""

from collections.abc import Sequence
from decimal import Decimal
from functools import lru_cache
from math import ceil

from fontTools.ttLib import TTFont
from jinja2 import Environment, FileSystemLoader, Template

from app.domain.bill import amount_in_words
from app.domain.quotation import IST
from app.pdf.company import COMPANY, Company
from app.pdf.layout import PDF_DIR, ROWS_ON_LATER_PAGES, ROWS_ON_PAGE_1, logo_uri
from app.schemas.bills import BillLine
from app.schemas.quotations import Line, Quotation

FOOT_MM = Decimal("304.8")
UNIT_LABELS = {"sheet": "sheets", "length": "lengths", "sqft": "sq ft", "rft": "ft"}
# Rows are counted, not left to the layout (owner's rule); the counts are in layout.py.
# Heights in mm, as on the reference PDFs: where the footer begins; where the table starts (every
# page has the header and customer block above it); the table header; a row on one page (it
# may shrink to ROW_MM so that seven rows fit) and elsewhere; the totals, note and terms of each
# layout; a further line of the quotation's own note.
FOOTER_MM, TABLE_TOP_MM, HEAD_MM = 247, 87.5, 10.2
ONE_PAGE_ROW_MM, ROW_MM = 12.7, 12.0
# (11 mm over the references for the amount in words; "Thank You!" shares the terms' band, D61)
CLOSING_ONE_MM, CLOSING_MANY_MM, NOTE_LINE_MM = 75, 82, 4.0
# The note under the closing when a line is pending approval (D62).
STAR_NOTE_MM = 5.0
STAR = "\u2605"
STAR_NOTE = (
    "\u2605 = item catalogue mein approved nahi; owner verified item list ke liye bina star."
)
# The room for rows on one page.
BODY_MM = FOOTER_MM - TABLE_TOP_MM - HEAD_MM
# The rule under a row, on top of its height.
RULE_MM = 0.1
# Characters that fit on one line of the quotation's own note.
NOTE_CHARS = 55
# Width of the two text columns, and the largest sizes of their text.
DESCRIPTION_MM, SIZE_MM = 43, 35.2
BIG_PT, SMALL_PT, LINE_HEIGHT, MM_PER_PT = 7.7, 7, 1.35, 25.4 / 72


def inr(paise: int) -> str:
    """Indian digit grouping with 2 decimals, no symbol: 6376500 -> "63,765.00"."""
    sign, paise = ("-" if paise < 0 else ""), abs(paise)
    rupees, rest = divmod(paise, 100)
    head, tail = divmod(rupees, 1000)
    text = str(tail)
    if head:
        groups: list[str] = []
        while head:
            head, pair = divmod(head, 100)
            groups.append(f"{pair:02d}" if head else str(pair))
        text = ",".join(reversed(groups)) + f",{tail:03d}"
    return f"{sign}{text}.{rest:02d}"


def kg_text(grams: int) -> str:
    """25000 -> "25", 180250 -> "180.250"."""
    return str(grams // 1000) if grams % 1000 == 0 else f"{grams // 1000}.{grams % 1000:03d}"


def _sheet(width_mm: int, length_mm: int) -> str:
    feet = [Decimal(v) / FOOT_MM for v in (length_mm, width_mm)]
    if all(abs(f - round(f)) < Decimal("0.01") for f in feet):
        return f"{round(feet[0])} x {round(feet[1])} ft"
    return f"{width_mm} x {length_mm} mm"


def size_text(line: Line | BillLine) -> str:
    parts: list[str] = []
    if line.size_label:
        parts.append(line.size_label)
    else:
        if line.sheet_width_mm and line.sheet_length_mm:
            parts.append(_sheet(line.sheet_width_mm, line.sheet_length_mm))
        if line.thickness_mm:
            parts.append(f"{line.thickness_mm} mm")
    if line.length_option:
        length = line.length_option.replace("ft", " ft")
        joined = " ".join(parts).replace(" ", "").lower()
        if line.length_option not in joined:
            parts.append(length)
    return " / ".join(parts)


def row(line: Line) -> dict[str, str]:
    """Per-kg lines show the estimated kg only, never a count of lengths (D37)."""
    if line.pricing_basis == "per_kg":
        unit = "kg"
        quantity = kg_text(line.estimated_grams) if line.estimated_grams is not None else "-"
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


@lru_cache
def _advances() -> dict[int, float]:
    """Width of every character of the bundled body font, in em."""
    font = TTFont(PDF_DIR / "fonts" / "Carlito-Regular.ttf")
    units, metrics = font["head"].unitsPerEm, font["hmtx"]
    return {code: metrics[glyph][0] / units for code, glyph in font.getBestCmap().items()}


def line_count(text: str, size_pt: float, width_mm: float) -> int:
    """Lines the text takes in a column: whole words, and a word wider than a line is broken."""
    widths = _advances()
    room = (width_mm - 1) / (size_pt * MM_PER_PT)  # 1 mm to spare, in em
    lines, used = 1, 0.0
    for word in text.split():
        width = sum(widths.get(ord(c), 1.0) for c in word)
        space = widths[ord(" ")] if used else 0.0
        if used + space + width <= room:
            used += space + width
            continue
        if used:
            lines, used = lines + 1, 0.0
        for c in word:
            step = widths.get(ord(c), 1.0)
            if used + step > room and used:
                lines, used = lines + 1, 0.0
            used += step
    return lines


def later_row_mm() -> float:
    """The height of a row on a full page 2 onwards: what lets ROWS_ON_LATER_PAGES of them fit."""
    return _shrunk_mm(BODY_MM, ROWS_ON_LATER_PAGES)


def _shrunk_mm(room_mm: float, slots: int) -> float:
    """A row of at most ROW_MM that lets `slots` rows and their rules fit in `room_mm`."""
    # 0.3 mm is the heavier rule under the last row.
    return min(ROW_MM, int(((room_mm - 0.3) / slots - RULE_MM) * 10) / 10)


def row_slots(line: Line, row_mm: float | None = None) -> int:
    """How many rows of `row_mm` a line takes: 1, or more when its text is taller than a row."""
    description = line_count(line.description, BIG_PT, DESCRIPTION_MM) * BIG_PT
    if line.note:
        description += line_count(line.note, SMALL_PT, DESCRIPTION_MM) * SMALL_PT
    size = line_count(size_text(line), SMALL_PT, SIZE_MM) * SMALL_PT
    height = max(description, size) * LINE_HEIGHT * MM_PER_PT
    return max(1, ceil(height / (row_mm or later_row_mm())))


def has_pending(items: Sequence[Line | BillLine]) -> bool:
    """True when a line is an added item the owner has not approved (D62): it prints a star."""
    return any(item.item_status == "pending" for item in items)


def closing_mm(quotation: Quotation, base: float) -> float:
    """The height of the totals, note, words, terms and thanks, with the quotation's own note."""
    extra = STAR_NOTE_MM if has_pending(quotation.items) else 0.0
    if not quotation.notes:
        return base + extra
    lines = ceil(len(quotation.notes) / NOTE_CHARS)
    # Beside the totals three lines are free; under them every line pushes the terms down.
    return base + extra + NOTE_LINE_MM * (max(0, lines - 3) if base == CLOSING_ONE_MM else lines)


def one_page_row_mm(quotation: Quotation, slots: int) -> float | None:
    """The row height if everything fits on one page, else None."""
    if slots == 0:
        return ONE_PAGE_ROW_MM
    room = BODY_MM - closing_mm(quotation, CLOSING_ONE_MM)
    height = min(ONE_PAGE_ROW_MM, int(room * 10 / slots) / 10)
    return height if height >= ROW_MM else None


def closing_rows(quotation: Quotation) -> int:
    """How many rows may stand above the totals, note and terms on a later page."""
    room = BODY_MM - closing_mm(quotation, CLOSING_MANY_MM)
    return max(0, int(room // later_row_mm()))


def paginate(first: list[int], later: list[int], fits_later: int) -> list[list[int]]:
    """Line indexes per page of the multi-page layout, given the rows each line takes on page 1 and
    on a later page. Page 1 takes ROWS_ON_PAGE_1 rows and never the totals, each later page
    ROWS_ON_LATER_PAGES. The totals follow the last row of a later page when no more than
    `fits_later` rows are on it; otherwise they get a page, listed empty."""
    pages: list[list[int]] = []
    start = 0
    while not pages or start < len(first):
        slots, room = (later, ROWS_ON_LATER_PAGES) if pages else (first, ROWS_ON_PAGE_1)
        end, used = start, 0
        while end < len(slots) and (used + slots[end] <= room or end == start):
            used += slots[end]
            end += 1
        pages.append(list(range(start, end)))
        start = end
    if len(pages) == 1 or sum(later[i] for i in pages[-1]) > fits_later:
        pages.append([])
    return pages


def plan(quotation: Quotation) -> list[list[int]]:
    """One list of line indexes per page; a single list means the one-page layout."""
    first = [row_slots(line, ROW_MM) for line in quotation.items]
    if one_page_row_mm(quotation, sum(first)) is not None:
        return [list(range(len(first)))]
    later = [row_slots(line) for line in quotation.items]
    return paginate(first, later, closing_rows(quotation))


def row_heights(quotation: Quotation, pages: list[list[int]]) -> list[float]:
    """The row height of each page: that of the references, less only where the rows need it."""
    if len(pages) == 1:
        slots = sum(row_slots(line, ROW_MM) for line in quotation.items)
        return [one_page_row_mm(quotation, slots) or ROW_MM]
    heights = [ROW_MM]
    for number, page in enumerate(pages[1:], 2):
        slots = sum(row_slots(quotation.items[i]) for i in page)
        room = BODY_MM - (closing_mm(quotation, CLOSING_MANY_MM) if number == len(pages) else 0)
        heights.append(_shrunk_mm(room, slots) if slots else ROW_MM)
    return heights


@lru_cache
def _template(name: str) -> Template:
    env = Environment(loader=FileSystemLoader(PDF_DIR / "templates"), autoescape=True)
    return env.get_template(name)


def quotation_html(quotation: Quotation, company: Company = COMPANY) -> str:
    """The references have no discount, round off or estimate mark, so none is printed (D59)."""
    rows = [row(line) for line in quotation.items]
    pages = plan(quotation)
    layout = "quotation_one.html" if len(pages) == 1 else "quotation_many.html"
    return _template(layout).render(
        company=company,
        logo=logo_uri(),
        q=quotation,
        date=quotation.quoted_at.astimezone(IST).strftime("%d %B %Y"),
        pages=[[rows[i] for i in page] for page in pages],
        row_mm=row_heights(quotation, pages),
        money={
            "subtotal": inr(quotation.subtotal_paise),
            "total": inr(quotation.total_paise),
        },
        total_words=amount_in_words(quotation.total_paise),
        star_note=STAR_NOTE if has_pending(quotation.items) else "",
    )


def render_quotation(quotation: Quotation, company: Company = COMPANY) -> bytes:
    from weasyprint import HTML

    base = str(PDF_DIR / "templates") + "/"
    pdf: bytes = HTML(string=quotation_html(quotation, company), base_url=base).write_pdf()
    return pdf
