"""A0-04: the golden rule cases and the fixture factory.

The expected numbers in tests/fixtures/rules/*.json come from plans/ACCEPTANCE_CASES.md. They are
checked here against a small independent reference (Decimal, half up) so the files are known to be
consistent; the real rule code (backend/app/domain, milestone A4) will be tested against the same
files.
"""

import json
import re
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import factory
import mock_walk
import pytest

from app.main import create_app

RULES = Path(__file__).resolve().parents[1] / "fixtures" / "rules"
IST = timezone(timedelta(hours=5, minutes=30))


def load(name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads((RULES / f"{name}.json").read_text(encoding="utf-8"))
    return result


def half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def test_a0_04_rule_files_are_valid_json_with_integers_only() -> None:
    files = sorted(RULES.glob("*.json"))
    assert [f.stem for f in files] == ["amounts", "numbering", "totals", "weights"]
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        assert doc["cases"]
        stack: list[Any] = [doc]
        while stack:
            v = stack.pop()
            assert not isinstance(v, float), f"float in {f.name}"
            if isinstance(v, dict):
                stack.extend(v.values())
            elif isinstance(v, list):
                stack.extend(v)


@pytest.mark.parametrize("case", load("amounts")["cases"], ids=lambda c: c["id"])
def test_a0_04_amount_cases(case: dict[str, Any]) -> None:
    if case["pricing_basis"] == "per_unit":
        amount = half_up(Decimal(case["quantity"]) * case["rate_paise"])
        estimate = False
    else:
        amount = half_up(Decimal(case["weight_grams"]) * case["rate_paise"] / 1000)
        estimate = not case["weight_is_actual"]
    assert amount == case["expected_amount_paise"]
    assert estimate == case["expected_is_estimate"]


@pytest.mark.parametrize("case", load("totals")["cases"], ids=lambda c: c["id"])
def test_a0_04_total_cases(case: dict[str, Any]) -> None:
    subtotal = sum(case["line_amounts_paise"])
    base = subtotal - case["discount_paise"]
    off = 0
    if case["round_off"]:
        rest = base % 100
        off = -rest if rest < 50 else 100 - rest
    assert subtotal == case["expected_subtotal_paise"]
    assert off == case["expected_round_off_paise"]
    assert base + off == case["expected_total_paise"]


def parse_kg_gm(text: str) -> int:
    if text.startswith("-"):
        raise ValueError("negative")
    if not re.fullmatch(r"\d+(\.\d{0,3})?", text):
        raise ValueError("too_many_decimals")
    return half_up(Decimal(text) * 1000)


@pytest.mark.parametrize("case", load("weights")["cases"], ids=lambda c: c["input"])
def test_a0_04_weight_cases(case: dict[str, Any]) -> None:
    if "error" in case:
        with pytest.raises(ValueError, match=case["error"]):
            parse_kg_gm(case["input"])
    else:
        assert parse_kg_gm(case["input"]) == case["grams"]


def number(series: str, when: datetime, last: int) -> str:
    year = when.astimezone(IST).year
    code = {"quotation": "QTN", "bill": "INV"}[series]
    return f"LE/{code}/{year}/{last + 1:03d}"


@pytest.mark.parametrize("case", load("numbering")["cases"], ids=lambda c: c["id"])
def test_a0_04_numbering_cases(case: dict[str, Any]) -> None:
    raw = case.get("allocated_at_ist") or case["allocated_at_utc"]
    when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    assert when.tzinfo is not None
    assert (
        number(case["series"], when.astimezone(UTC), case["last_number_of_that_year"])
        == case["expected"]
    )


def test_a0_04_the_acceptance_cases_from_the_plan_are_present() -> None:
    amounts = {c["id"]: c["expected_amount_paise"] for c in load("amounts")["cases"]}
    assert amounts["elbow-24-pcs"] == 204000
    assert amounts["pipe-10-lengths-estimated"] == 4471250
    assert amounts["pipe-10-lengths-actual"] == 4416125
    assert amounts["sheets-5"] == 1575000
    totals = {c["id"]: c for c in load("totals")["cases"]}
    assert totals["discount-and-round-off"]["expected_total_paise"] == 6145100
    assert totals["discount-and-round-off"]["expected_round_off_paise"] == -25
    assert any(c["input"] == "12.3456" and c["error"] for c in load("weights")["cases"])


def test_a0_04_the_factory_builds_valid_synthetic_requests() -> None:
    spec = create_app(mock=True).openapi()
    checks = {
        "QuotationIn": factory.quotation_body(version=1),
        "BillIn": factory.bill_body(version=1),
        "EnquiryIn": factory.enquiry_body(),
        "ProductIn": factory.product_body(mock_walk.CAT),
        "CustomerIn": factory.customer(2),
    }
    for schema_name, body in checks.items():
        validator = mock_walk.response_validator(
            spec, {"$ref": f"#/components/schemas/{schema_name}"}
        )
        assert not list(validator.iter_errors(body)), schema_name
    customer = factory.customer(3)
    assert customer["name"].startswith("Sample ")
    assert re.fullmatch(r"\+91[6-9]\d{9}", customer["phone"])
    assert factory.quotation_body()["items"][0]["rate_paise"] == 8500
