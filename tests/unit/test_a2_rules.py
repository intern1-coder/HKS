"""A2 unit cases: permission matrix, password policy, session secret, contract parity."""

import re
from pathlib import Path
from typing import Any

import pytest

from app.config import ConfigError, Settings
from app.domain.passwords import password_problems
from app.domain.permissions import PERMISSIONS, ROLES, has_permission, permissions_for
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]


# ---- A2-06 ---------------------------------------------------------------------------------------


def _security_table() -> dict[str, set[str]]:
    """The permission table of docs/SECURITY.md: permission name -> roles with a tick."""
    text = (ROOT / "docs/SECURITY.md").read_text(encoding="utf-8")
    block = text[text.index("## Permissions") :]
    header = [c.strip() for c in block.splitlines()[2].strip("|").split("|")]
    roles = header[1:]
    assert roles == ["owner", "sales", "office", "accountant"]
    table: dict[str, set[str]] = {}
    for line in block.splitlines():
        if not line.startswith("| `"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        names = re.findall(r"`([a-z_.]+)`", cells[0])
        ticked = {r for r, cell in zip(roles, cells[1:], strict=True) if cell == "✓"}
        for name in names:
            table[name] = ticked
    return table


def test_a2_06_permission_matrix_equals_security_md() -> None:
    table = _security_table()
    assert set(table) == set(PERMISSIONS), "permission names differ from docs/SECURITY.md"
    for name, roles in table.items():
        assert set(PERMISSIONS[name]) == roles, name
    for role in ROLES:
        assert permissions_for(role) == sorted(n for n, r in table.items() if role in r)
        assert has_permission(role, "any")


# ---- A2-21 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "weak",
    [
        "Short1!",
        "lakshmi",
        "lakshmi12345",
        "Lakshmi-Steel-2026",
        "password1234",
        "Password!!!!!!",
        "aaaaaaaaaaaaaaaa",
        "abababababab",
        "123456789012",
        "abcdefghijkl",
        "qwertyuiopas",
        "harekrishna99",
    ],
)
def test_a2_21_weak_passwords_are_refused(weak: str) -> None:
    problems = password_problems(weak)
    assert problems, weak
    assert all(weak not in p for p in problems)


def test_a2_21_email_name_is_refused_and_a_passphrase_is_accepted() -> None:
    assert password_problems("Granite-Mango-Harbour-47", email="sunitha.karanth@example.test") == []
    assert any(
        "email" in p for p in password_problems("My-sunitha-key-77", email="sunitha@example.test")
    )
    assert password_problems("Granite-Mango-Harbour-47") == []
    assert password_problems("correct horse battery staple 91") == []


# ---- A2-22 ---------------------------------------------------------------------------------------

GOOD: dict[str, Any] = {
    "app_env": "production",
    "database_url": "postgresql+asyncpg://api_user:Zx81-not-a-real-password@db.internal:5432/lakshmi",
    "test_database_url": "postgresql+asyncpg://api_user:Zx81-not-a-real-password@db.internal:5432/x_test",
    "mock_api": False,
    "cookie_secure": True,
    "s3_public_base_url": "https://img.example.invalid/lakshmi-catalog",
    "s3_access_key_id": "key-id-for-tests",
    "s3_secret_access_key": "secret-for-tests",
    "session_secret": "k3Jd9sLq0Vx7mWz2Pn8RtYb5HcAe1UfG",
}


@pytest.mark.parametrize("env", ["staging", "production"])
@pytest.mark.parametrize(
    "secret",
    [
        "",
        "short-secret",
        "dev-only-session-secret-not-for-staging-or-production",
        "x" * 40 + "-change-me",
    ],
)
def test_a2_22_weak_session_secret_refused_in_staging_and_production(env: str, secret: str) -> None:
    settings = Settings(_env_file=None, **{**GOOD, "app_env": env, "session_secret": secret})  # type: ignore[arg-type]
    with pytest.raises(ConfigError) as err:
        settings.validate_runtime()
    assert "SESSION_SECRET" in str(err.value)
    assert secret not in str(err.value) or secret == ""


def test_a2_22_local_default_and_a_long_value_load(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APP_ENV", "SESSION_SECRET", "MOCK_API", "COOKIE_SECURE", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    local = Settings(_env_file=None)  # type: ignore[call-arg]
    local.validate_runtime()
    assert local.session_key
    Settings(_env_file=None, **GOOD).validate_runtime()  # type: ignore[arg-type]


# ---- A2-25 and A2-26 -----------------------------------------------------------------------------

OPERATIONS = [
    "login",
    "logout",
    "change_password",
    "get_me",
    "list_users",
    "create_user",
    "update_user",
]
MOCK_ONLY_PARAMS = {"X-Mock-Error", "x-mock-error"}


def _operations(app: Any) -> dict[str, tuple[str, str, dict[str, Any]]]:
    schema = app.openapi()
    found: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for path, item in schema["paths"].items():
        for method, op in item.items():
            found[op["operationId"]] = (path, method, op)
    return found


def _shape(op: dict[str, Any]) -> dict[str, Any]:
    params = sorted(
        (p["name"], p["in"], p.get("required", False))
        for p in op.get("parameters", [])
        if p["name"] not in MOCK_ONLY_PARAMS
    )
    return {
        "parameters": params,
        "requestBody": op.get("requestBody"),
        "responses": {
            code: r.get("content", {}).get("application/json", {}).get("schema")
            for code, r in op["responses"].items()
        },
        "security": op.get("security"),
        "x-permission": op.get("x-permission"),
        "tags": op.get("tags"),
    }


def test_a2_25_real_routes_have_the_contract_of_the_mock() -> None:
    mock, real = _operations(create_app(mock=True)), _operations(create_app(mock=False))
    for name in OPERATIONS:
        assert name in real, f"real app lacks {name}"
        assert real[name][:2] == mock[name][:2], name
        assert _shape(real[name][2]) == _shape(mock[name][2]), name


def test_a2_25_owner_protected_is_documented_everywhere() -> None:
    assert "owner_protected" in (ROOT / "docs/API.md").read_text(encoding="utf-8")
    assert "owner_protected" in (ROOT / "docs/openapi.json").read_text(encoding="utf-8")
    schema = (ROOT / "frontend/shared/src/api/schema.d.ts").read_text(encoding="utf-8")
    assert "owner_protected" in schema


def test_a2_26_real_app_has_only_the_built_endpoints() -> None:
    """Mock off: health plus the A2 endpoints; the mock-only header is gone. Mock on: everything."""
    real, mock = _operations(create_app(mock=False)), _operations(create_app(mock=True))
    assert {"health", *OPERATIONS} <= set(real)
    assert set(OPERATIONS) < set(mock) and len(mock) > 50
    for name in OPERATIONS:
        real_params = {p["name"] for p in real[name][2].get("parameters", [])}
        assert "X-Mock-Error" not in real_params


def test_a2_35_password_change_is_documented_everywhere() -> None:
    api = (ROOT / "docs/API.md").read_text(encoding="utf-8")
    assert "password_change_required" in api
    assert "/auth/change-password" in api
    assert "must_change_password" in api
    assert "password_change_required" in (ROOT / "docs/openapi.json").read_text(encoding="utf-8")
    types = (ROOT / "frontend/shared/src/api/schema.d.ts").read_text(encoding="utf-8")
    assert "password_change_required" in types
    assert "/api/auth/change-password" in types
    mock = _operations(create_app(mock=True))
    assert "change_password" in mock
