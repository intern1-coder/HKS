"""A0-14 and A0-15: declared responses, and the contract fixes found in the independent review."""

import json
from pathlib import Path
from typing import Any

import factory
import mock_walk
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.mock import data

SPEC_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    result: dict[str, Any] = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    return result


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(mock=True))


def hdr(role: str = "owner") -> dict[str, str]:
    return mock_walk.auth_headers(role)


# ---- A0-14 -----------------------------------------------------------------------------------
def test_a0_14_there_is_no_422_and_no_default_validation_schema(spec: dict[str, Any]) -> None:
    for path, item in spec["paths"].items():
        for method, op in item.items():
            assert "422" not in op["responses"], f"{method} {path}"
    assert "HTTPValidationError" not in spec["components"]["schemas"]
    assert "ValidationError" not in spec["components"]["schemas"]


def test_a0_14_every_operation_declares_the_errors_it_can_always_raise(
    spec: dict[str, Any],
) -> None:
    ref = "#/components/schemas/ErrorResponse"
    for op_id, (_, _path, op) in mock_walk.operations(spec).items():
        if op_id == "health":
            continue
        expected = {"400", "404"}
        if op["x-permission"] != "public":
            expected |= {"401", "403"}
        assert expected <= set(op["responses"]), (op_id, set(op["responses"]))
        for status in expected:
            schema = op["responses"][status]["content"]["application/json"]["schema"]
            assert schema == {"$ref": ref}, (op_id, status)


def test_a0_14_statuses_the_handlers_really_raise_are_declared(
    client: TestClient, spec: dict[str, Any]
) -> None:
    ops = mock_walk.operations(spec)
    q, b = mock_walk.Q, mock_walk.B
    raised = [
        (
            "login",
            "POST",
            "/api/auth/login",
            None,
            {"email": "no@example.test", "password": "x"},
            401,
        ),
        ("login", "POST", "/api/auth/login", {"X-Mock-Error": "account_locked"}, None, 423),
        ("make_bill", "POST", f"/api/quotations/{q['draft']}/bill", hdr(), None, 409),
        (
            "issue_bill",
            "POST",
            f"/api/bills/{b['ready']}/issue",
            hdr(),
            {"version": 2, "checked": False},
            409,
        ),
        ("discard_bill", "DELETE", f"/api/bills/{b['ready']}", hdr("office"), None, 403),
        (
            "create_public_enquiry",
            "POST",
            "/api/public/enquiries",
            {"X-Mock-Error": "rate_limited"},
            factory.enquiry_body(),
            429,
        ),
        ("get_quotation_pdf", "GET", f"/api/quotations/{q['draft']}/pdf", hdr(), None, 409),
    ]
    for op_id, method, url, headers, body, status in raised:
        resp = client.request(method, url, headers=headers, json=body)
        assert resp.status_code == status, (op_id, resp.status_code, resp.text[:200])
        assert str(status) in ops[op_id][2]["responses"], f"{op_id} does not declare {status}"


# ---- A0-15 -----------------------------------------------------------------------------------
def test_a0_15_bills_are_found_by_quotation_number_and_by_phone(client: TestClient) -> None:
    issued = data.B_ISSUED
    by_number = client.get(
        "/api/bills", params={"q": issued.quotation_number}, headers=hdr()
    ).json()
    by_phone = client.get("/api/bills", params={"q": issued.customer.phone}, headers=hdr()).json()
    for found in (by_number, by_phone):
        assert str(issued.id) in {i["id"] for i in found["items"]}
    summary = by_number["items"][0]
    assert summary["quotation_number"] == issued.quotation_number
    assert summary["customer_phone"] == issued.customer.phone


def test_a0_15_the_customer_address_is_kept_in_a_saved_quotation(client: TestClient) -> None:
    body = factory.quotation_body(version=1)
    body["customer"]["address"] = "SAMPLE address, Mysuru"
    resp = client.put(f"/api/quotations/{mock_walk.Q['draft']}", json=body, headers=hdr())
    assert resp.status_code == 200
    assert resp.json()["customer"]["address"] == "SAMPLE address, Mysuru"
    assert (
        "address"
        in client.get(f"/api/quotations/{mock_walk.Q['draft']}", headers=hdr()).json()["customer"]
    )


def test_a0_15_only_the_creator_or_the_owner_can_discard_a_bill_draft(client: TestClient) -> None:
    url = f"/api/bills/{mock_walk.B['unweighed']}"
    forbidden = client.delete(url, headers=hdr("office"))
    assert forbidden.status_code == 403
    error = forbidden.json()["error"]
    assert error["code"] == "forbidden_role"
    assert error["details"]["permission"] == "bills.issue"
    assert error["details"]["reason"] == "creator_or_owner_only"
    assert client.delete(url, headers=hdr("sales")).status_code == 204
    assert client.delete(url, headers=hdr("owner")).status_code == 204
    issued = client.delete(f"/api/bills/{mock_walk.B['issued']}", headers=hdr("owner"))
    assert issued.status_code == 409
    assert issued.json()["error"]["details"] == {"from": "issued"}


def test_a0_15_a_failed_spam_check_is_a_400_validation_failed(client: TestClient) -> None:
    bad = factory.enquiry_body()
    bad["turnstile_token"] = "invalid"  # noqa: S105 (the mock value that plays a failed check)
    resp = client.post("/api/public/enquiries", json=bad)
    assert resp.status_code == 400
    error = resp.json()["error"]
    assert error["code"] == "validation_failed"
    assert error["details"]["fields"][0]["field"] == "turnstile_token"
    missing = factory.enquiry_body()
    del missing["turnstile_token"]
    assert client.post("/api/public/enquiries", json=missing).status_code == 400


@pytest.mark.parametrize(
    ("unit", "quantity", "ok"),
    [
        ("pcs", "24", True), ("pcs", "0", False), ("pcs", "2.5", False),
        ("sheet", "5", True), ("sheet", "1.5", False),
        ("length", "10", True), ("length", "0", False),
        ("kg", "12.345", True), ("kg", "0", False),
        ("sqft", "2.5", True), ("job", "1", True),
    ],
)  # fmt: skip
def test_a0_15_quantities_follow_the_unit_rules(
    client: TestClient, unit: str, quantity: str, ok: bool
) -> None:
    body = factory.quotation_body(version=1)
    body["items"] = [factory.line("q", unit=unit, quantity=quantity)]
    resp = client.put(f"/api/quotations/{mock_walk.Q['draft']}", json=body, headers=hdr())
    if ok:
        assert resp.status_code == 200, resp.text
    else:
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "validation_failed"


def test_a0_15_money_and_weights_have_upper_bounds(
    client: TestClient, spec: dict[str, Any]
) -> None:
    schemas = spec["components"]["schemas"]
    assert schemas["LineIn"]["properties"]["rate_paise"]["maximum"] == 10**12
    assert schemas["LineIn"]["properties"]["estimated_grams"]["anyOf"][0]["maximum"] == 10**9
    for field, value in (("rate_paise", 10**12 + 1), ("estimated_grams", 10**9 + 1)):
        body = factory.quotation_body(version=1)
        body["items"] = [factory.line("big", **{field: value})]
        resp = client.put(f"/api/quotations/{mock_walk.Q['draft']}", json=body, headers=hdr())
        assert resp.status_code == 400, field
    ok = factory.quotation_body(version=1)
    ok["items"] = [factory.line("max", rate_paise=10**12)]
    assert (
        client.put(f"/api/quotations/{mock_walk.Q['draft']}", json=ok, headers=hdr()).status_code
        == 200
    )


def test_a0_15_a_method_that_has_no_route_is_answered_as_404_not_found(client: TestClient) -> None:
    resp = client.delete("/api/health")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_a0_15_the_cookie_is_secure_only_when_configured(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    login = {"email": "owner@example.test", "password": "x"}
    get_settings.cache_clear()
    try:
        assert (
            "secure" not in client.post("/api/auth/login", json=login).headers["set-cookie"].lower()
        )
        monkeypatch.setenv("COOKIE_SECURE", "true")
        get_settings.cache_clear()
        cookie = client.post("/api/auth/login", json=login).headers["set-cookie"].lower()
        assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    finally:
        monkeypatch.delenv("COOKIE_SECURE", raising=False)
        get_settings.cache_clear()
