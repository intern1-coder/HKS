"""A4-01 to A4-06 and the pure rules behind A4: weights, amounts, totals, numbers, phones."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.config import Settings
from app.domain import quotation as rules
from app.main import create_app

RULES = Path(__file__).resolve().parents[1] / "fixtures" / "rules"


def load(name: str) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = json.loads((RULES / f"{name}.json").read_text("utf-8"))["cases"]
    return cases


@pytest.mark.parametrize("case", load("weights"), ids=lambda c: c["input"])
def test_a4_01_parse_kg_gm(case: dict[str, Any]) -> None:
    if "error" in case:
        with pytest.raises(ValueError, match=case["error"]):
            rules.parse_kg_gm(case["input"])
    else:
        assert rules.parse_kg_gm(case["input"]) == case["grams"]


@pytest.mark.parametrize("case", load("amounts"), ids=lambda c: c["id"])
def test_a4_02_to_04_line_amounts(case: dict[str, Any]) -> None:
    amount = rules.line_amount(
        case["pricing_basis"],
        Decimal(case["quantity"]),
        case["rate_paise"],
        case["weight_grams"],
    )
    assert amount == case["expected_amount_paise"]


@pytest.mark.parametrize("case", load("totals"), ids=lambda c: c["id"])
def test_a4_05_totals(case: dict[str, Any]) -> None:
    assert rules.totals(case["line_amounts_paise"], case["discount_paise"], case["round_off"]) == (
        case["expected_subtotal_paise"],
        case["expected_round_off_paise"],
        case["expected_total_paise"],
    )


def test_a4_06_rounding_is_half_up_once_per_line() -> None:
    assert rules.line_amount("per_unit", Decimal(3), 3333, None) == 9999
    assert rules.line_amount("per_kg", Decimal("0.001"), 1, 1) == 0
    assert rules.line_amount("per_kg", Decimal("0.010"), 50, 10) == 1  # exactly half a paisa
    assert rules.line_amount("per_unit", Decimal("2.5"), 101, None) == 253
    assert rules.line_amount("per_kg", Decimal(1), 24500, None) == 0  # not weighed yet


@pytest.mark.parametrize("case", load("numbering"), ids=lambda c: c["id"])
def test_a4_36_to_38_numbers(case: dict[str, Any]) -> None:
    raw = case.get("allocated_at_ist") or case["allocated_at_utc"]
    when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    year = rules.number_year(when)
    assert (
        rules.document_number(case["series"], year, case["last_number_of_that_year"] + 1)
        == case["expected"]
    )


@pytest.mark.parametrize(
    "text",
    ["98765 43210", "9876543210", "+91 98765-43210", "919876543210", "09876543210"],
)
def test_a4_07_phone_normalised(text: str) -> None:
    assert rules.normalise_phone(text) == "+919876543210"


@pytest.mark.parametrize(
    "text", ["", "12345", "+9158765432", "987654321a", "98765432101", "+1 9876543210"]
)
def test_a4_45_bad_phone(text: str) -> None:
    with pytest.raises(ValueError, match="mobile"):
        rules.normalise_phone(text)


def test_a4_46_quantity_rules() -> None:
    bad = [("pcs", "0"), ("pcs", "2.5"), ("sheet", "1.0"), ("sqft", "1.234"), ("kg", "0")]
    for unit, quantity in bad:
        assert rules.quantity_problem(unit, quantity), (unit, quantity)
    for unit, quantity in [("pcs", "1"), ("sqft", "1.25"), ("kg", "0.001"), ("job", "2")]:
        assert rules.quantity_problem(unit, quantity) is None, (unit, quantity)


def test_a4_expiry_badge_days() -> None:
    quoted = datetime(2026, 12, 1, tzinfo=UTC)
    assert rules.expires_in_days("draft", quoted, quoted) == 15
    assert rules.expires_in_days("confirmed", quoted, quoted + timedelta(days=12, hours=1)) == 3
    assert rules.expires_in_days("draft", quoted, quoted + timedelta(days=16)) == 0
    assert rules.expires_in_days("approved", quoted, quoted) is None
    assert rules.expires_in_days("billed", quoted, quoted) is None


def _operations(mock: bool) -> dict[tuple[str, str], dict[str, Any]]:
    spec = create_app(mock=mock).openapi()
    return {
        (method, path): operation
        for path, item in spec["paths"].items()
        for method, operation in item.items()
        if path.startswith(("/api/quotations", "/api/customers"))
    }


def test_a4_real_routes_have_the_contract_of_the_mock() -> None:
    mock, real = _operations(True), _operations(False)
    # "Make bill" is A5: the only quotation route the real app does not have yet.
    assert set(mock) - set(real) == {("post", "/api/quotations/{quotation_id}/bill")}
    assert set(real) <= set(mock)
    for key, operation in real.items():
        other = mock[key]
        for name in ("operationId", "x-permission", "x-permission-conditional", "requestBody"):
            assert operation.get(name) == other.get(name), (key, name)
        assert set(operation["responses"]) == set(other["responses"]), key
        names = {p["name"] for p in operation.get("parameters", [])}
        assert names == {p["name"] for p in other.get("parameters", []) if p["in"] != "header"} | (
            {"X-CSRF-Token"} & names
        ), key


@pytest.mark.parametrize(("value", "locked"), [(None, True), ("", True), ("false", False)])
def test_a4_64_the_lock_setting(
    monkeypatch: pytest.MonkeyPatch, value: str | None, locked: bool
) -> None:
    monkeypatch.delenv("QUOTATION_EDIT_LOCK", raising=False)
    if value is not None:
        monkeypatch.setenv("QUOTATION_EDIT_LOCK", value)
    assert Settings(_env_file=None).quotation_edit_lock is locked
    compose = (RULES.parents[2] / "infra" / "docker-compose.yml").read_text("utf-8")
    assert "QUOTATION_EDIT_LOCK: ${QUOTATION_EDIT_LOCK:-true}" in compose
