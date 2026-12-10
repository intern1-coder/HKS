"""Quotation PDF (docs/pdf/quotation/README.md): Jinja2 HTML rendered by WeasyPrint (ADR 0007).

Every number printed comes from the stored quotation; nothing is calculated here but formatting.
WeasyPrint needs Pango, which the API image installs; it is imported only when a PDF is made, so
the rest of the API runs without it.
"""

from decimal import Decimal
from functools import lru_cache
from math import ceil
from pathlib import Path

from fontTools.ttLib import TTFont
from jinja2 import Environment, FileSystemLoader, Template

from app.domain.quotation import IST
from app.pdf.company import COMPANY
from app.schemas.quotations import Line, Quotation

PDF_DIR = Path(__file__).parent
FOOT_MM = Decimal("304.8")
UNIT_LABELS = {"sheet": "sheets", "length": "lengths", "sqft": "sq ft"}
# Rows are counted, not left to the layout (owner's rule).
ROWS_ON_PAGE_1 = 12
# Rows on page 2 and every later page. The owner may tune this between 15 and 18; the row height on
# those pages follows it, so that the rows still end above the footer.
ROWS_ON_LATER_PAGES = 16
# Heights in mm: the table area of page 1 and of a later page, one row (at most), the table header,
# the closing block (totals, note and terms) and a further line of the quotation's own note.
FIRST_AREA_MM, LATER_AREA_MM = 159, 206
ROW_MM, HEAD_MM, CLOSING_MM, NOTE_LINE_MM = 12.0, 10, 63, 4.3
# Characters that fit on one line of the quotation's own note.
NOTE_CHARS = 55
# Width of the two text columns, and the line heights of their 9.5 pt and 8 pt text.
DESCRIPTION_MM, SIZE_MM = 44, 35
BIG_PT, SMALL_PT, LINE_HEIGHT, MM_PER_PT = 9.5, 8, 1.35, 25.4 / 72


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


def size_text(line: Line) -> str:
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
        "description": line.description,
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
    """The height of a row on page 2 onwards: 12 mm, less when more than 16 rows are asked for."""
    return min(ROW_MM, int((LATER_AREA_MM - HEAD_MM) * 10 / ROWS_ON_LATER_PAGES) / 10)


def row_slots(line: Line) -> int:
    """How many of the page's rows a line takes: 1, or more when its text is taller than a row."""
    description = line_count(line.description, BIG_PT, DESCRIPTION_MM) * BIG_PT
    if line.note:
        description += line_count(line.note, SMALL_PT, DESCRIPTION_MM) * SMALL_PT
    size = line_count(size_text(line), SMALL_PT, SIZE_MM) * SMALL_PT
    height = max(description, size) * LINE_HEIGHT * MM_PER_PT
    return max(1, ceil(height / later_row_mm()))


def closing_rows(quotation: Quotation, page: int) -> int:
    """How many rows may stand above the totals, note and terms on page 1 (page 0) or on a later
    page. A long note of the quotation's own leaves fewer."""
    extra = 0.0
    if quotation.notes:
        # Up to 3 lines fit beside the totals; the rest push the block down.
        extra = max(0, ceil(len(quotation.notes) / NOTE_CHARS) - 3) * NOTE_LINE_MM
    area, row_mm = (FIRST_AREA_MM, ROW_MM) if page == 0 else (LATER_AREA_MM, later_row_mm())
    return max(0, int((area - HEAD_MM - CLOSING_MM - extra) // row_mm))


def paginate(slots: list[int], fits_first: int, fits_later: int) -> list[list[int]]:
    """Line indexes per page: page 1 takes ROWS_ON_PAGE_1 rows, each later page
    ROWS_ON_LATER_PAGES. The totals follow the last row when no more than `fits_first` (page 1) or
    `fits_later` rows are on that page; otherwise they get a page of their own, listed empty."""
    pages: list[list[int]] = []
    start = 0
    while not pages or start < len(slots):
        room = ROWS_ON_LATER_PAGES if pages else ROWS_ON_PAGE_1
        end, used = start, 0
        while end < len(slots) and (used + slots[end] <= room or end == start):
            used += slots[end]
            end += 1
        pages.append(list(range(start, end)))
        start = end
    fits = fits_later if len(pages) > 1 else fits_first
    if sum(slots[i] for i in pages[-1]) > fits:
        pages.append([])
    return pages


def plan(quotation: Quotation) -> list[list[int]]:
    slots = [row_slots(line) for line in quotation.items]
    return paginate(slots, closing_rows(quotation, 0), closing_rows(quotation, 1))


@lru_cache
def _template() -> Template:
    env = Environment(loader=FileSystemLoader(PDF_DIR / "templates"), autoescape=True)
    return env.get_template("quotation.html")


def quotation_html(quotation: Quotation) -> str:
    discount = quotation.discount_paise
    rows = [row(line) for line in quotation.items]
    return _template().render(
        company=COMPANY,
        q=quotation,
        date=quotation.quoted_at.astimezone(IST).strftime("%d %B %Y"),
        pages=[[rows[i] for i in page] for page in plan(quotation)],
        later_row_mm=later_row_mm(),
        subtotal=inr(quotation.subtotal_paise),
        discount=inr(discount) if discount else None,
        round_off=inr(quotation.round_off_paise) if quotation.round_off_paise else None,
        total=inr(quotation.total_paise),
    )


def render_quotation(quotation: Quotation) -> bytes:
    from weasyprint import HTML

    base = str(PDF_DIR / "templates") + "/"
    pdf: bytes = HTML(string=quotation_html(quotation), base_url=base).write_pdf()
    return pdf
