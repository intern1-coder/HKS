"""A5 pure rules: amount in words, bill totals and bill numbers."""

import pytest

from app.domain import bill as rules
from app.domain.quotation import document_number


@pytest.mark.parametrize(
    ("paise", "words"),
    [
        (50, "Rupees Zero and Fifty Paise Only"),
        (10_000_000, "Rupees One Lakh Only"),
        (
            123_456_789,
            "Rupees Twelve Lakh Thirty-Four Thousand Five Hundred Sixty-Seven"
            " and Eighty-Nine Paise Only",
        ),
        (1_000_000_000, "Rupees One Crore Only"),
        (6_376_500, "Rupees Sixty-Three Thousand Seven Hundred Sixty-Five Only"),
        (13_127_500, "Rupees One Lakh Thirty-One Thousand Two Hundred Seventy-Five Only"),
        (0, "Rupees Zero Only"),
        (10**12, "Rupees One Thousand Crore Only"),
    ],
)
def test_a5_20_amount_in_words(paise: int, words: str) -> None:
    assert rules.amount_in_words(paise) == words


@pytest.mark.parametrize(
    ("amounts", "discount", "round_off", "expected"),
    [
        ([4416125], 0, False, (4416125, 0, 4416125)),
        ([10050], 0, True, (10050, 50, 10100)),
        ([0, 20400], 50000, True, (20400, 0, 0)),
        ([20400], 400, False, (20400, 0, 20000)),
    ],
)
def test_a5_33_totals_never_go_below_zero(
    amounts: list[int], discount: int, round_off: bool, expected: tuple[int, int, int]
) -> None:
    assert rules.totals(amounts, discount, round_off) == expected


def test_a5_27_bill_numbers_do_not_carry_a_year() -> None:
    assert document_number("bill", 2026, 1) == "LE/B/0001"
    assert document_number("bill", 2027, 16) == "LE/B/0016"
    assert document_number("bill", 2027, 10000) == "LE/B/10000"
