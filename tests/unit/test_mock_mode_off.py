"""A0-10: without MOCK_API only /api/health is served; the schema export still has everything."""

import importlib.util
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]


def test_a0_10_with_mock_off_only_health_is_served() -> None:
    app = create_app(mock=False)
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["ok"] is True and "time" in body
    for url in ("/api/categories", "/api/products", "/api/public/catalog", "/api/me"):
        resp = client.get(url)
        assert resp.status_code == 404, url
        assert resp.json()["error"]["code"] == "not_found"
    assert set(app.openapi()["paths"]) == {"/api/health"}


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
