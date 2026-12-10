"""A0-01, A0-03, A0-05 to A0-09: the mock API against docs/openapi.json (in process)."""

import json
import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import factory
import mock_walk
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.mock import data
from app.mock.auth import CSRF_HEADER, CSRF_TOKEN, PERMISSIONS, ROLES, SESSION_COOKIE

SPEC_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    result: dict[str, Any] = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    return result


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(mock=True))


def send(client: TestClient) -> Callable[..., Any]:
    def _send(method: str, url: str, **kw: Any) -> Any:
        return client.request(method, url, **kw)

    return _send


@pytest.fixture(scope="module")
def walked(client: TestClient, spec: dict[str, Any]) -> list[dict[str, Any]]:
    return mock_walk.walk(spec, send(client))


def hdr(role: str | None = "owner", **extra: str) -> dict[str, str]:
    return {**mock_walk.auth_headers(role), **extra}


# ---- A0-01 -----------------------------------------------------------------------------------
def test_a0_01_every_operation_answers_with_its_documented_status_and_schema(
    walked: list[dict[str, Any]], spec: dict[str, Any]
) -> None:
    assert {r["operation"] for r in walked} == set(mock_walk.operations(spec))
    assert len(walked) >= 57


# ---- A0-03 -----------------------------------------------------------------------------------
FORCED = {
    "validation_failed": (400, "fields"),
    "unauthenticated": (401, None),
    "csrf_failed": (403, None),
    "forbidden_role": (403, "permission"),
    "account_locked": (423, None),
    "not_found": (404, None),
    "version_conflict": (409, "server"),
    "invalid_transition": (409, None),
    "weights_missing": (409, "item_ids"),
    "quotation_locked": (409, None),
    "bill_exists": (409, None),
    "owner_protected": (409, "reason"),
    "in_use": (409, "products"),
    "password_change_required": (403, None),
    "not_checked": (409, None),
    "pdf_not_available": (409, None),
    "rate_limited": (429, None),
}


@pytest.mark.parametrize("code", FORCED)
def test_a0_03_forced_error_has_the_documented_status_and_shape(
    client: TestClient, spec: dict[str, Any], code: str
) -> None:
    status, detail_key = FORCED[code]
    resp = client.get("/api/quotations", headers=hdr(**{"X-Mock-Error": code}))
    assert resp.status_code == status
    body = resp.json()
    schema = {"$ref": "#/components/schemas/ErrorResponse"}
    assert not list(mock_walk.response_validator(spec, schema).iter_errors(body))
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    if detail_key:
        assert detail_key in body["error"]["details"]


def test_a0_03_every_documented_error_code_is_covered(spec: dict[str, Any]) -> None:
    docs = (Path(__file__).resolve().parents[2] / "docs" / "API.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"^\| \d{3} \| `([a-z_]+)` \|", docs, flags=re.M))
    assert documented == set(FORCED)
    enum = spec["components"]["schemas"]["ErrorBody"]["properties"]["code"]["enum"]
    assert set(enum) == set(FORCED)


def test_a0_03_malformed_body_is_400_validation_failed_with_fields(client: TestClient) -> None:
    bad = factory.quotation_body(version=1)
    bad["customer"]["phone"] = "12345"
    bad["items"][0]["quantity"] = "12.3456"
    resp = client.put(f"/api/quotations/{mock_walk.Q['draft']}", json=bad, headers=hdr())
    assert resp.status_code == 400
    error = resp.json()["error"]
    assert error["code"] == "validation_failed"
    fields = {f["field"] for f in error["details"]["fields"]}
    assert {"customer.phone", "items.0.quantity"} <= fields


def test_a0_03_unknown_id_and_unknown_route_are_404_not_found(client: TestClient) -> None:
    for url in (f"/api/quotations/{uuid.uuid4()}", f"/api/bills/{uuid.uuid4()}", "/api/nope"):
        resp = client.get(url, headers=hdr())
        assert resp.status_code == 404, url
        assert resp.json()["error"]["code"] == "not_found"


def test_a0_03_natural_conflicts_use_the_documented_codes(client: TestClient) -> None:
    q = mock_walk.Q
    cases = [
        ("POST", f"/api/quotations/{q['draft']}/approve", None, "invalid_transition"),
        ("POST", f"/api/quotations/{q['approved']}/confirm", None, "invalid_transition"),
        ("POST", f"/api/quotations/{q['draft']}/bill", None, "invalid_transition"),
        ("POST", f"/api/quotations/{q['billed']}/bill", None, "bill_exists"),
        (
            "PUT",
            f"/api/quotations/{q['billed']}",
            factory.quotation_body(version=4),
            "quotation_locked",
        ),
        (
            "PUT",
            f"/api/quotations/{q['draft']}",
            factory.quotation_body(version=99),
            "version_conflict",
        ),
        ("GET", f"/api/quotations/{q['draft']}/pdf", None, "pdf_not_available"),
        (
            "POST",
            f"/api/bills/{mock_walk.B['ready']}/issue",
            {"version": 2, "checked": False},
            "not_checked",
        ),
        (
            "POST",
            f"/api/bills/{mock_walk.B['unweighed']}/issue",
            {"version": 1, "checked": True},
            "weights_missing",
        ),
        (
            "POST",
            f"/api/bills/{mock_walk.B['ready']}/cancel",
            {"reason": "x"},
            "invalid_transition",
        ),
        ("GET", f"/api/bills/{mock_walk.B['ready']}/pdf", None, "pdf_not_available"),
    ]
    for method, url, body, code in cases:
        resp = client.request(method, url, json=body, headers=hdr())
        assert resp.status_code in (409,), (method, url, resp.status_code, resp.text)
        assert resp.json()["error"]["code"] == code, (method, url)
    missing = client.post(
        f"/api/bills/{mock_walk.B['unweighed']}/issue",
        json={"version": 1, "checked": True},
        headers=hdr(),
    ).json()["error"]["details"]["item_ids"]
    assert missing == [str(data.B_UNWEIGHED.items[1].id)]


# ---- A0-05 -----------------------------------------------------------------------------------
def test_a0_05_protected_route_without_a_session_is_401(client: TestClient) -> None:
    resp = client.get("/api/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthenticated"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/categories", {"name": "x", "slug": "x"}),
        ("PUT", f"/api/quotations/{mock_walk.Q['draft']}", factory.quotation_body(version=1)),
        ("PATCH", "/api/settings", {"company_name": "Lakshmi Enterprises"}),
        ("DELETE", f"/api/categories/{mock_walk.CAT}", None),
    ],
)
def test_a0_05_writes_need_the_csrf_header(
    client: TestClient, method: str, path: str, body: Any
) -> None:
    cookie_only = {"Cookie": f"{SESSION_COOKIE}=mock-owner"}
    resp = client.request(method, path, json=body, headers=cookie_only)
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "csrf_failed"
    wrong = {**cookie_only, CSRF_HEADER: "wrong"}
    assert client.request(method, path, json=body, headers=wrong).status_code == 403
    ok = {**cookie_only, CSRF_HEADER: CSRF_TOKEN}
    assert client.request(method, path, json=body, headers=ok).status_code < 300


@pytest.mark.parametrize("role", ROLES)
def test_a0_05_login_sets_the_cookie_and_returns_the_csrf_token_and_permissions(
    client: TestClient, role: str
) -> None:
    resp = client.post(
        "/api/auth/login", json={"email": f"{role}@example.test", "password": "mock-password"}
    )
    assert resp.status_code == 200
    cookie = resp.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE}=mock-{role}" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    body = resp.json()
    assert body["csrf_token"] == CSRF_TOKEN
    assert body["user"]["role"] == role
    me = client.get("/api/me", headers=hdr(role)).json()
    expected = sorted(p for p, roles in PERMISSIONS.items() if role in roles)
    assert me["permissions"] == expected == body["user"]["permissions"]


def test_a0_05_a_wrong_email_and_a_wrong_password_give_the_same_401(client: TestClient) -> None:
    wrong_email = client.post(
        "/api/auth/login", json={"email": "nobody@example.test", "password": "x"}
    )
    wrong_password = client.post(
        "/api/auth/login", json={"email": "owner@example.test", "password": ""}
    )
    assert wrong_email.status_code == wrong_password.status_code == 401
    assert wrong_email.json() == wrong_password.json()


# ---- A0-06 -----------------------------------------------------------------------------------
def test_a0_06_permission_checks_match_docs_security(client: TestClient) -> None:
    q = mock_walk.Q
    forbidden = [
        (
            "accountant",
            "PUT",
            f"/api/quotations/{q['draft']}",
            factory.quotation_body(version=1),
            "quotations.edit",
        ),
        (
            "sales",
            "POST",
            f"/api/quotations/{q['approved']}/cancel",
            {},
            "quotations.cancel_approved",
        ),
        (
            "sales",
            "POST",
            f"/api/bills/{mock_walk.B['issued']}/cancel",
            {"reason": "x"},
            "bills.cancel",
        ),
        ("office", "GET", "/api/reports/summary", None, "reports.view"),
        ("sales", "GET", "/api/users", None, "users.manage"),
        ("sales", "GET", "/api/exports/quotations.csv", None, "exports.view"),
    ]
    for role, method, url, body, permission in forbidden:
        resp = client.request(method, url, json=body, headers=hdr(role))
        assert resp.status_code == 403, (role, url)
        error = resp.json()["error"]
        assert error["code"] == "forbidden_role"
        assert error["details"]["permission"] == permission, (role, url)
    for role in ROLES:
        assert client.get("/api/settings", headers=hdr(role)).status_code == 200


def test_a0_06_the_permission_check_comes_before_body_validation(client: TestClient) -> None:
    resp = client.put(
        f"/api/quotations/{mock_walk.Q['draft']}",
        json={"not": "a quotation"},
        headers=hdr("accountant"),
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden_role"
    assert (
        client.put(
            f"/api/quotations/{mock_walk.Q['draft']}",
            json={"not": "a quotation"},
            headers=hdr("owner"),
        ).status_code
        == 400
    )


def test_a0_06_every_documented_permission_is_declared_on_its_route(spec: dict[str, Any]) -> None:
    declared: set[str] = set()
    for _, _, op in mock_walk.operations(spec).values():
        perm = op["x-permission"]
        declared |= {perm} if isinstance(perm, str) else set(perm)
        declared |= set(op.get("x-permission-conditional", []))
    assert set(PERMISSIONS) <= declared
    assert declared - {"any", "public"} <= set(PERMISSIONS)


# ---- A0-07 -----------------------------------------------------------------------------------
BANNED = re.compile(r"gst|hsn|tax", re.I)


def _walk_json(value: Any, path: str = ""):  # type: ignore[no-untyped-def]
    if isinstance(value, dict):
        for k, v in value.items():
            yield f"{path}.{k}", k, v
            yield from _walk_json(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _walk_json(v, f"{path}[{i}]")


def test_a0_07_money_and_weights_are_integers_in_the_schema(spec: dict[str, Any]) -> None:
    checked = 0
    for name, schema in spec["components"]["schemas"].items():
        for prop, definition in schema.get("properties", {}).items():
            assert not BANNED.search(prop), f"{name}.{prop}"
            if prop.endswith(("_paise", "_grams")):
                types = {definition.get("type")} | {
                    a.get("type") for a in definition.get("anyOf", [])
                }
                assert types - {None, "null"} == {"integer"}, f"{name}.{prop}: {types}"
                checked += 1
    assert checked >= 30
    line = spec["components"]["schemas"]["LineIn"]["properties"]["quantity"]
    assert line["type"] == "string"
    assert re.fullmatch(line["pattern"], "12.345")
    assert not re.fullmatch(line["pattern"], "12.3456")


def test_a0_07_mock_responses_hold_whole_numbers_and_no_tax_fields(
    walked: list[dict[str, Any]],
) -> None:
    counted = 0
    for record in walked:
        for _, key, value in _walk_json(record["body"]):
            assert not BANNED.search(key), (record["operation"], key)
            if key.endswith(("_paise", "_grams")) and value is not None:
                assert isinstance(value, int) and not isinstance(value, bool), (
                    record["operation"],
                    key,
                    value,
                )
                counted += 1
            if key in ("quantity", "thickness_mm", "size_mm") and value is not None:
                assert isinstance(value, str), (record["operation"], key, value)
    assert counted >= 100


def test_a0_07_sample_quotation_totals_follow_the_documented_rules() -> None:
    for q in data.QUOTATIONS.values():
        assert q.total_paise == q.subtotal_paise - q.discount_paise + q.round_off_paise
        assert q.subtotal_paise == sum(i.amount_paise for i in q.items)
        assert -50 <= q.round_off_paise <= 50


# ---- A0-08 -----------------------------------------------------------------------------------
def test_a0_08_public_routes_never_return_rates(client: TestClient) -> None:
    catalog = client.get("/api/public/catalog")
    product = client.get("/api/public/products/ss-304-elbow-90")
    assert catalog.status_code == product.status_code == 200
    names = {k for _, k, _ in _walk_json(catalog.json())} | {
        k for _, k, _ in _walk_json(product.json())
    }
    assert names
    assert not [n for n in names if re.search(r"rate|paise|price|amount", n, re.I)], names
    slugs = {p["slug"] for c in catalog.json()["categories"] for p in c["products"]}
    assert "sample-unpublished-product" not in slugs
    assert len(slugs) >= 50


def test_a0_08_unknown_and_unpublished_slugs_are_404(client: TestClient) -> None:
    for slug in ("no-such-product", "sample-unpublished-product"):
        resp = client.get(f"/api/public/products/{slug}")
        assert resp.status_code == 404
        assert resp.json()["error"]["code"] == "not_found"
    assert data.PRODUCT_BY_SLUG["sample-unpublished-product"].is_published is False


# ---- A0-09 -----------------------------------------------------------------------------------
def test_a0_09_mock_data_is_labelled_as_sample(client: TestClient, spec: dict[str, Any]) -> None:
    resp = client.get("/api/categories", headers=hdr())
    assert resp.headers["x-data-source"] == "mock-sample"
    assert "x-data-source" not in client.get("/api/health").headers
    description = spec["info"]["description"].lower()
    assert "placeholder" in description and "sample" in description
    products = client.get("/api/products", params={"page_size": 100}, headers=hdr()).json()["items"]
    assert len(products) >= 50
    for p in products:
        detail = client.get(f"/api/products/{p['id']}", headers=hdr()).json()
        assert detail["specs"]["sample"] is True, p["slug"]
    for c in data.CUSTOMERS:
        assert c.name.startswith("Sample ") and c.phone.startswith("+91987650")
    for u in data.USERS:
        assert u.email.endswith("@example.test")
