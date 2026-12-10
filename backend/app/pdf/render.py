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
# Rows are counted, not left to the layout: every page holds ROWS_PER_PAGE rows, and the page that
# also carries the totals, note and terms holds fewer.
ROWS_PER_PAGE = 12
# Heights in mm of the table area, one row, the table header and the closing block.
TABLE_AREA_MM, ROW_MM, HEAD_MM, CLOSING_MM, NOTE_LINE_MM = 159, 12, 10, 63, 4.3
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


def row_slots(line: Line) -> int:
    """How many of the page's rows a line takes: 1, or more when its text is taller than a row."""
    description = line_count(line.description, BIG_PT, DESCRIPTION_MM) * BIG_PT
    if line.note:
        description += line_count(line.note, SMALL_PT, DESCRIPTION_MM) * SMALL_PT
    size = line_count(size_text(line), SMALL_PT, SIZE_MM) * SMALL_PT
    height = max(description, size) * LINE_HEIGHT * MM_PER_PT
    return max(1, ceil(height / ROW_MM))


def closing_rows(quotation: Quotation) -> int:
    """How many rows fit on the page that also carries the totals, note and terms: 7, less when
    the quotation's own note is long."""
    extra = 0.0
    if quotation.notes:
        # Up to 3 lines fit beside the totals; the rest push the block down.
        extra = max(0, ceil(len(quotation.notes) / NOTE_CHARS) - 3) * NOTE_LINE_MM
    return max(0, int((TABLE_AREA_MM - HEAD_MM - CLOSING_MM - extra) // ROW_MM))


def paginate(slots: list[int], with_closing: int) -> list[list[int]]:
    """Line indexes per page. A page holds ROWS_PER_PAGE rows. The last page holds the totals and at
    most `with_closing` rows; when what is left fits a page but not together with the totals, that
    page takes `with_closing` rows and the rest go on with the totals."""
    pages: list[list[int]] = []
    start = 0
    while sum(slots[start:]) > with_closing:
        room = ROWS_PER_PAGE if sum(slots[start:]) > ROWS_PER_PAGE else with_closing
        end, used = start, 0
        while end < len(slots) and (used + slots[end] <= room or end == start):
            used += slots[end]
            end += 1
        pages.append(list(range(start, end)))
        start = end
        if start == len(slots):
            break
    pages.append(list(range(start, len(slots))))
    return pages


@lru_cache
def _template() -> Template:
    env = Environment(loader=FileSystemLoader(PDF_DIR / "templates"), autoescape=True)
    return env.get_template("quotation.html")


def quotation_html(quotation: Quotation) -> str:
    discount = quotation.discount_paise
    rows = [row(line) for line in quotation.items]
    pages = paginate([row_slots(line) for line in quotation.items], closing_rows(quotation))
    return _template().render(
        company=COMPANY,
        q=quotation,
        date=quotation.quoted_at.astimezone(IST).strftime("%d %B %Y"),
        pages=[[rows[i] for i in page] for page in pages],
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
