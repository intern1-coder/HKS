"""A0-10: without MOCK_API only the built endpoints are served (health; from A2 sign-in, /me and
users, A3 the catalog, A4 quotations, A5 bills, A6 dashboard and settings); the
schema export still has everything."""

import importlib.util
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]


def test_a0_10_with_mock_off_only_built_endpoints_are_served() -> None:
    app = create_app(mock=False)
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["ok"] is True and "time" in body
    for url in ("/api/enquiries", "/api/push/subscriptions"):
        resp = client.get(url)
        assert resp.status_code == 404, url
        assert resp.json()["error"]["code"] == "not_found"
    assert set(app.openapi()["paths"]) == {
        "/api/health",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/change-password",
        "/api/me",
        "/api/users",
        "/api/users/{user_id}",
        "/api/categories",
        "/api/categories/{category_id}",
        "/api/products",
        "/api/products/{product_id}",
        "/api/products/{product_id}/variants/{variant_id}",
        "/api/public/catalog",
        "/api/public/products/{slug}",
        "/api/customers",
        "/api/customers/{customer_id}",
        "/api/quotations",
        "/api/quotations/{quotation_id}",
        "/api/quotations/{quotation_id}/events",
        "/api/quotations/{quotation_id}/confirm",
        "/api/quotations/{quotation_id}/approve",
        "/api/quotations/{quotation_id}/items/{item_id}/approve",
        "/api/quotations/{quotation_id}/cancel",
        "/api/quotations/{quotation_id}/lock",
        "/api/quotations/{quotation_id}/pdf",
        "/api/quotations/{quotation_id}/bill",
        "/api/bills",
        "/api/bills/{bill_id}",
        "/api/bills/{bill_id}/issue",
        "/api/bills/{bill_id}/items/{item_id}/approve",
        "/api/bills/{bill_id}/cancel",
        "/api/bills/{bill_id}/pdf",
        "/api/dashboard",
        "/api/settings",
    }


def test_a0_10_the_schema_export_is_built_with_the_stubs_on() -> None:
    path = ROOT / "backend" / "scripts" / "export_openapi.py"
    spec = importlib.util.spec_from_file_location("export_openapi", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["export_openapi"] = module
    spec.loader.exec_module(module)
    exported = json.loads(module.render())
    assert "/api/quotations" in exported["paths"]
    assert len(exported["paths"]) > 40
    assert exported == json.loads((ROOT / "docs" / "openapi.json").read_text(encoding="utf-8"))
