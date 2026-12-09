"""A0-11: call every operation of the mock API over HTTP against the Docker stack.

Needs the stack up with MOCK_API=true (the Compose default):
    docker compose -f infra/docker-compose.yml up -d --build --wait
    cd backend && uv run pytest ../tests/integration -m live -v
Set API_BASE_URL to use another address (default http://localhost:8000).
"""

import json
import os
from pathlib import Path
from typing import Any

import httpx
import pytest

import mock_walk

pytestmark = pytest.mark.live

BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")
SPEC = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def test_every_operation_answers_over_http_with_its_documented_status_and_schema() -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    with httpx.Client(base_url=BASE, timeout=30) as http:

        def send(method: str, url: str, **kw: Any) -> httpx.Response:
            return http.request(method, url, **kw)

        records = mock_walk.walk(spec, send)
    assert {r["operation"] for r in records} == set(mock_walk.operations(spec))
    assert len(records) >= 57


def test_the_running_server_serves_the_same_contract_as_docs_openapi_json() -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    served = httpx.get(f"{BASE}/api/openapi.json", timeout=30).json()
    assert served == spec
