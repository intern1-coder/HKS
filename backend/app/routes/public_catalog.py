"""Real public catalog for the website (A3): published items only, never a rate or price.

Same contract as the mock in `public.py`. The website builds its pages from these two routes.
"""

from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.errors import ApiError
from app.models import Category as CategoryRow
from app.models import Product as ProductRow
from app.models import ProductImage as ImageRow
from app.models import ProductVariant as VariantRow
from app.routes.catalog_api import fmt_mm, image_out
from app.routes.deps import PUBLIC, endpoint
from app.schemas.catalog import (
    ProductImage,
    PublicCatalog,
    PublicCategory,
    PublicProduct,
    PublicVariant,
)

router = APIRouter(prefix="/public", tags=["public"])


def _public_product(
    p: ProductRow, category_slug: str, variants: list[VariantRow], images: list[ProductImage]
) -> PublicProduct:
    return PublicProduct(
        slug=p.slug,
        name=p.name,
        description=p.description,
        category_slug=category_slug,
        grade=p.grade,
        finish=p.finish,
        selling_unit=p.selling_unit,
        variants=[
            PublicVariant(
                label=v.label,
                size_mm=fmt_mm(v.size_mm),
                thickness_mm=fmt_mm(v.thickness_mm),
                length_option=v.length_option,
            )
            for v in variants
        ],
        images=images,
    )


async def _children(
    db: AsyncSession, product_ids: list[UUID]
) -> tuple[dict[UUID, list[VariantRow]], dict[UUID, list[ProductImage]]]:
    variants: dict[UUID, list[VariantRow]] = defaultdict(list)
    images: dict[UUID, list[ProductImage]] = defaultdict(list)
    if not product_ids:
        return variants, images
    for v in (
        await db.execute(
            select(VariantRow)
            .where(VariantRow.product_id.in_(product_ids))
            .order_by(VariantRow.sort_order, VariantRow.label, VariantRow.id)
        )
    ).scalars():
        variants[v.product_id].append(v)
    for i in (
        await db.execute(
            select(ImageRow)
            .where(ImageRow.product_id.in_(product_ids))
            .order_by(ImageRow.sort_order, ImageRow.created_at, ImageRow.id)
        )
    ).scalars():
        images[i.product_id].append(image_out(i))
    return variants, images


@endpoint(
    router,
    "GET",
    "/catalog",
    perm=PUBLIC,
    response_model=PublicCatalog,
    operation_id="get_public_catalog",
    real=True,
)
async def get_public_catalog(db: Annotated[AsyncSession, Depends(get_session)]) -> PublicCatalog:
    """Published categories with their published, active products, for build-time pre-rendering."""
    cats = list(
        (
            await db.execute(
                select(CategoryRow)
                .where(CategoryRow.is_published.is_(True))
                .order_by(CategoryRow.sort_order, CategoryRow.name, CategoryRow.id)
            )
        ).scalars()
    )
    products = list(
        (
            await db.execute(
                select(ProductRow)
                .where(
                    ProductRow.category_id.in_([c.id for c in cats]),
                    ProductRow.is_published.is_(True),
                    ProductRow.is_active.is_(True),
                )
                .order_by(ProductRow.name, ProductRow.id)
            )
        ).scalars()
    )
    variants, images = await _children(db, [p.id for p in products])
    by_category: dict[UUID, list[ProductRow]] = defaultdict(list)
    for p in products:
        by_category[p.category_id].append(p)
    return PublicCatalog(
        categories=[
            PublicCategory(
                slug=c.slug,
                name=c.name,
                description=c.description,
                image_path=c.image_path,
                sort_order=c.sort_order,
                products=[
                    _public_product(p, c.slug, variants[p.id], images[p.id])
                    for p in by_category[c.id]
                ],
            )
            for c in cats
        ]
    )


@endpoint(
    router,
    "GET",
    "/products/{slug}",
    perm=PUBLIC,
    response_model=PublicProduct,
    operation_id="get_public_product",
    real=True,
)
async def get_public_product(
    slug: str, db: Annotated[AsyncSession, Depends(get_session)]
) -> PublicProduct:
    """One published product; an unknown, unpublished or inactive slug is a 404."""
    found = (
        await db.execute(
            select(ProductRow, CategoryRow.slug)
            .join(CategoryRow, CategoryRow.id == ProductRow.category_id)
            .where(
                ProductRow.slug == slug,
                ProductRow.is_published.is_(True),
                ProductRow.is_active.is_(True),
                CategoryRow.is_published.is_(True),
            )
        )
    ).first()
    if found is None:
        raise ApiError(404, "not_found", "Product not found")
    product, category_slug = found
    variants, images = await _children(db, [product.id])
    return _public_product(product, category_slug, variants[product.id], images[product.id])
