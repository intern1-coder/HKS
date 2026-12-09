"""A3 unit cases: contract parity, catalog rules, no images in quotations or bills."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_a2_rules import MOCK_ONLY_PARAMS, OPERATIONS, _operations, _shape

from app.domain.catalog import VariantFields, duplicate_labels, variant_problems
from app.main import create_app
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
    "upload_product_image",
    "delete_product_image",
]
PUBLIC_CATALOG_OPERATIONS = ["get_public_catalog", "get_public_product"]


def test_a3_20_real_catalog_routes_have_the_contract_of_the_mock() -> None:
    mock, real = _operations(create_app(mock=True)), _operations(create_app(mock=False))
    names = CATALOG_OPERATIONS + PUBLIC_CATALOG_OPERATIONS
    assert len(names) == 13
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


def test_a3_28_real_app_lists_health_a2_and_a3_operations_only() -> None:
    real = _operations(create_app(mock=False))
    assert set(real) == {"health", *OPERATIONS, *CATALOG_OPERATIONS, *PUBLIC_CATALOG_OPERATIONS}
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
    assert count == 119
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


def _mpo() -> bytes:
    """A multi-picture JPEG, the kind many phone cameras write (Pillow reports format MPO)."""
    import io

    from PIL import Image

    base = Image.new("RGB", (640, 480), (20, 80, 160))
    second = Image.new("RGB", (320, 240), (160, 80, 20))
    buf = io.BytesIO()
    base.save(buf, "MPO", save_all=True, append_images=[second])
    return buf.getvalue()


def test_a3_30_multi_picture_jpeg_is_accepted() -> None:
    import io

    from PIL import Image

    from app.images import process_image

    raw = _mpo()
    with Image.open(io.BytesIO(raw)) as probe:
        assert probe.format == "MPO"
    out = process_image(raw)
    with Image.open(io.BytesIO(out)) as img:
        assert img.format == "JPEG"
        assert img.size == (640, 480)
    for fmt in ("JPEG", "PNG", "WEBP"):
        buf = io.BytesIO()
        Image.new("RGB", (2000, 1000), "blue").save(buf, fmt)
        with Image.open(io.BytesIO(process_image(buf.getvalue()))) as img:
            assert img.format == "JPEG" and img.size == (1600, 800)
