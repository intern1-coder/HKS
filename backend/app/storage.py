"""S3 client for object storage (SeaweedFS S3 locally, provider per D33 later)."""

import logging
from typing import TYPE_CHECKING

import boto3

from app.config import get_settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

log = logging.getLogger(__name__)


def s3_client() -> "S3Client":
    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint_url,
        region_name=s.s3_region,
        aws_access_key_id=s.s3_access_key_id or None,
        aws_secret_access_key=s.s3_secret_access_key or None,
    )


def catalog_url(key: str) -> str:
    """Public address of an object in the catalog bucket."""
    return f"{get_settings().catalog_image_base}/{key}"


def put_catalog_object(key: str, body: bytes, content_type: str) -> None:
    """Blocking: call through `asyncio.to_thread`."""
    s3_client().put_object(
        Bucket=get_settings().s3_bucket_catalog,
        Key=key,
        Body=body,
        ContentType=content_type,
        CacheControl="public, max-age=31536000, immutable",
    )


def delete_catalog_objects(keys: list[str]) -> None:
    """Blocking: call through `asyncio.to_thread`. Missing keys are not an error."""
    if not keys:
        return
    out = s3_client().delete_objects(
        Bucket=get_settings().s3_bucket_catalog,
        Delete={"Objects": [{"Key": k} for k in keys], "Quiet": True},
    )
    errors = out.get("Errors", [])
    if errors:  # a per-key failure is not an exception: log it so the leftovers can be cleaned
        log.error("catalog bucket: %d object(s) were not deleted: %s", len(errors), errors)
