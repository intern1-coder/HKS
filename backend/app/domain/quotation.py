"""Quotation rules (docs/BUSINESS_RULES.md sections 1 to 3, 6 and 8): money, weights, totals,
document numbers, phones and statuses. Pure functions; integers for paise and grams, Decimal for
quantities, never float. The golden cases in tests/fixtures/rules are checked against these.
"""

import re
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

# India has no daylight saving, so a fixed offset is exact and needs no timezone database.
IST = timezone(timedelta(hours=5, minutes=30))
KEEP_DAYS = 15
MAX_PAISE = 10**12
WHOLE_UNITS = ("pcs", "sheet", "length")
TWO_DECIMAL_UNITS = ("sqft", "rft", "job")
# status: the statuses it may be moved to by confirm, approve and cancel (BUSINESS_RULES section 3)
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("confirmed", "cancelled"),
    "confirmed": ("approved", "cancelled"),
    "approved": ("cancelled",),
    "billed": (),
    "cancelled": (),
}


def half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def parse_kg_gm(text: str) -> int:
    """kg.gm text to whole grams: "12.3" is 12300. More than 3 decimals or negative is refused."""
    if text.startswith("-"):
        raise ValueError("negative")
    if re.fullmatch(r"\d+(\.\d+)?", text) is None:
        raise ValueError("not_a_number")
    if len(text.partition(".")[2]) > 3:
        raise ValueError("too_many_decimals")
    return int(Decimal(text) * 1000)


def quantity_problem(unit: str, quantity: str) -> str | None:
    """Why this quantity (a plain decimal string) does not fit the unit, or None."""
    value = Decimal(quantity)
    decimals = len(quantity.partition(".")[2])
    if unit in WHOLE_UNITS and (decimals or value < 1):
        return f"{unit} needs a whole number of at least 1"
    if value <= 0:
        return "must be above zero"
    if unit in TWO_DECIMAL_UNITS and decimals > 2:
        return f"{unit} takes at most 2 decimals"
    return None


def line_amount(
    pricing_basis: str, quantity: Decimal, rate_paise: int, weight_grams: int | None
) -> int:
    """Half up to the paisa, once per line. A per-kg line with no weight is 0 until weighed."""
    if pricing_basis == "per_unit":
        return half_up(quantity * rate_paise)
    return half_up(Decimal(weight_grams or 0) * rate_paise / 1000)


def totals(amounts: list[int], discount_paise: int, round_off: bool) -> tuple[int, int, int]:
    """(subtotal, round_off_paise, total). Round off goes to the nearest rupee, 50 paise up."""
    subtotal = sum(amounts)
    base = subtotal - discount_paise
    off = 0
    if round_off:
        rest = base % 100
        off = -rest if rest < 50 else 100 - rest
    return subtotal, off, base + off


def number_year(allocated_at: datetime) -> int:
    return allocated_at.astimezone(IST).year


def document_number(series: str, year: int, sequence: int) -> str:
    """Quotations restart every calendar year. Bills are one series that never resets (D13)."""
    if series == "bill":
        return f"LE/B/{sequence:04d}"
    return f"LE/QTN/{year}/{sequence:03d}"


def normalise_phone(text: str) -> str:
    """An Indian mobile as +91XXXXXXXXXX. Spaces and hyphens are ignored; 0, 91 or +91 may lead."""
    compact = re.sub(r"[ \-]", "", text.strip())
    found = re.fullmatch(r"(?:\+91|91|0)?([6-9][0-9]{9})", compact)
    if found is None:
        raise ValueError("needs a 10-digit Indian mobile number")
    return "+91" + found.group(1)


def expires_in_days(
    status: str, quoted_at: datetime, now: datetime, keep_days: int = KEEP_DAYS
) -> int | None:
    """Whole days left before the auto-delete (15 by default, D60).

    None for statuses that are never deleted.
    """
    if status in ("approved", "billed"):
        return None
    left = quoted_at + timedelta(days=keep_days) - now
    return max(0, -(-left // timedelta(days=1)))


def is_expired(status: str, quoted_at: datetime, now: datetime, keep_days: int = KEEP_DAYS) -> bool:
    """True once the keep days (15 by default) have passed and the nightly purge may delete it."""
    return status not in ("approved", "billed") and quoted_at + timedelta(days=keep_days) < now
