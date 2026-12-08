"""Load and validate the catalog seed file (local and preview data only).

The file in scripts/data/sample_catalog.json is SAMPLE placeholder data until the owner's item
list arrives (decision D38). Milestone A3 inserts it into the categories, products and
product_variants tables; this module only checks that it follows the rules in docs/DATABASE.md
and docs/BUSINESS_RULES.md (integer paise, integer grams, allowed units).
"""

import json
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

SAMPLE_CATALOG_PATH = (
    Path(__file__).resolve().parent.parent / "scripts" / "data" / "sample_catalog.json"
)

SellingUnit = Literal["pcs", "sheet", "length", "kg", "sqft", "rft", "job"]
PricingBasis = Literal["per_unit", "per_kg"]
LengthOption = Literal["12ft", "20ft"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SeedCategory(_Strict):
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    name: str = Field(min_length=1)
    description: str
    sort_order: StrictInt
    is_published: StrictBool


class SeedVariant(_Strict):
    label: str = Field(min_length=1)
    size_mm: float | None
    thickness_mm: float | None
    length_option: LengthOption | None
    sheet_width_mm: StrictInt | None
    sheet_length_mm: StrictInt | None
    default_rate_paise: StrictInt | None = Field(default=None, gt=0)
    approx_grams_per_unit: StrictInt | None = Field(default=None, gt=0)
    sort_order: StrictInt


class SeedProduct(_Strict):
    category: str
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    name: str = Field(min_length=1)
    description: str
    grade: str | None
    finish: str | None
    selling_unit: SellingUnit
    pricing_basis: PricingBasis
    default_rate_paise: StrictInt | None = Field(default=None, gt=0)
    specs: dict[str, Any]
    is_published: StrictBool
    variants: list[SeedVariant] = Field(min_length=1)

    @model_validator(mode="after")
    def _unit_rules(self) -> Self:
        for v in self.variants:
            where = f"{self.slug} / {v.label}"
            if self.selling_unit == "length" and v.length_option is None:
                raise ValueError(
                    f"{where}: pipes, rods and sections need length_option 12ft or 20ft"
                )
            if self.selling_unit != "length" and v.length_option is not None:
                raise ValueError(f"{where}: length_option is only for selling_unit 'length'")
            if self.selling_unit == "sheet" and not (
                v.sheet_width_mm and v.sheet_length_mm and v.thickness_mm
            ):
                raise ValueError(f"{where}: sheets need width, length and thickness")
            if self.pricing_basis == "per_kg" and self.selling_unit not in ("kg",):
                if v.approx_grams_per_unit is None:
                    raise ValueError(f"{where}: per_kg items sold by count need approx grams")
            if self.default_rate_paise is None and v.default_rate_paise is None:
                raise ValueError(f"{where}: needs a sample rate on the product or the variant")
        return self


class SeedCatalog(_Strict):
    is_sample: StrictBool
    notice: str
    version: StrictInt
    money: str
    weight: str
    categories: list[SeedCategory] = Field(min_length=1)
    products: list[SeedProduct] = Field(min_length=1)

    @model_validator(mode="after")
    def _references(self) -> Self:
        cat_slugs = [c.slug for c in self.categories]
        if len(set(cat_slugs)) != len(cat_slugs):
            raise ValueError("duplicate category slug")
        prod_slugs = [p.slug for p in self.products]
        if len(set(prod_slugs)) != len(prod_slugs):
            raise ValueError("duplicate product slug")
        for p in self.products:
            if p.category not in cat_slugs:
                raise ValueError(f"{p.slug}: unknown category {p.category}")
        if self.is_sample:
            if "SAMPLE" not in self.notice:
                raise ValueError("a sample catalog must say SAMPLE in its notice")
            if not all(p.specs.get("sample") is True for p in self.products):
                raise ValueError("every product in a sample catalog needs specs.sample = true")
        return self


def load_catalog(path: Path = SAMPLE_CATALOG_PATH) -> SeedCatalog:
    with path.open(encoding="utf-8") as f:
        return SeedCatalog.model_validate(json.load(f))
