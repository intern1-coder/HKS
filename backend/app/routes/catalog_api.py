"""Real catalog (A3): categories, products, variants and rates.

Same contract as the mock in `catalog.py` (a test compares the two). Any signed-in user may read and
edit (D56); creating and deleting need `catalog.edit`. Money is whole paise, sizes are decimal
strings. Every change to an existing row stores `edited`, `edited_at` and `edited_by`.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import Text, cast, exists, func, or_, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.domain.catalog import VariantFields, duplicate_labels, variant_problems
from app.errors import ApiError
from app.models import Category as CategoryRow
from app.models import Product as ProductRow
from app.models import ProductVariant as VariantRow
from app.routes.deps import current_user, endpoint
from app.schemas.catalog import (
    Category,
    CategoryIn,
    CategoryPatch,
    Product,
    ProductIn,
    ProductPage,
    ProductPatch,
    ProductSummary,
    Variant,
    VariantIn,
    VariantPatch,
)

router = APIRouter(tags=["catalog"])


def fmt_mm(value: Decimal | None) -> str | None:
    """Millimetres as a decimal string without trailing zeros: 1.20 -> "1.2", 50.00 -> "50"."""
    return None if value is None else format(value.normalize(), "f")


def _mm(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _invalid(fields: list[dict[str, str]]) -> ApiError:
    return ApiError(400, "validation_failed", "The request is not valid", {"fields": fields})


REFUSED_BY_DATABASE = "The database refused a value (for example a NUL character)"


def _refused() -> ApiError:
    return _invalid([{"field": "body", "message": REFUSED_BY_DATABASE}])


def _unique_violation(err: IntegrityError, constraint: str) -> bool:
    return constraint in str(err.orig)


def category_out(row: CategoryRow) -> Category:
    return Category(
        id=row.id,
        parent_id=row.parent_id,
        name=row.name,
        slug=row.slug,
        description=row.description,
        sort_order=row.sort_order,
        is_published=row.is_published,
        edited=row.edited,
        edited_at=row.edited_at,
        edited_by=row.edited_by,
    )


def variant_out(row: VariantRow) -> Variant:
    return Variant(
        id=row.id,
        label=row.label,
        size_mm=fmt_mm(row.size_mm),
        thickness_mm=fmt_mm(row.thickness_mm),
        length_option=row.length_option,
        sheet_width_mm=row.sheet_width_mm,
        sheet_length_mm=row.sheet_length_mm,
        default_rate_paise=row.default_rate_paise,
        approx_grams_per_unit=row.approx_grams_per_unit,
        sort_order=row.sort_order,
        edited=row.edited,
        edited_at=row.edited_at,
        edited_by=row.edited_by,
    )


def summary_out(row: ProductRow, variant_count: int) -> ProductSummary:
    return ProductSummary(
        id=row.id,
        category_id=row.category_id,
        name=row.name,
        slug=row.slug,
        grade=row.grade,
        finish=row.finish,
        selling_unit=row.selling_unit,
        pricing_basis=row.pricing_basis,
        default_rate_paise=row.default_rate_paise,
        is_published=row.is_published,
        is_active=row.is_active,
        variant_count=variant_count,
        edited=row.edited,
        edited_at=row.edited_at,
        edited_by=row.edited_by,
    )


async def _variants(db: AsyncSession, product_id: UUID) -> list[VariantRow]:
    return list(
        (
            await db.execute(
                select(VariantRow)
                .where(VariantRow.product_id == product_id)
                .order_by(VariantRow.sort_order, VariantRow.label, VariantRow.id)
                .execution_options(populate_existing=True)
            )
        ).scalars()
    )


async def product_detail(db: AsyncSession, row: ProductRow) -> Product:
    variants = await _variants(db, row.id)
    base = summary_out(row, len(variants))
    return Product(
        **base.model_dump(),
        description=row.description,
        specs=row.specs,
        variants=[variant_out(v) for v in variants],
    )


async def _get_product(db: AsyncSession, product_id: UUID) -> ProductRow:
    row = await db.get(ProductRow, product_id)
    if row is None:
        raise ApiError(404, "not_found", "Product not found")
    return row


# ---- editing helpers -----------------------------------------------------------------------------


def _changed(row: Any, changes: dict[str, Any]) -> bool:
    """Apply the values that differ from the row; True when at least one really changed."""
    changed = False
    for field, value in changes.items():
        if getattr(row, field) != value:
            setattr(row, field, value)
            changed = True
    return changed


def _mark_edited(row: Any, request: Request) -> None:
    row.edited = True
    row.edited_at = datetime.now(UTC)
    row.edited_by = current_user(request).id


def _require_something(fields_set: set[str]) -> None:
    if not fields_set:
        raise _invalid([{"field": "body", "message": "Nothing to change: send at least one field"}])


def _clean(body_fields: dict[str, Any], clearable: set[str]) -> dict[str, Any]:
    """Drop `null` for the fields that cannot be cleared (it means "no change")."""
    return {k: v for k, v in body_fields.items() if v is not None or k in clearable}


async def _lock(db: AsyncSession, model: Any, row_id: UUID) -> Any:
    """The row, locked and re-read: a copy the guard or an earlier statement loaded may be stale."""
    return (
        await db.execute(
            select(model)
            .where(model.id == row_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


# ---- categories ---------------------------------------------------------------------------------


@endpoint(
    router,
    "GET",
    "/categories",
    perm="any",
    response_model=list[Category],
    operation_id="list_categories",
    real=True,
)
async def list_categories(db: Annotated[AsyncSession, Depends(get_session)]) -> list[Category]:
    """All categories, published or not, in display order."""
    rows = await db.execute(
        select(CategoryRow).order_by(CategoryRow.sort_order, CategoryRow.name, CategoryRow.id)
    )
    return [category_out(r) for r in rows.scalars()]


@endpoint(
    router,
    "POST",
    "/categories",
    perm="catalog.edit",
    status_code=201,
    response_model=Category,
    operation_id="create_category",
    real=True,
)
async def create_category(
    body: CategoryIn, db: Annotated[AsyncSession, Depends(get_session)]
) -> Category:
    if body.parent_id is not None and await db.get(CategoryRow, body.parent_id) is None:
        raise _invalid([{"field": "parent_id", "message": "Category not found"}])
    row = CategoryRow(
        parent_id=body.parent_id,
        name=body.name,
        slug=body.slug,
        description=body.description,
        sort_order=body.sort_order,
        is_published=body.is_published,
    )
    db.add(row)
    try:
        await db.commit()
    except IntegrityError as err:
        await db.rollback()
        if _unique_violation(err, "uq_categories_slug"):
            raise _invalid([{"field": "slug", "message": "Already in use"}]) from None
        raise
    except DataError:
        await db.rollback()
        raise _refused() from None
    return category_out(row)


@endpoint(
    router,
    "PATCH",
    "/categories/{category_id}",
    perm="any",
    response_model=Category,
    operation_id="update_category",
    real=True,
)
async def update_category(
    category_id: UUID,
    body: CategoryPatch,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Category:
    """Edit a category (every signed-in user, D56). A real change flags it `edited`."""
    row = await _lock(db, CategoryRow, category_id)
    if row is None:
        raise ApiError(404, "not_found", "Category not found")
    _require_something(body.model_fields_set)
    changes = _clean({f: getattr(body, f) for f in body.model_fields_set}, clearable=set())
    if _changed(row, changes):
        _mark_edited(row, request)
    try:
        await db.commit()
    except (DataError, IntegrityError):
        await db.rollback()
        raise _refused() from None
    return category_out(row)


@endpoint(
    router,
    "DELETE",
    "/categories/{category_id}",
    perm="catalog.edit",
    status_code=204,
    errors=(409,),
    operation_id="delete_category",
    real=True,
)
async def delete_category(
    category_id: UUID, db: Annotated[AsyncSession, Depends(get_session)]
) -> Response:
    """Delete an empty category. One with products or sub-categories is 409 `in_use`."""
    row = await db.get(CategoryRow, category_id)
    if row is None:
        raise ApiError(404, "not_found", "Category not found")
    cid = row.id  # a rollback expires `row`; an async session cannot reload it lazily

    async def counts() -> dict[str, int]:
        products = await db.scalar(
            select(func.count()).select_from(ProductRow).where(ProductRow.category_id == cid)
        )
        children = await db.scalar(
            select(func.count()).select_from(CategoryRow).where(CategoryRow.parent_id == cid)
        )
        return {"products": products or 0, "children": children or 0}

    def refuse(found: dict[str, int]) -> ApiError:
        return ApiError(409, "in_use", "This category still has products or sub-categories", found)

    found = await counts()
    if found["products"] or found["children"]:
        raise refuse(found)
    try:
        await db.delete(row)
        await db.commit()
    except IntegrityError:  # a product was added at the same moment: the foreign key refuses
        await db.rollback()
        raise refuse(await counts()) from None
    return Response(status_code=204)


# ---- products ------------------------------------------------------------------------------------


def _like(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@endpoint(
    router,
    "GET",
    "/products",
    perm="any",
    response_model=ProductPage,
    operation_id="list_products",
    real=True,
)
async def list_products(
    db: Annotated[AsyncSession, Depends(get_session)],
    category: Annotated[UUID | None, Query(description="Category id")] = None,
    q: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Search in name, grade, finish, variant label and sizes",
        ),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ProductPage:
    """Search products, with rates. Includes unpublished and inactive ones (check the flags)."""
    where: list[Any] = []
    if category is not None:
        where.append(ProductRow.category_id == category)
    needle = (q or "").strip()
    if needle:
        pattern = _like(needle)
        in_variant = exists().where(
            VariantRow.product_id == ProductRow.id,
            or_(
                VariantRow.label.ilike(pattern, escape="\\"),
                cast(VariantRow.size_mm, Text).ilike(pattern, escape="\\"),
                cast(VariantRow.thickness_mm, Text).ilike(pattern, escape="\\"),
            ),
        )
        where.append(
            or_(
                ProductRow.name.ilike(pattern, escape="\\"),
                ProductRow.grade.ilike(pattern, escape="\\"),
                ProductRow.finish.ilike(pattern, escape="\\"),
                in_variant,
            )
        )
    total = await db.scalar(select(func.count()).select_from(ProductRow).where(*where)) or 0
    variant_count = (
        select(func.count())
        .select_from(VariantRow)
        .where(VariantRow.product_id == ProductRow.id)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(ProductRow, variant_count)
        .where(*where)
        .order_by(ProductRow.name, ProductRow.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    items = [summary_out(p, int(n)) for p, n in rows.all()]
    return ProductPage(items=items, page=page, page_size=page_size, total=total)


@endpoint(
    router,
    "GET",
    "/products/{product_id}",
    perm="any",
    response_model=Product,
    operation_id="get_product",
    real=True,
)
async def get_product(
    product_id: UUID, db: Annotated[AsyncSession, Depends(get_session)]
) -> Product:
    """One product with variants and rates."""
    return await product_detail(db, await _get_product(db, product_id))


def _variant_fields(v: VariantIn | Variant) -> VariantFields:
    return VariantFields(
        label=v.label,
        size_mm=_mm(v.size_mm),
        thickness_mm=_mm(v.thickness_mm),
        length_option=v.length_option,
        sheet_width_mm=v.sheet_width_mm,
        sheet_length_mm=v.sheet_length_mm,
        approx_grams_per_unit=v.approx_grams_per_unit,
    )


def _row_fields(v: VariantRow) -> VariantFields:
    return VariantFields(
        label=v.label,
        size_mm=v.size_mm,
        thickness_mm=v.thickness_mm,
        length_option=v.length_option,
        sheet_width_mm=v.sheet_width_mm,
        sheet_length_mm=v.sheet_length_mm,
        approx_grams_per_unit=v.approx_grams_per_unit,
    )


@endpoint(
    router,
    "POST",
    "/products",
    perm="catalog.edit",
    status_code=201,
    response_model=Product,
    operation_id="create_product",
    real=True,
)
async def create_product(
    body: ProductIn, db: Annotated[AsyncSession, Depends(get_session)]
) -> Product:
    fields: list[dict[str, str]] = []
    if await db.get(CategoryRow, body.category_id) is None:
        fields.append({"field": "category_id", "message": "Category not found"})
    for i, v in enumerate(body.variants):
        for name, reason in variant_problems(
            body.selling_unit, body.pricing_basis, _variant_fields(v)
        ):
            fields.append({"field": f"variants.{i}.{name}", "message": reason})
    for i in duplicate_labels([v.label for v in body.variants]):
        fields.append({"field": f"variants.{i}.label", "message": "Already used by another size"})
    if fields:
        raise _invalid(fields)
    row = ProductRow(
        category_id=body.category_id,
        name=body.name,
        slug=body.slug,
        description=body.description,
        grade=body.grade,
        finish=body.finish,
        selling_unit=body.selling_unit,
        pricing_basis=body.pricing_basis,
        default_rate_paise=body.default_rate_paise,
        specs=body.specs,
        is_published=body.is_published,
    )
    db.add(row)
    try:
        await db.flush()  # the slug is checked here
    except IntegrityError as err:
        await db.rollback()
        if _unique_violation(err, "uq_products_slug"):
            raise _invalid([{"field": "slug", "message": "Already in use"}]) from None
        raise
    except DataError:
        await db.rollback()
        raise _refused() from None
    for v in body.variants:
        db.add(
            VariantRow(
                product_id=row.id,
                label=v.label,
                size_mm=_mm(v.size_mm),
                thickness_mm=_mm(v.thickness_mm),
                length_option=v.length_option,
                sheet_width_mm=v.sheet_width_mm,
                sheet_length_mm=v.sheet_length_mm,
                default_rate_paise=v.default_rate_paise,
                approx_grams_per_unit=v.approx_grams_per_unit,
                sort_order=v.sort_order,
            )
        )
    try:
        await db.commit()
    except IntegrityError as err:
        await db.rollback()
        if _unique_violation(err, "uq_products_slug"):
            raise _invalid([{"field": "slug", "message": "Already in use"}]) from None
        raise
    except DataError:
        await db.rollback()
        raise _refused() from None
    return await product_detail(db, row)


PRODUCT_CLEARABLE = {"grade", "finish", "default_rate_paise"}


@endpoint(
    router,
    "PATCH",
    "/products/{product_id}",
    perm="any",
    response_model=Product,
    operation_id="update_product",
    real=True,
)
async def update_product(
    product_id: UUID,
    body: ProductPatch,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Product:
    """Edit a product (every signed-in user, D56). A real change flags it `edited`. Changing the
    selling unit or pricing basis is refused while a variant would no longer fit."""
    row = await _lock(db, ProductRow, product_id)
    if row is None:
        raise ApiError(404, "not_found", "Product not found")
    _require_something(body.model_fields_set)
    changes = _clean({f: getattr(body, f) for f in body.model_fields_set}, PRODUCT_CLEARABLE)
    fields: list[dict[str, str]] = []
    new_category = changes.get("category_id")
    if (
        new_category is not None
        and new_category != row.category_id
        and await db.get(CategoryRow, new_category) is None
    ):
        fields.append({"field": "category_id", "message": "Category not found"})
    unit = changes.get("selling_unit", row.selling_unit)
    basis = changes.get("pricing_basis", row.pricing_basis)
    if unit != row.selling_unit or basis != row.pricing_basis:
        misfits = [
            v for v in await _variants(db, row.id) if variant_problems(unit, basis, _row_fields(v))
        ]
        if misfits:
            reason = (
                f"{len(misfits)} size(s) would no longer fit: change them first "
                "(length, sheet sizes or weight per piece)"
            )
            for name in ("selling_unit", "pricing_basis"):
                if name in changes and changes[name] != getattr(row, name):
                    fields.append({"field": name, "message": reason})
    if fields:
        raise _invalid(fields)
    if _changed(row, changes):
        _mark_edited(row, request)
    try:
        await db.commit()
    except IntegrityError as err:  # the new category was deleted at the same moment
        await db.rollback()
        if _unique_violation(err, "fk_products_category_id_categories"):
            raise _invalid([{"field": "category_id", "message": "Category not found"}]) from None
        raise _refused() from None
    except DataError:
        await db.rollback()
        raise _refused() from None
    return await product_detail(db, row)


@endpoint(
    router,
    "DELETE",
    "/products/{product_id}",
    perm="catalog.edit",
    status_code=204,
    operation_id="delete_product",
    real=True,
)
async def delete_product(
    product_id: UUID, db: Annotated[AsyncSession, Depends(get_session)]
) -> Response:
    """Delete a product with its variants."""
    row = await _get_product(db, product_id)
    await db.delete(row)
    await db.commit()
    return Response(status_code=204)


# ---- variants ------------------------------------------------------------------------------------

VARIANT_CLEARABLE = {
    "size_mm",
    "thickness_mm",
    "length_option",
    "sheet_width_mm",
    "sheet_length_mm",
    "default_rate_paise",
    "approx_grams_per_unit",
}
DECIMAL_FIELDS = {"size_mm", "thickness_mm"}


@endpoint(
    router,
    "PATCH",
    "/products/{product_id}/variants/{variant_id}",
    perm="any",
    response_model=Variant,
    operation_id="update_variant",
    real=True,
)
async def update_variant(
    product_id: UUID,
    variant_id: UUID,
    body: VariantPatch,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Variant:
    """Change one size or its rate (every signed-in user, D56). A real change flags the variant
    `edited`; the product is not flagged. The size must still fit the product's unit."""
    # Lock the product first (always in this order) so two edits of one product's sizes
    # cannot both pass the "label is unique" check.
    product = await _lock(db, ProductRow, product_id)
    if product is None:
        raise ApiError(404, "not_found", "Product not found")
    row = await _lock(db, VariantRow, variant_id)
    if row is None or row.product_id != product_id:
        raise ApiError(404, "not_found", "Variant not found")
    _require_something(body.model_fields_set)
    changes = _clean({f: getattr(body, f) for f in body.model_fields_set}, VARIANT_CLEARABLE)
    for name in DECIMAL_FIELDS & changes.keys():
        changes[name] = _mm(changes[name])

    def after(field: str) -> Any:
        return changes[field] if field in changes else getattr(row, field)

    probe = VariantFields(
        label=after("label"),
        size_mm=after("size_mm"),
        thickness_mm=after("thickness_mm"),
        length_option=after("length_option"),
        sheet_width_mm=after("sheet_width_mm"),
        sheet_length_mm=after("sheet_length_mm"),
        approx_grams_per_unit=after("approx_grams_per_unit"),
    )
    fields = [
        {"field": name, "message": reason}
        for name, reason in variant_problems(product.selling_unit, product.pricing_basis, probe)
    ]
    if "label" in changes:
        siblings = [v.label for v in await _variants(db, product_id) if v.id != variant_id]
        if duplicate_labels([*siblings, changes["label"]]) == [len(siblings)]:
            fields.append({"field": "label", "message": "Already used by another size"})
    if fields:
        raise _invalid(fields)
    if _changed(row, changes):
        _mark_edited(row, request)
    try:
        await db.commit()
    except (DataError, IntegrityError):
        await db.rollback()
        raise _refused() from None
    return variant_out(row)
