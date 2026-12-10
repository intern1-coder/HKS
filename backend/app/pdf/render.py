"""Quotation PDF (docs/pdf/quotation/README.md): Jinja2 HTML rendered by WeasyPrint (ADR 0007).

Every number printed comes from the stored quotation; nothing is calculated here but formatting.
WeasyPrint needs Pango, which the API image installs; it is imported only when a PDF is made, so
the rest of the API runs without it.
"""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, Template

from app.domain.quotation import IST
from app.pdf.company import COMPANY
from app.schemas.quotations import Line, Quotation

PDF_DIR = Path(__file__).parent
FOOT_MM = Decimal("304.8")
UNIT_LABELS = {"sheet": "sheets", "length": "lengths", "sqft": "sq ft"}
LINES_ON_ONE_PAGE = 7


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
def _template() -> Template:
    env = Environment(loader=FileSystemLoader(PDF_DIR / "templates"), autoescape=True)
    return env.get_template("quotation.html")


def quotation_html(quotation: Quotation, *, numbered: bool = False) -> str:
    discount = quotation.discount_paise
    return _template().render(
        company=COMPANY,
        q=quotation,
        date=quotation.quoted_at.astimezone(IST).strftime("%d %B %Y"),
        rows=[row(line) for line in quotation.items],
        subtotal=inr(quotation.subtotal_paise),
        discount=inr(discount) if discount else None,
        round_off=inr(quotation.round_off_paise) if quotation.round_off_paise else None,
        total=inr(quotation.total_paise),
        numbered=numbered,
    )


def render_quotation(quotation: Quotation) -> bytes:
    """ "Page x of y" is printed only on multi-page PDFs (D42). The page count is known only
    after layout, so guess it from the number of lines and lay out again if the guess was wrong."""
    from weasyprint import HTML

    base = str(PDF_DIR / "templates") + "/"

    def lay_out(numbered: bool) -> Any:
        html = quotation_html(quotation, numbered=numbered)
        return HTML(string=html, base_url=base).render()

    numbered = len(quotation.items) > LINES_ON_ONE_PAGE
    document = lay_out(numbered)
    if (len(document.pages) > 1) != numbered:
        document = lay_out(not numbered)
    pdf: bytes = document.write_pdf()
    return pdf
