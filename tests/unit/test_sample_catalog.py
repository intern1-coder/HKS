"""The SAMPLE seed catalog follows the data rules (D38 placeholder; docs/PRODUCT_CATALOG.md)."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.seed_catalog import SAMPLE_CATALOG_PATH, load_catalog

TAXONOMY = {
    "ss-pipes", "ss-rods-bars", "ss-sheets-plates", "ss-coils-strips", "ss-structural",
    "ss-pipe-fittings", "railing-fittings", "railing-pillars", "glass-railings",
    "ss-gates-grills", "hpl-sheets", "ss-furniture", "services", "accessories",
}  # fmt: skip


def test_sample_catalog_is_valid_and_labelled() -> None:
    cat = load_catalog()
    assert cat.is_sample is True
    assert "DUMMY" in cat.notice and "SAMPLE" in cat.notice and "D38" in cat.notice
    assert all(p.specs["dummy"] is True for p in cat.products)
    assert {c.slug for c in cat.categories} == TAXONOMY
    assert len(cat.products) >= 30


def test_every_category_has_products() -> None:
    cat = load_catalog()
    used = {p.category for p in cat.products}
    assert used == TAXONOMY


def test_pipe_weight_estimate_matches_formula() -> None:
    # 1" (25.4 mm) OD x 1.2 mm x 20 ft (6.096 m): (25.4-1.2)*1.2*0.02491 kg/m * 6.096 = 4.410 kg
    cat = load_catalog()
    pipe = next(p for p in cat.products if p.slug == "ss-304-round-pipe-mirror")
    v = next(v for v in pipe.variants if v.label == '1" OD x 1.2 mm x 20 ft')
    assert v.approx_grams_per_unit == 4410
    assert pipe.default_rate_paise == 26000  # Rs 260.00 per kg, sample


def test_sheet_weight_estimate_matches_formula() -> None:
    # 8 x 4 ft (2438 x 1219 mm) x 1.0 mm x 7.93 g/cm3 = 23.567 kg
    cat = load_catalog()
    sheet = next(p for p in cat.products if p.slug == "ss-304-sheet-2b")
    v = next(v for v in sheet.variants if v.thickness_mm == 1.0)
    assert v.approx_grams_per_unit == 23567


def _write(tmp_path: Path, data: dict[str, object]) -> Path:
    p = tmp_path / "catalog.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def _raw() -> dict[str, object]:
    return json.loads(SAMPLE_CATALOG_PATH.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def test_rejects_float_rate(tmp_path: Path) -> None:
    data = _raw()
    data["products"][0]["default_rate_paise"] = 260.5  # type: ignore[index]
    with pytest.raises(ValidationError):
        load_catalog(_write(tmp_path, data))


def test_rejects_pipe_without_length(tmp_path: Path) -> None:
    data = _raw()
    data["products"][0]["variants"][0]["length_option"] = None  # type: ignore[index]
    with pytest.raises(ValidationError, match="length_option"):
        load_catalog(_write(tmp_path, data))


def test_rejects_unknown_unit(tmp_path: Path) -> None:
    data = _raw()
    data["products"][0]["selling_unit"] = "ft"  # type: ignore[index]
    with pytest.raises(ValidationError):
        load_catalog(_write(tmp_path, data))


def test_rejects_sample_product_without_flag(tmp_path: Path) -> None:
    data = _raw()
    data["products"][0]["specs"] = {}  # type: ignore[index]
    with pytest.raises(ValidationError, match="specs.sample"):
        load_catalog(_write(tmp_path, data))
