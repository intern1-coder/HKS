"""One request for every operation of the mock API, and a walker that sends them all.

Used twice: in process (tests/unit) and over HTTP against the Docker stack (tests/integration,
marker `live`). Sample ids come from the mock data module, which is built from the P0 SAMPLE
catalog. The expected status is the documented success status of the operation.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import factory
import jsonschema

from app.mock import data
from app.mock.auth import CSRF_HEADER, CSRF_TOKEN, SESSION_COOKIE

CAT = str(data.CATEGORIES[0].id)
PROD = str(data.PRODUCT_BY_SLUG["ss-304-elbow-90"].id)
VARIANT = str(data.PRODUCT_BY_SLUG["ss-304-elbow-90"].variants[0].id)
Q = {
    s: str(q.id)
    for s, q in zip(
        ("draft", "confirmed", "approved", "billed", "cancelled"),
        (data.Q_DRAFT, data.Q_CONFIRMED, data.Q_APPROVED, data.Q_BILLED, data.Q_CANCELLED),
        strict=True,
    )
}
B = {
    "issued": str(data.B_ISSUED.id),
    "ready": str(data.B_READY.id),
    "unweighed": str(data.B_UNWEIGHED.id),
}
ENQ = str(next(iter(data.ENQUIRIES)))
OWNER = str(data.USERS[0].id)
RANGE = {"from": "2026-12-01", "to": "2026-12-07"}


@dataclass
class Call:
    method: str
    path: str  # without /api
    role: str | None = "owner"  # None = no session
    query: dict[str, Any] = field(default_factory=dict)
    json: Any = None
    files: Any = None
    status: int = 200
    binary: str | None = None  # expected start of a binary body, or None for JSON/empty


CALLS: dict[str, Call] = {
    "health": Call("GET", "/health", role=None),
    "login": Call(
        "POST",
        "/auth/login",
        role=None,
        json={"email": "owner@example.test", "password": "mock-password"},
    ),
    "logout": Call("POST", "/auth/logout", status=204),
    "change_password": Call(
        "POST",
        "/auth/change-password",
        json={"current_password": "mock-password", "new_password": "Granite-Mango-Harbour-47"},
        status=204,
    ),
    "get_me": Call("GET", "/me"),
    "get_dashboard": Call("GET", "/dashboard"),
    "list_categories": Call("GET", "/categories"),
    "create_category": Call(
        "POST",
        "/categories",
        status=201,
        json={"name": "SAMPLE Category", "slug": "sample-category"},
    ),
    "update_category": Call("PATCH", f"/categories/{CAT}", json={"name": "SAMPLE Renamed"}),
    "delete_category": Call("DELETE", f"/categories/{CAT}", status=204),
    "list_products": Call("GET", "/products", query={"q": "elbow", "page": 1}),
    "get_product": Call("GET", f"/products/{PROD}"),
    "create_product": Call("POST", "/products", status=201, json=factory.product_body(CAT)),
    "update_product": Call("PATCH", f"/products/{PROD}", json={"is_published": True}),
    "delete_product": Call("DELETE", f"/products/{PROD}", status=204),
    "update_variant": Call(
        "PATCH", f"/products/{PROD}/variants/{VARIANT}", json={"default_rate_paise": 31000}
    ),
    "list_customers": Call("GET", "/customers", query={"phone": data.CUSTOMERS[0].phone}),
    "get_customer": Call("GET", f"/customers/{data.CUSTOMERS[0].id}"),
    "list_quotations": Call("GET", "/quotations", query={"status": "approved", "page": 1}),
    "get_quotation": Call("GET", f"/quotations/{Q['approved']}"),
    "list_quotation_events": Call("GET", f"/quotations/{Q['approved']}/events"),
    "save_quotation": Call(
        "PUT",
        f"/quotations/{Q['draft']}",
        json=factory.quotation_body(version=data.Q_DRAFT.version),
    ),
    "confirm_quotation": Call("POST", f"/quotations/{Q['draft']}/confirm"),
    "approve_quotation": Call("POST", f"/quotations/{Q['confirmed']}/approve"),
    "cancel_quotation": Call("POST", f"/quotations/{Q['draft']}/cancel", json={"reason": "SAMPLE"}),
    "approve_quotation_item": Call(
        "POST", f"/quotations/{Q['draft']}/items/{data.Q_DRAFT.items[0].id}/approve"
    ),
    "approve_bill_item": Call(
        "POST", f"/bills/{B['ready']}/items/{data.B_READY.items[0].id}/approve"
    ),
    "lock_quotation": Call("POST", f"/quotations/{Q['confirmed']}/lock", json={"locked": False}),
    "get_quotation_pdf": Call("GET", f"/quotations/{Q['confirmed']}/pdf", binary="%PDF-"),
    "make_bill": Call("POST", f"/quotations/{Q['approved']}/bill", status=201),
    "save_bill": Call(
        "PUT", f"/bills/{B['ready']}", json=factory.bill_body(version=data.B_READY.version)
    ),
    "issue_bill": Call(
        "POST",
        f"/bills/{B['ready']}/issue",
        json={"version": data.B_READY.version, "checked": True},
    ),
    "discard_bill": Call("DELETE", f"/bills/{B['unweighed']}", status=204),
    "get_bill": Call("GET", f"/bills/{B['issued']}"),
    "list_bills": Call("GET", "/bills", query={"source": "quotation"}),
    "cancel_bill": Call(
        "POST", f"/bills/{B['issued']}/cancel", json={"reason": "SAMPLE: wrong customer"}
    ),
    "get_bill_pdf": Call("GET", f"/bills/{B['issued']}/pdf", binary="%PDF-"),
    "list_enquiries": Call("GET", "/enquiries", query={"status": "new"}),
    "update_enquiry": Call(
        "PATCH", f"/enquiries/{ENQ}", json={"read": True, "status": "contacted"}
    ),
    "convert_enquiry": Call("POST", f"/enquiries/{ENQ}/convert"),
    "list_users": Call("GET", "/users"),
    "create_user": Call(
        "POST",
        "/users",
        status=201,
        json={
            "email": "new.user@example.test",
            "full_name": "Sample New User",
            "role": "sales",
            "temporary_password": "sample-temp-pass-1",
        },
    ),
    "update_user": Call("PATCH", f"/users/{OWNER}", json={"full_name": "Sample Owner Renamed"}),
    "get_settings": Call("GET", "/settings"),
    "update_settings": Call("PATCH", "/settings", json={"company_name": "Lakshmi Enterprises"}),
    "add_push_subscription": Call(
        "POST",
        "/push/subscriptions",
        status=201,
        json={
            "endpoint": "https://push.example.test/sample",
            "p256dh": "sample-key",
            "auth": "sample-auth",
        },
    ),
    "remove_push_subscription": Call(
        "DELETE",
        "/push/subscriptions",
        status=204,
        query={"endpoint": "https://push.example.test/sample"},
    ),
    "export_quotations_csv": Call(
        "GET", "/exports/quotations.csv", query=RANGE, binary="\ufeffdate,"
    ),
    "get_report_summary": Call(
        "GET", "/reports/summary", query={"preset": "this_week", "group": "day"}
    ),
    "get_report_items": Call("GET", "/reports/items", query=RANGE),
    "get_report_bills": Call("GET", "/reports/bills", query=RANGE),
    "download_report_summary_pdf": Call("GET", "/reports/summary.pdf", query=RANGE, binary="%PDF-"),
    "download_report_summary_xlsx": Call("GET", "/reports/summary.xlsx", query=RANGE, binary="PK"),
    "download_report_items_pdf": Call("GET", "/reports/items.pdf", query=RANGE, binary="%PDF-"),
    "download_report_items_xlsx": Call("GET", "/reports/items.xlsx", query=RANGE, binary="PK"),
    "download_report_bills_pdf": Call("GET", "/reports/bills.pdf", query=RANGE, binary="%PDF-"),
    "download_report_bills_xlsx": Call("GET", "/reports/bills.xlsx", query=RANGE, binary="PK"),
    "get_public_catalog": Call("GET", "/public/catalog", role=None),
    "get_public_product": Call("GET", "/public/products/ss-304-elbow-90", role=None),
    "create_public_enquiry": Call(
        "POST", "/public/enquiries", role=None, status=201, json=factory.enquiry_body()
    ),
}

Send = Callable[..., Any]  # send(method, url, headers=, params=, json=, files=) -> response


def auth_headers(role: str | None, *, csrf: bool = True) -> dict[str, str]:
    if role is None:
        return {}
    headers = {"Cookie": f"{SESSION_COOKIE}=mock-{role}"}
    if csrf:
        headers[CSRF_HEADER] = CSRF_TOKEN
    return headers


def response_validator(
    spec: dict[str, Any], schema: dict[str, Any]
) -> jsonschema.Draft202012Validator:
    """A validator for one response schema, resolving $ref against the OpenAPI components."""
    return jsonschema.Draft202012Validator({**schema, "components": spec["components"]})


def operations(spec: dict[str, Any]) -> dict[str, tuple[str, str, dict[str, Any]]]:
    """operationId -> (METHOD, path without /api, operation object)."""
    out: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            out[op["operationId"]] = (method.upper(), path.removeprefix("/api"), op)
    return out


def walk(spec: dict[str, Any], send: Send) -> list[dict[str, Any]]:
    """Send every call; check status, body against the documented schema, and binary files.

    Returns one record per operation: operation id, status, parsed JSON (or None).
    """
    ops = operations(spec)
    assert set(ops) == set(CALLS), (
        f"operations without a call: {sorted(set(ops) - set(CALLS))}; "
        f"calls without an operation: {sorted(set(CALLS) - set(ops))}"
    )
    records: list[dict[str, Any]] = []
    for op_id, call in CALLS.items():
        method, path, op = ops[op_id]
        assert (call.method, call.path.split("?")[0]) == (
            method,
            _template_match(path, call.path),
        ), op_id
        resp = send(
            call.method,
            "/api" + call.path,
            headers=auth_headers(call.role),
            params=call.query or None,
            json=call.json,
            files=call.files,
        )
        assert resp.status_code == call.status, (op_id, resp.status_code, resp.text[:300])
        assert resp.headers.get("x-data-source") == (
            "mock-sample" if op_id != "health" else None
        ), op_id
        declared = op["responses"].get(str(call.status))
        assert declared is not None, f"{op_id}: status {call.status} is not documented"
        body: Any = None
        if call.status == 204:
            assert resp.content == b"", op_id
        elif call.binary is not None:
            assert resp.text.startswith(call.binary) or resp.content.startswith(
                call.binary.encode()
            ), op_id
            assert "attachment" in resp.headers.get("content-disposition", ""), op_id
            assert resp.headers["content-type"].split(";")[0] in declared["content"], op_id
        else:
            body = resp.json()
            schema = declared["content"]["application/json"]["schema"]
            errors = list(response_validator(spec, schema).iter_errors(body))
            assert not errors, f"{op_id}: {errors[0].message} at {list(errors[0].absolute_path)}"
        records.append({"operation": op_id, "status": resp.status_code, "body": body})
    return records


def _template_match(template: str, concrete: str) -> str:
    """The concrete path of a call must be an instance of the operation's path template."""
    t, c = template.split("/"), concrete.split("/")
    assert len(t) == len(c), (template, concrete)
    for a, b in zip(t, c, strict=True):
        assert a == b or (a.startswith("{") and a.endswith("}")), (template, concrete)
    return concrete.split("?")[0]


def dumps(value: Any) -> str:
    return json.dumps(value, sort_keys=True)
