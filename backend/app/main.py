"""FastAPI application. Every route lives under /api (the front ends never touch the database)."""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import get_settings

API_VERSION = "0.1.0"


class Health(BaseModel):
    ok: bool


router = APIRouter(prefix="/api")


@router.get("/health", response_model=Health, tags=["system"])
async def health() -> Health:
    """Liveness check used by Docker Compose, CI and the Vercel preview."""
    return Health(ok=True)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Lakshmi Enterprises API",
        version=API_VERSION,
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
    app.include_router(router)
    return app


app = create_app()
