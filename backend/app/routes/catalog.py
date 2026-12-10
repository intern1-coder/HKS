"""Categories, products and variants (mock: nothing is stored)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel

from app.domain.catalog import variant_problems
from app.errors import ApiError
from app.mock import data
from app.mock.auth import user_id
from app.routes.catalog_api import (
    PRODUCT_CLEARABLE,
    VARIANT_CLEARABLE,
    _clean,
    _invalid,
    _require_something,
    _variant_fields,
)
from app.routes.deps import endpoint, principal
from app.schemas.catalog import (
    Category,
    CategoryIn,
    CategoryPatch,
    Product,
    ProductIn,
    ProductPage,
    ProductPatch,
    Variant,
    VariantPatch,
)

router = APIRouter(tags=["catalog"])


def _edited(request: Request) -> dict[str, object]:
    return {
        "edited": True,
        "edited_at": data.ts(8, 15),
        "edited_by": user_id(principal(request).role),
    }


def _apply[M: BaseModel](
    current: M, body: BaseModel, request: Request, clearable: set[str] | None = None
) -> M:
    _require_something(body.model_fields_set)
    sent = {f: getattr(body, f) for f in body.model_fields_set}
    changes = {
        k: v for k, v in _clean(sent, clearable or set()).items() if getattr(current, k, None) != v
    }
    if not changes:
        return current
    return current.model_copy(update={**changes, **_edited(request)})


def _category(category_id: UUID) -> Category:
    for c in data.CATEGORIES:
        if c.id == category_id:
            return c
    raise ApiError(404, "not_found", "Category not found")


def _product(product_id: UUID) -> Product:
    p = data.PRODUCTS.get(product_id)
    if p is None:
        raise ApiError(404, "not_found", "Product not found")
    return p


@endpoint(
    router,
    "GET",
    "/categories",
    perm="any",
    response_model=list[Category],
    operation_id="list_categories",
)
async def list_categories() -> list[Category]:
    """All categories (sample catalog)."""
    return data.CATEGORIES


@endpoint(
    router,
    "POST",
    "/categories",
    perm="catalog.edit",
    status_code=201,
    response_model=Category,
    operation_id="create_category",
)
async def create_category(body: CategoryIn) -> Category:
    return Category(
        id=data.uid("category", body.slug),
        parent_id=body.parent_id,
        name=body.name,
        slug=body.slug,
        description=body.description,
        sort_order=body.sort_order,
        is_published=body.is_published,
        edited=False,
        edited_at=None,
        edited_by=None,
    )


@endpoint(
    router,
    "PATCH",
    "/categories/{category_id}",
    perm="any",
    response_model=Category,
    operation_id="update_category",
)
async def update_category(category_id: UUID, body: CategoryPatch, request: Request) -> Category:
    """Every signed-in user may edit (D56). The mock flags the row edited and stores nothing."""
    return _apply(_category(category_id), body, request)


@endpoint(
    router,
    "DELETE",
    "/categories/{category_id}",
    perm="catalog.edit",
    status_code=204,
    errors=(409,),
    operation_id="delete_category",
)
async def delete_category(category_id: UUID) -> Response:
    _category(category_id)
    return Response(status_code=204)


@endpoint(
    router, "GET", "/products", perm="any", response_model=ProductPage, operation_id="list_products"
)
async def list_products(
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
    """Search products (sample catalog), with rates."""
    found = [
        data.product_summary(p)
        for p in data.PRODUCTS.values()
        if (category is None or p.category_id == category)
        and (not q or q.lower() in f"{p.name} {p.grade or ''}".lower())
    ]
    items, total = data.page(found, page, page_size)
    return ProductPage(items=items, page=page, page_size=page_size, total=total)


@endpoint(
    router,
    "GET",
    "/products/{product_id}",
    perm="any",
    response_model=Product,
    operation_id="get_product",
)
async def get_product(product_id: UUID) -> Product:
    """One product with variants and rates."""
    return _product(product_id)


@endpoint(
    router,
    "POST",
    "/products",
    perm="catalog.edit",
    status_code=201,
    response_model=Product,
    operation_id="create_product",
)
async def create_product(body: ProductIn) -> Product:
    pid = data.uid("product", body.slug)
    variants = [
        Variant(
            id=data.uid("variant", f"{body.slug}:{v.label}"),
            **v.model_dump(),
            edited=False,
            edited_at=None,
            edited_by=None,
        )
        for v in body.variants
    ]
    return Product(
        id=pid,
        category_id=body.category_id,
        name=body.name,
        slug=body.slug,
        grade=body.grade,
        finish=body.finish,
        selling_unit=body.selling_unit,
        pricing_basis=body.pricing_basis,
        default_rate_paise=body.default_rate_paise,
        is_published=body.is_published,
        is_active=True,
        edited=False,
        edited_at=None,
        edited_by=None,
        variant_count=len(variants),
        description=body.description,
        specs=body.specs,
        variants=variants,
    )


@endpoint(
    router,
    "PATCH",
    "/products/{product_id}",
    perm="any",
    response_model=Product,
    operation_id="update_product",
)
async def update_product(product_id: UUID, body: ProductPatch, request: Request) -> Product:
    """Every signed-in user may edit (D56). The mock flags the row edited and stores nothing."""
    product = _product(product_id)
    new_category = body.category_id
    if new_category is not None and all(c.id != new_category for c in data.CATEGORIES):
        raise _invalid([{"field": "category_id", "message": "Category not found"}])
    unit = body.selling_unit or product.selling_unit
    basis = body.pricing_basis or product.pricing_basis
    if (unit, basis) != (product.selling_unit, product.pricing_basis) and any(
        variant_problems(unit, basis, _variant_fields(v)) for v in product.variants
    ):
        field = "selling_unit" if unit != product.selling_unit else "pricing_basis"
        raise _invalid([{"field": field, "message": "Some sizes would no longer fit"}])
    return _apply(product, body, request, PRODUCT_CLEARABLE)


@endpoint(
    router,
    "DELETE",
    "/products/{product_id}",
    perm="catalog.edit",
    status_code=204,
    operation_id="delete_product",
)
async def delete_product(product_id: UUID) -> Response:
    _product(product_id)
    return Response(status_code=204)


@endpoint(
    router,
    "PATCH",
    "/products/{product_id}/variants/{variant_id}",
    perm="any",
    response_model=Variant,
    operation_id="update_variant",
)
async def update_variant(
    product_id: UUID, variant_id: UUID, body: VariantPatch, request: Request
) -> Variant:
    """Change one size or its rate. Every signed-in user may edit (D56)."""
    product = _product(product_id)
    variant = next((v for v in product.variants if v.id == variant_id), None)
    if variant is None:
        raise ApiError(404, "not_found", "Variant not found")
    return _apply(variant, body, request, VARIANT_CLEARABLE)
