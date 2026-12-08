"""P0-14: upload and download one object through the app's S3 settings.

Runs against the local Docker Compose stack (SeaweedFS). The client, endpoint, keys and bucket
names all come from the environment through `app.config`; nothing here is provider specific.
Local SeaweedFS accepts any key, so run with, for example:
    S3_ACCESS_KEY_ID=local S3_SECRET_ACCESS_KEY=local uv run pytest ../tests/integration -m s3
"""

import uuid

import pytest
from botocore.exceptions import ClientError

from app.config import get_settings
from app.storage import s3_client

pytestmark = pytest.mark.s3


def test_s3_buckets_exist() -> None:
    # head_bucket, not list_buckets: SeaweedFS lists only buckets owned by the calling identity,
    # and buckets made by `weed shell` have no owner, so the list comes back empty (L-007).
    settings = get_settings()
    client = s3_client()
    for bucket in (settings.s3_bucket_catalog, settings.s3_bucket_private):
        assert client.head_bucket(Bucket=bucket)["ResponseMetadata"]["HTTPStatusCode"] == 200


def test_s3_upload_download_delete_roundtrip() -> None:
    settings = get_settings()
    client = s3_client()
    bucket = settings.s3_bucket_private
    key = f"p0-roundtrip/{uuid.uuid4()}.bin"
    body = b"synthetic test bytes \x00\x01\x02 for the P0 round trip"

    client.put_object(Bucket=bucket, Key=key, Body=body, ContentType="application/octet-stream")
    try:
        got = client.get_object(Bucket=bucket, Key=key)
        assert got["Body"].read() == body
    finally:
        client.delete_object(Bucket=bucket, Key=key)

    with pytest.raises(ClientError) as err:
        client.get_object(Bucket=bucket, Key=key)
    assert err.value.response["Error"]["Code"] in {"NoSuchKey", "404"}
