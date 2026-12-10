from typing import Annotated, Any
from uuid import UUID

from pydantic import Field, StringConstraints

from app.schemas.common import (
    LengthOption,
    Millimetres,
    Out,
    PageMeta,
    Paise,
    PricingBasis,
    Schema,
    SellingUnit,
    UtcDateTime,
)

# Whitespace is stripped before the length check: a blank name is a 400 naming the field.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Edited(Out):
    """Set by the API when somebody changes a row after it was created (D56)."""

    edited: bool = Field(description="True once the row was changed after creation")
    edited_at: UtcDateTime | None = Field(description="When it was last changed (UTC)")
    edited_by: UUID | None = Field(description="Who last changed it")


class Category(Edited):
    id: UUID
    parent_id: UUID | None
    name: str
    slug: str
    description: str
    sort_order: int
    is_published: bool


# Request rates are strict: 27050.0, "27050" and true are not money.
Rate = Annotated[Paise, Field(strict=True)]

# Bounds keep every value inside its database column and out of the 500 path.
SortOrder = Annotated[int, Field(ge=-1_000_000, le=1_000_000)]
SheetMm = Annotated[int, Field(gt=0, le=1_000_000, description="Whole millimetres")]
Grams = Annotated[int, Field(gt=0, le=10**9, description="Whole grams")]


class CategoryIn(Schema):
    name: Name
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    description: str = ""
    parent_id: UUID | None = None
    sort_order: SortOrder = 0
    is_published: bool = False


class CategoryPatch(Schema):
    name: Name | None = None
    description: str | None = None
    sort_order: SortOrder | None = None
    is_published: bool | None = None


class Variant(Edited):
    id: UUID
    label: str
    size_mm: Millimetres | None
    thickness_mm: Millimetres | None
    length_option: LengthOption | None
    sheet_width_mm: int | None
    sheet_length_mm: int | None
    default_rate_paise: Paise | None
    approx_grams_per_unit: int | None
    sort_order: int


class VariantIn(Schema):
    label: Name
    size_mm: Millimetres | None = None
    thickness_mm: Millimetres | None = None
    length_option: LengthOption | None = None
    sheet_width_mm: SheetMm | None = None
    sheet_length_mm: SheetMm | None = None
    default_rate_paise: Rate | None = None
    approx_grams_per_unit: Grams | None = None
    sort_order: SortOrder = 0


class ProductSummary(Edited):
    id: UUID
    category_id: UUID
    name: str
    slug: str
    grade: str | None
    finish: str | None
    selling_unit: SellingUnit
    pricing_basis: PricingBasis
    default_rate_paise: Paise | None
    is_published: bool
    is_active: bool
    variant_count: int


class Product(ProductSummary):
    description: str
    specs: dict[str, Any]
    variants: list[Variant]


class ProductIn(Schema):
    category_id: UUID
    name: Name
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    description: str = ""
    grade: str | None = None
    finish: str | None = None
    selling_unit: SellingUnit
    pricing_basis: PricingBasis
    default_rate_paise: Rate | None = None
    specs: dict[str, Any] = Field(default_factory=dict)
    is_published: bool = False
    variants: list[VariantIn] = Field(min_length=1)


class ProductPatch(Schema):
    """Send only what changes. `grade`, `finish` and `default_rate_paise` can be cleared with null;
    null for any other field changes nothing."""

    name: Name | None = None
    description: str | None = None
    grade: str | None = None
    finish: str | None = None
    category_id: UUID | None = None
    selling_unit: SellingUnit | None = None
    pricing_basis: PricingBasis | None = None
    default_rate_paise: Rate | None = None
    specs: dict[str, Any] | None = None
    is_published: bool | None = None
    is_active: bool | None = None


class VariantPatch(Schema):
    """Send only what changes. Every size, rate and weight field can be cleared with null (as far
    as the product's unit allows); null for `label` or `sort_order` changes nothing."""

    label: Name | None = None
    size_mm: Millimetres | None = None
    thickness_mm: Millimetres | None = None
    length_option: LengthOption | None = None
    sheet_width_mm: SheetMm | None = None
    sheet_length_mm: SheetMm | None = None
    default_rate_paise: Rate | None = None
    approx_grams_per_unit: Grams | None = None
    sort_order: SortOrder | None = None


class ProductPage(PageMeta):
    items: list[ProductSummary]


# Public (website): never any rate or price field.
class PublicVariant(Out):
    label: str
    size_mm: Millimetres | None
    thickness_mm: Millimetres | None
    length_option: LengthOption | None


class PublicProduct(Out):
    slug: str
    name: str
    description: str
    category_slug: str
    grade: str | None
    finish: str | None
    selling_unit: SellingUnit
    variants: list[PublicVariant]


class PublicCategory(Out):
    slug: str
    name: str
    description: str
    sort_order: int
    products: list[PublicProduct]


class PublicCatalog(Out):
    categories: list[PublicCategory]
