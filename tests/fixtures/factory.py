"""Synthetic request bodies for the API tests. Fake names, `@example.test`, fake phone numbers.

Money is whole paise and weights are whole grams; quantities are decimal strings (see
docs/API.md). Nothing here is real customer data.
"""

from typing import Any
from uuid import UUID, uuid5

NS = UUID("1d6b1f0e-33a4-4f6c-8f55-0c7a9a5b0b10")


def _id(key: str) -> str:
    return str(uuid5(NS, key))


def customer(n: int = 1) -> dict[str, Any]:
    return {"name": f"Sample Customer {n}", "phone": f"+91987650{n:04d}", "town": "Mysuru"}


def line(key: str = "1", **over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": _id(f"line:{key}"),
        "description": "SAMPLE SS Elbow 90 1 inch",
        "unit": "pcs",
        "quantity": "24",
        "pricing_basis": "per_unit",
        "rate_paise": 8500,
    }
    body.update(over)
    return body


def pipe_line(key: str = "pipe") -> dict[str, Any]:
    return line(
        key,
        description="SAMPLE SS 304 Round Pipe 20 ft",
        unit="length",
        quantity="10",
        length_option="20ft",
        pricing_basis="per_kg",
        rate_paise=24500,
        estimated_grams=182500,
    )


def quotation_body(version: int | None = None, n: int = 1, **over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "customer": customer(n),
        "items": [line("1"), pipe_line()],
        "discount_paise": 0,
        "round_off": False,
        "notes": "SAMPLE",
    }
    if version is not None:
        body["version"] = version
    body.update(over)
    return body


def bill_line(key: str = "b1", **over: Any) -> dict[str, Any]:
    body = line(key)
    body.update(over)
    return body


def bill_body(version: int | None = None, n: int = 1, **over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "customer": customer(n),
        "items": [
            bill_line("b1"),
            bill_line(
                "b2",
                pricing_basis="per_kg",
                unit="length",
                quantity="10",
                length_option="20ft",
                rate_paise=24500,
                actual_grams=180250,
            ),
        ],
        "discount_paise": 0,
        "round_off": False,
    }
    if version is not None:
        body["version"] = version
    body.update(over)
    return body


def enquiry_body() -> dict[str, Any]:
    return {
        "name": "Sample Enquirer",
        "phone": "+919876501111",
        "town": "Mysuru",
        "message": "SAMPLE enquiry",
        "items": [
            {"product_slug": "ss-304-elbow-90", "text": "SS 304 Elbow 90", "quantity_note": "20"}
        ],
        "turnstile_token": "mock-token",
    }


def product_body(category_id: str) -> dict[str, Any]:
    return {
        "category_id": category_id,
        "name": "SAMPLE New Product",
        "slug": "sample-new-product",
        "selling_unit": "pcs",
        "pricing_basis": "per_unit",
        "default_rate_paise": 12500,
        "specs": {"sample": True},
        "variants": [{"label": "SAMPLE size", "default_rate_paise": 12500}],
    }
