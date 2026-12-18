"""A3 unit cases: contract parity, catalog rules, no images in quotations or bills."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from mock_walk import auth_headers
from test_a2_rules import MOCK_ONLY_PARAMS, OPERATIONS, _operations, _shape

from app.domain.catalog import VariantFields, duplicate_labels, variant_problems
from app.main import create_app
from app.mock import data
from app.seed_catalog import load_catalog

ROOT = Path(__file__).resolve().parents[2]

CATALOG_OPERATIONS = [
    "list_categories",
    "create_category",
    "update_category",
    "delete_category",
    "list_products",
    "get_product",
    "create_product",
    "update_product",
    "delete_product",
    "update_variant",
]
PUBLIC_CATALOG_OPERATIONS = ["get_public_catalog", "get_public_product"]


def test_a3_20_real_catalog_routes_have_the_contract_of_the_mock() -> None:
    mock, real = _operations(create_app(mock=True)), _operations(create_app(mock=False))
    names = CATALOG_OPERATIONS + PUBLIC_CATALOG_OPERATIONS
    assert len(names) == 12
    for name in names:
        assert name in real, f"real app lacks {name}"
        assert real[name][:2] == mock[name][:2], name
        assert _shape(real[name][2]) == _shape(mock[name][2]), name
        params = {p["name"] for p in real[name][2].get("parameters", [])}
        assert not params & MOCK_ONLY_PARAMS


def test_a3_20_in_use_is_documented_everywhere() -> None:
    assert "in_use" in (ROOT / "docs/API.md").read_text(encoding="utf-8")
    assert "in_use" in (ROOT / "docs/openapi.json").read_text(encoding="utf-8")
    types = (ROOT / "frontend/shared/src/api/schema.d.ts").read_text(encoding="utf-8")
    assert "in_use" in types
    spec = json.loads((ROOT / "docs/openapi.json").read_text(encoding="utf-8"))
    delete = spec["paths"]["/api/categories/{category_id}"]["delete"]
    assert "409" in delete["responses"]


def test_a3_28_real_app_lists_only_the_operations_built_so_far() -> None:
    real = _operations(create_app(mock=False))
    a4 = {k for k in real if k.endswith(("_quotation", "_quotations", "_customer", "_customers"))}
    a4 |= {"list_quotation_events", "get_quotation_pdf"} & set(real)
    assert len(a4) == 11
    a5 = {k for k in real if k.endswith(("_bill", "_bills", "_bill_pdf"))}
    assert len(a5) == 8
    assert set(real) == {
        "health",
        *OPERATIONS,
        *CATALOG_OPERATIONS,
        *PUBLIC_CATALOG_OPERATIONS,
        *a4,
        *a5,
        "get_dashboard",
        "get_settings",
        "update_settings",
        "approve_quotation_item",
        "approve_bill_item",
    }
    mock = _operations(create_app(mock=True))
    assert len(mock) > len(real)


def _fields(**over: Any) -> VariantFields:
    return VariantFields(label="x", **over)


@pytest.mark.parametrize(
    ("unit", "basis", "variant", "expected"),
    [
        ("length", "per_kg", _fields(approx_grams_per_unit=5), {"length_option"}),
        ("length", "per_kg", _fields(length_option="12ft"), {"approx_grams_per_unit"}),
        ("length", "per_kg", _fields(length_option="12ft", approx_grams_per_unit=5), set()),
        ("pcs", "per_unit", _fields(length_option="20ft"), {"length_option"}),
        ("pcs", "per_unit", _fields(), set()),
        ("kg", "per_kg", _fields(), set()),
        ("sheet", "per_unit", _fields(), {"sheet_width_mm", "sheet_length_mm", "thickness_mm"}),
        (
            "sheet",
            "per_unit",
            _fields(sheet_width_mm=1219, sheet_length_mm=2438, thickness_mm=Decimal("1.2")),
            set(),
        ),
        (
            "sheet",
            "per_kg",
            _fields(sheet_width_mm=1219, sheet_length_mm=2438, thickness_mm=Decimal("1.2")),
            {"approx_grams_per_unit"},
        ),
        ("sqft", "per_unit", _fields(), set()),
        ("job", "per_unit", _fields(), set()),
    ],
)
def test_a3_23_unit_and_pricing_rules(
    unit: str, basis: str, variant: VariantFields, expected: set[str]
) -> None:
    found = variant_problems(unit, basis, variant)
    assert {f for f, _ in found} == expected
    assert all("x" not in reason.split() for _, reason in found)


def test_a3_23_every_sample_variant_passes_and_labels_repeat_check() -> None:
    catalog = load_catalog()
    count = 0
    for p in catalog.products:
        for v in p.variants:
            fields = VariantFields(
                label=v.label,
                size_mm=None if v.size_mm is None else Decimal(str(v.size_mm)),
                thickness_mm=None if v.thickness_mm is None else Decimal(str(v.thickness_mm)),
                length_option=v.length_option,
                sheet_width_mm=v.sheet_width_mm,
                sheet_length_mm=v.sheet_length_mm,
                approx_grams_per_unit=v.approx_grams_per_unit,
            )
            assert variant_problems(p.selling_unit, p.pricing_basis, fields) == [], (
                p.slug,
                v.label,
            )
            count += 1
        assert duplicate_labels([v.label for v in p.variants]) == [], p.slug
    assert count == sum(len(p.variants) for p in catalog.products) > 0
    assert duplicate_labels(["A", "b", " a ", "B"]) == [2, 3]


def test_a3_25_quotation_and_bill_schemas_carry_no_images() -> None:
    spec = json.loads((ROOT / "docs/openapi.json").read_text(encoding="utf-8"))
    schemas: dict[str, Any] = spec["components"]["schemas"]
    checked = [n for n in schemas if n.startswith(("Quotation", "Bill"))]
    assert len(checked) >= 6, checked
    for name in checked:
        props = schemas[name].get("properties", {})
        for prop in props:
            assert not any(w in prop.lower() for w in ("image", "photo", "thumbnail", "url")), (
                name,
                prop,
            )


def test_a3_42_product_images_are_gone() -> None:
    from app.config import Settings

    spec = json.loads((ROOT / "docs/openapi.json").read_text(encoding="utf-8"))
    assert not [p for p in spec["paths"] if "images" in p]
    banned = {"image", "images", "image_path", "thumbnail_url"}
    for name, schema in spec["components"]["schemas"].items():
        assert name != "ProductImage"
        assert not banned & set(schema.get("properties", {})), name
    assert "pillow" not in (ROOT / "backend/pyproject.toml").read_text(encoding="utf-8").lower()
    assert "s3_public_base_url" not in Settings.model_fields
    assert not (ROOT / "backend/app/images.py").exists()
    storage = (ROOT / "backend/app/storage.py").read_text(encoding="utf-8")
    assert "def put_catalog_object" not in storage and "def delete_catalog" not in storage


def test_a3_44_update_variant_matches_the_mock_and_is_documented() -> None:
    mock = create_app(mock=True).openapi()
    real = create_app(mock=False).openapi()
    path = "/api/products/{product_id}/variants/{variant_id}"
    assert real["paths"][path]["patch"]["x-permission"] == "any"
    assert mock["paths"][path]["patch"]["x-permission"] == "any"
    for url in ("/api/categories/{category_id}", "/api/products/{product_id}"):
        assert real["paths"][url]["patch"]["x-permission"] == "any"
        assert real["paths"][url]["delete"]["x-permission"] == "catalog.edit"
    types = (ROOT / "frontend/shared/src/api/schema.d.ts").read_text(encoding="utf-8")
    assert "update_variant" in types
    api_md = (ROOT / "docs/API.md").read_text(encoding="utf-8")
    for route in ("/categories/{id}", "/products/{id}", "/products/{id}/variants/{variant_id}"):
        assert f"PATCH `{route}`" in api_md, route
    client = TestClient(create_app(mock=True))
    url = f"/api/products/{uuid4()}/variants/{uuid4()}"
    forced = client.patch(url, json={}, headers={"X-Mock-Error": "in_use"})
    assert forced.status_code == 409 and forced.json()["error"]["code"] == "in_use"


def test_a3_44_the_mock_edits_like_the_real_routes() -> None:
    client = TestClient(create_app(mock=True))
    client.headers.update(auth_headers("sales"))
    product = data.PRODUCT_BY_SLUG["ss-304-elbow-90"]
    url = f"/api/products/{product.id}"
    assert client.patch(url, json={}).status_code == 400
    same = client.patch(url, json={"name": None})
    assert same.json()["name"] == product.name and same.json()["edited"] is False
    for body in ({"selling_unit": "sheet"}, {"category_id": str(uuid4())}):
        assert client.patch(url, json=body).status_code == 400, body
    size = f"{url}/variants/{product.variants[0].id}"
    assert client.patch(size, json={"label": None}).json()["label"] == product.variants[0].label
    assert client.patch(size, json={"default_rate_paise": 1}).json()["edited"] is True


def test_a3_45_the_dummy_catalog_content() -> None:
    raw = json.loads((ROOT / "backend/scripts/data/sample_catalog.json").read_text("utf-8"))
    assert raw["is_sample"] is True
    assert "DUMMY" in raw["notice"] and "SAMPLE" in raw["notice"]
    products = raw["products"]
    assert all(p["specs"]["sample"] and p["specs"]["dummy"] for p in products)
    assert {p["category"] for p in products} == {c["slug"] for c in raw["categories"]}
    assert len(raw["categories"]) == 14
    variants = [(p, v) for p in products for v in p["variants"]]
    for p, v in variants:
        for value in (p["default_rate_paise"], v["default_rate_paise"]):
            assert value is None or type(value) is int, p["slug"]
        assert v["approx_grams_per_unit"] is None or type(v["approx_grams_per_unit"]) is int
    pipe_lengths = {v["length_option"] for p, v in variants if p["category"] == "ss-pipes"}
    assert {"12ft", "20ft"} <= pipe_lengths
    sheets = [(p, v) for p, v in variants if p["selling_unit"] == "sheet"]
    assert {0.5, 1.0, 2.0, 6.0} <= {v["thickness_mm"] for _, v in sheets}
    assert len({p["finish"] for p, _ in sheets}) > 1
    slugs = [p["slug"] for p in products]
    assert len(set(slugs)) == len(slugs)
    for p in products:
        assert duplicate_labels([v["label"] for v in p["variants"]]) == [], p["slug"]
    for word in ("round-bar", "elbow", "pillar", "glass", "gate", "hpl", "buffing", "table"):
        assert any(word in s for s in slugs), word
    assert {"ss-304-elbow-90", "ss-304-round-pipe-mirror", "ss-304-sheet-2b"} <= set(slugs)
