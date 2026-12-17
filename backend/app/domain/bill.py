"""Bill rules (docs/BUSINESS_RULES.md sections 2 and 5): totals of a draft and amount in words.

Bills are internal, not GST invoices: rates include all taxes and there are no tax lines (D12).
"""

from app.domain import quotation

ONES = (
    "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen "
    "Fifteen Sixteen Seventeen Eighteen Nineteen"
).split()
TENS = "_ _ Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split()


def totals(amounts: list[int], discount_paise: int, round_off: bool) -> tuple[int, int, int]:
    """(subtotal, round_off_paise, total). A draft with unweighed lines may have a discount larger
    than its subtotal; the total is then 0, never negative. Issue refuses such a discount."""
    subtotal = sum(amounts)
    _, off, total = quotation.totals(amounts, min(discount_paise, subtotal), round_off)
    return subtotal, off, total


def _under_hundred(n: int) -> str:
    if n < 20:
        return ONES[n]
    return TENS[n // 10] + (f"-{ONES[n % 10]}" if n % 10 else "")


def _words(n: int) -> str:
    """Indian system: crore, lakh, thousand, hundred."""
    parts: list[str] = []
    crore, n = divmod(n, 10**7)
    if crore:
        parts.append(f"{_words(crore)} Crore")
    for size, name in ((10**5, "Lakh"), (1000, "Thousand"), (100, "Hundred")):
        count, n = divmod(n, size)
        if count:
            parts.append(f"{_under_hundred(count)} {name}")
    if n or not parts:
        parts.append(_under_hundred(n))
    return " ".join(parts)


def amount_in_words(paise: int) -> str:
    rupees, rest = divmod(paise, 100)
    tail = f" and {_words(rest)} Paise" if rest else ""
    return f"Rupees {_words(rupees)}{tail} Only"
