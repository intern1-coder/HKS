"""A6 rules: the 15-day clock (FR-85 to FR-87); values from BUSINESS_RULES section 7."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain import quotation as rules

QUOTED = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("days", "left", "expired"),
    [(12, 3, False), (13, 2, False), (15, 0, False), (16, 0, True)],
)
def test_a6_03_days_until_expiry(days: int, left: int, expired: bool) -> None:
    """A6-03: 3 and 2 days left at 12 and 13 days; 0 left at 15; expired at 16 (FR-87)."""
    now = QUOTED + timedelta(days=days)
    assert rules.expires_in_days("draft", QUOTED, now) == left
    assert rules.is_expired("draft", QUOTED, now) is expired


def test_a6_03_approved_and_billed_never_expire() -> None:
    now = QUOTED + timedelta(days=400)
    for status in ("approved", "billed"):
        assert rules.expires_in_days(status, QUOTED, now) is None
        assert rules.is_expired(status, QUOTED, now) is False


def test_a6_03_the_fifteenth_day_is_not_yet_expired() -> None:
    """Deleted when quoted_at + 15 days < now: exactly 15 days is still kept."""
    assert rules.is_expired("confirmed", QUOTED, QUOTED + timedelta(days=15)) is False
    assert rules.is_expired("confirmed", QUOTED, QUOTED + timedelta(days=15, seconds=1)) is True
