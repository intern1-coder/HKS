"""FastAPI application. Every route lives under /api (the front ends never touch the database).

With `MOCK_API=true` every endpoint of docs/API.md is served from fixed sample data (milestone A0)
so the front ends can be built against the real contract. Without it only `/api/health` exists
plus the real endpoints built so far (A2: sign-in, `/me` and users; A3: catalog; A4: quotations;
A5: bills).
"""

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.config import get_settings
from app.errors import install_error_handlers
from app.mock.data import SAMPLE_NOTICE
from app.routes import (
    admin,
    auth,
    bill_api,
    bills,
    catalog,
    catalog_api,
    ops_api,
    public,
    public_catalog,
    quotation_api,
    quotations,
    system,
    users,
)

API_VERSION = "0.2.0"
DESCRIPTION = (
    "Contract for the Lakshmi Enterprises staff app and website (docs/API.md). "
    "**Mock mode:** the example responses are placeholder data. " + SAMPLE_NOTICE + " "
    "Money is whole paise, weights are whole grams, quantities and millimetre sizes are decimal "
    "strings; there is no GST anywhere. Send `X-Mock-Error: <code>` to any route to get that "
    "documented error."
)


def create_app(mock: bool | None = None) -> FastAPI:
    """`mock=None` follows `MOCK_API`; the schema export passes `mock=True`."""
    settings = get_settings()
    use_mock = settings.mock_api if mock is None else mock
    app = FastAPI(
        title="Lakshmi Enterprises API",
        version=API_VERSION,
        description=DESCRIPTION,
        docs_url="/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)

    def contract_openapi() -> dict[str, Any]:
        """FastAPI documents a 422; this API answers 400 `validation_failed` (docs/API.md)."""
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        for item in schema["paths"].values():
            for operation in item.values():
                operation["responses"].pop("422", None)
        for name in ("HTTPValidationError", "ValidationError"):
            schema.get("components", {}).get("schemas", {}).pop(name, None)
        app.openapi_schema = schema
        return schema

    app.openapi = contract_openapi  # type: ignore[method-assign]
    app.include_router(system.health_router, prefix="/api")
    if not use_mock:
        # Real endpoints, as far as the milestones have built them (A2: sign-in and users;
        # A3: catalog and public catalog; A4: customers and quotations; A5: bills; A6: dashboard
        # and settings).
        real = (auth, users, catalog_api, public_catalog, quotation_api, bill_api, ops_api)
        for real_module in real:
            app.include_router(real_module.router, prefix="/api")
    if use_mock:
        for module in (system, catalog, quotations, bills, admin, public):
            app.include_router(module.router, prefix="/api")

        @app.middleware("http")
        async def label_mock_data(
            request: Request, call_next: Callable[[Request], Awaitable[Response]]
        ) -> Response:
            response = await call_next(request)
            if request.url.path.startswith("/api/") and request.url.path != "/api/health":
                response.headers["X-Data-Source"] = "mock-sample"
            return response

    return app


app = create_app()
