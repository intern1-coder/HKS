"""A5-44: a bill PDF in the real private bucket (SeaweedFS in Docker Compose)."""

import uuid

import pytest

from app.storage import get_pdf, put_pdf

pytestmark = pytest.mark.s3


def test_a5_44_pdf_round_trip() -> None:
    key = f"bills/test-{uuid.uuid4()}.pdf"
    put_pdf(key, b"%PDF-1.7 SAMPLE")
    assert get_pdf(key) == b"%PDF-1.7 SAMPLE"
