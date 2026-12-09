"""Load and validate the catalog seed file (local and preview data only).

The file in scripts/data/sample_catalog.json is SAMPLE placeholder data until the owner's item
list arrives (decision D38). Milestone A3 inserts it into the categories, products and
product_variants tables; this module only checks that it follows the rules in docs/DATABASE.md
and docs/BUSINESS_RULES.md (integer paise, integer grams, allowed units).
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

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


async def insert_catalog(db: "AsyncSession", catalog: SeedCatalog) -> dict[str, int]:
    """Insert what is missing (matched by slug) and leave existing rows alone. Local and test only.

    Returns how many categories, products and variants were created. Rates stay integer paise and
    sizes become decimals via their text form, so 19.05 is stored as 19.05.
    """
    from decimal import Decimal

    from sqlalchemy import select

    from app.models import Category, Product, ProductVariant

    made = {"categories": 0, "products": 0, "variants": 0}
    ids: dict[str, Any] = {
        slug: cid for slug, cid in (await db.execute(select(Category.slug, Category.id))).all()
    }
    for c in catalog.categories:
        if c.slug in ids:
            continue
        row = Category(
            name=c.name,
            slug=c.slug,
            description=c.description,
            sort_order=c.sort_order,
            is_published=c.is_published,
        )
        db.add(row)
        await db.flush()
        ids[c.slug] = row.id
        made["categories"] += 1
    existing = set((await db.execute(select(Product.slug))).scalars())
    for p in catalog.products:
        if p.slug in existing:
            continue
        product = Product(
            category_id=ids[p.category],
            name=p.name,
            slug=p.slug,
            description=p.description,
            grade=p.grade,
            finish=p.finish,
            selling_unit=p.selling_unit,
            pricing_basis=p.pricing_basis,
            default_rate_paise=p.default_rate_paise,
            specs=p.specs,
            is_published=p.is_published,
        )
        db.add(product)
        await db.flush()
        made["products"] += 1
        for v in p.variants:
            db.add(
                ProductVariant(
                    product_id=product.id,
                    label=v.label,
                    size_mm=None if v.size_mm is None else Decimal(str(v.size_mm)),
                    thickness_mm=None if v.thickness_mm is None else Decimal(str(v.thickness_mm)),
                    length_option=v.length_option,
                    sheet_width_mm=v.sheet_width_mm,
                    sheet_length_mm=v.sheet_length_mm,
                    default_rate_paise=v.default_rate_paise,
                    approx_grams_per_unit=v.approx_grams_per_unit,
                    sort_order=v.sort_order,
                )
            )
            made["variants"] += 1
    await db.commit()
    return made
