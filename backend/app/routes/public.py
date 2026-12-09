"""Public routes used by the website: no session, never any rate or price."""

from fastapi import APIRouter

from app.errors import ApiError
from app.mock import data
from app.routes.deps import PUBLIC, endpoint
from app.schemas.catalog import PublicCatalog, PublicProduct
from app.schemas.misc import EnquiryAccepted, EnquiryIn

router = APIRouter(prefix="/public", tags=["public"])
# Mock only: this token value plays a failed spam check.
MOCK_FAILING_TOKEN = "invalid"  # noqa: S105


@endpoint(
    router,
    "GET",
    "/catalog",
    perm=PUBLIC,
    response_model=PublicCatalog,
    operation_id="get_public_catalog",
)
async def get_public_catalog() -> PublicCatalog:
    """Published categories and products (sample catalog), for build-time pre-rendering."""
    return data.public_catalog()


@endpoint(
    router,
    "GET",
    "/products/{slug}",
    perm=PUBLIC,
    response_model=PublicProduct,
    operation_id="get_public_product",
)
async def get_public_product(slug: str) -> PublicProduct:
    """One published product; an unknown or unpublished slug is a 404."""
    p = data.PRODUCT_BY_SLUG.get(slug)
    if p is None or not p.is_published:
        raise ApiError(404, "not_found", "Product not found")
    return data.public_product(p)


@endpoint(
    router,
    "POST",
    "/enquiries",
    perm=PUBLIC,
    status_code=201,
    errors=(429,),
    response_model=EnquiryAccepted,
    operation_id="create_public_enquiry",
)
async def create_public_enquiry(body: EnquiryIn) -> EnquiryAccepted:
    """Request-a-quote form.

    The real API checks the Turnstile token and rate-limits 5 per IP per hour.
    """
    if body.turnstile_token == MOCK_FAILING_TOKEN:
        raise ApiError(
            400,
            "validation_failed",
            "The spam check failed",
            {"fields": [{"field": "turnstile_token", "message": "Spam check failed"}]},
        )
    return EnquiryAccepted(id=data.uid("enquiry", "public-new"))
