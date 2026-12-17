"""S3 client for object storage (SeaweedFS S3 locally, provider per D33 later)."""

from typing import TYPE_CHECKING

import boto3

from app.config import get_settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


def s3_client() -> "S3Client":
    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint_url,
        region_name=s.s3_region,
        aws_access_key_id=s.s3_access_key_id or None,
        aws_secret_access_key=s.s3_secret_access_key or None,
    )


def put_pdf(key: str, data: bytes) -> None:
    """Store a PDF in the private bucket."""
    s3_client().put_object(
        Bucket=get_settings().s3_bucket_private,
        Key=key,
        Body=data,
        ContentType="application/pdf",
    )


def get_pdf(key: str) -> bytes:
    found = s3_client().get_object(Bucket=get_settings().s3_bucket_private, Key=key)
    return found["Body"].read()
