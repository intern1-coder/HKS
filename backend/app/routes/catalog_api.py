"""Real catalog (A3): categories, products, variants, rates and product images.

Same contract as the mock in `catalog.py` (a test compares the two). Any signed-in user may read;
writes need `catalog.edit`. Money is whole paise, sizes are decimal strings, image bytes live in S3.
"""

import asyncio
import logging
import uuid
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy import Text, cast, exists, func, or_, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import app.storage as storage
from app.db import get_session
from app.domain.catalog import VariantFields, duplicate_labels, variant_problems
from app.errors import ApiError
from app.images import MAX_UPLOAD_BYTES, ImageRejected, process_image
from app.models import Category as CategoryRow
from app.models import Product as ProductRow
from app.models import ProductImage as ImageRow
from app.models import ProductVariant as VariantRow
from app.routes.deps import endpoint
from app.schemas.catalog import (
    Category,
    CategoryIn,
    CategoryPatch,
    Product,
    ProductImage,
    ProductIn,
    ProductPage,
    ProductPatch,
    ProductSummary,
    Variant,
    VariantIn,
)

log = logging.getLogger(__name__)
router = APIRouter(tags=["catalog"])


def fmt_mm(value: Decimal | None) -> str | None:
    """Millimetres as a decimal string without trailing zeros: 1.20 -> "1.2", 50.00 -> "50"."""
    return None if value is None else format(value.normalize(), "f")


def _mm(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _invalid(fields: list[dict[str, str]]) -> ApiError:
    return ApiError(400, "validation_failed", "The request is not valid", {"fields": fields})


def category_out(row: CategoryRow) -> Category:
    return Category(
        id=row.id,
        parent_id=row.parent_id,
        name=row.name,
        slug=row.slug,
        description=row.description,
        image_path=row.image_path,
        sort_order=row.sort_order,
        is_published=row.is_published,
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
    )


def image_out(row: ImageRow) -> ProductImage:
    return ProductImage(
        id=row.id,
        url=storage.catalog_url(row.storage_path),
        alt_text=row.alt_text,
        sort_order=row.sort_order,
    )


def summary_out(row: ProductRow, variant_count: int, thumb: str | None) -> ProductSummary:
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
        thumbnail_url=None if thumb is None else storage.catalog_url(thumb),
        variant_count=variant_count,
    )


async def _variants(db: AsyncSession, product_id: UUID) -> list[VariantRow]:
    return list(
        (
            await db.execute(
                select(VariantRow)
                .where(VariantRow.product_id == product_id)
                .order_by(VariantRow.sort_order, VariantRow.label, VariantRow.id)
            )
        ).scalars()
    )


async def _images(db: AsyncSession, product_id: UUID) -> list[ImageRow]:
    return list(
        (
            await db.execute(
                select(ImageRow)
                .where(ImageRow.product_id == product_id)
                .order_by(ImageRow.sort_order, ImageRow.created_at, ImageRow.id)
            )
        ).scalars()
    )


async def product_detail(db: AsyncSession, row: ProductRow) -> Product:
    variants = await _variants(db, row.id)
    images = await _images(db, row.id)
    base = summary_out(row, len(variants), images[0].storage_path if images else None)
    return Product(
        **base.model_dump(),
        description=row.description,
        specs=row.specs,
        variants=[variant_out(v) for v in variants],
        images=[image_out(i) for i in images],
    )


async def _get_product(db: AsyncSession, product_id: UUID) -> ProductRow:
    row = await db.get(ProductRow, product_id)
    if row is None:
        raise ApiError(404, "not_found", "Product not found")
    return row


REFUSED_BY_DATABASE = "The database refused a value (for example a NUL character)"


def _refused() -> ApiError:
    return _invalid([{"field": "body", "message": REFUSED_BY_DATABASE}])


def _unique_violation(err: IntegrityError, constraint: str) -> bool:
    return constraint in str(err.orig)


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
    perm="catalog.edit",
    response_model=Category,
    operation_id="update_category",
    real=True,
)
async def update_category(
    category_id: UUID, body: CategoryPatch, db: Annotated[AsyncSession, Depends(get_session)]
) -> Category:
    row = await db.get(CategoryRow, category_id)
    if row is None:
        raise ApiError(404, "not_found", "Category not found")
    for field in body.model_fields_set:
        value = getattr(body, field)
        if value is None and field != "description":
            continue  # name, sort order and publishing cannot be cleared
        setattr(row, field, value)
    try:
        await db.commit()
    except DataError:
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


# ---- products -----------------------------------------------------------------------------------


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
    thumb = (
        select(ImageRow.storage_path)
        .where(ImageRow.product_id == ProductRow.id)
        .order_by(ImageRow.sort_order, ImageRow.created_at, ImageRow.id)
        .limit(1)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(ProductRow, variant_count, thumb)
        .where(*where)
        .order_by(ProductRow.name, ProductRow.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    items = [summary_out(p, int(n), t) for p, n, t in rows.all()]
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
    """One product with variants, images and rates."""
    return await product_detail(db, await _get_product(db, product_id))


def _variant_fields(v: VariantIn) -> VariantFields:
    return VariantFields(
        label=v.label,
        size_mm=_mm(v.size_mm),
        thickness_mm=_mm(v.thickness_mm),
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


@endpoint(
    router,
    "PATCH",
    "/products/{product_id}",
    perm="catalog.edit",
    response_model=Product,
    operation_id="update_product",
    real=True,
)
async def update_product(
    product_id: UUID, body: ProductPatch, db: Annotated[AsyncSession, Depends(get_session)]
) -> Product:
    row = await _get_product(db, product_id)
    for field in body.model_fields_set:
        value = getattr(body, field)
        if value is None and field in ("name", "is_published", "is_active", "description"):
            continue  # these cannot be cleared; grade, finish and the rate can
        setattr(row, field, value)
    try:
        await db.commit()
    except DataError:
        await db.rollback()
        raise _refused() from None
    return await product_detail(db, row)


async def _remove_objects(keys: list[str]) -> None:
    """Best effort after the database change: an object left behind is only wasted space."""
    try:
        await asyncio.to_thread(storage.delete_catalog_objects, keys)
    except Exception:
        log.exception("could not delete %d catalog image object(s)", len(keys))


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
    """Delete a product with its variants and images (including the stored files)."""
    row = await _get_product(db, product_id)
    keys = [i.storage_path for i in await _images(db, product_id)]
    await db.delete(row)
    await db.commit()
    await _remove_objects(keys)
    return Response(status_code=204)


# ---- images -------------------------------------------------------------------------------------


@endpoint(
    router,
    "POST",
    "/products/{product_id}/images",
    perm="catalog.edit",
    status_code=201,
    response_model=ProductImage,
    operation_id="upload_product_image",
    real=True,
)
async def upload_product_image(
    product_id: UUID,
    file: Annotated[UploadFile, File()],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> ProductImage:
    """Multipart upload. Resized to 1600 px, re-encoded as JPEG without metadata, stored in S3."""
    product = await _get_product(db, product_id)
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        data = await asyncio.to_thread(process_image, raw)
    except ImageRejected as err:
        raise _invalid([{"field": "file", "message": str(err)}]) from None
    image_id = uuid.uuid4()
    key = f"products/{product_id}/{image_id}.jpg"
    # The file goes first: a failed upload leaves no row, and a failed commit removes the file.
    await asyncio.to_thread(storage.put_catalog_object, key, data, "image/jpeg")
    try:
        next_order = await db.scalar(
            select(func.coalesce(func.max(ImageRow.sort_order) + 1, 0)).where(
                ImageRow.product_id == product_id
            )
        )
        row = ImageRow(
            id=image_id,
            product_id=product_id,
            storage_path=key,
            alt_text=product.name,
            sort_order=next_order or 0,
        )
        db.add(row)
        await db.commit()
    except Exception:
        await db.rollback()
        await _remove_objects([key])
        raise
    return image_out(row)


@endpoint(
    router,
    "DELETE",
    "/images/{image_id}",
    perm="catalog.edit",
    status_code=204,
    operation_id="delete_product_image",
    real=True,
)
async def delete_product_image(
    image_id: UUID, db: Annotated[AsyncSession, Depends(get_session)]
) -> Response:
    row = await db.get(ImageRow, image_id)
    if row is None:
        raise ApiError(404, "not_found", "Image not found")
    key = row.storage_path
    await db.delete(row)
    await db.commit()
    await _remove_objects([key])
    return Response(status_code=204)
