"""A0-02 and A0-13: docs/API.md and docs/openapi.json agree, and the export check works."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def _expand(path: str) -> list[str]:
    """`/reports/{summary,items,bills}.{pdf,xlsx}` -> six paths (braces with a comma only)."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", path)
    if not m:
        return [path]
    return [
        p for option in m.group(1).split(",") for p in _expand(path.replace(m.group(0), option, 1))
    ]


def documented_endpoints(markdown: str) -> set[tuple[str, str]]:
    """(METHOD, path) pairs from the endpoint tables of docs/API.md; `{id}` names are ignored."""
    out: set[tuple[str, str]] = set()
    for line in markdown.splitlines():
        if not re.match(r"^\| (GET|POST|PUT|PATCH|DELETE) ", line):
            continue
        cell = line.split("|")[1]
        first_full: str | None = None
        root = ""
        for item in cell.split("·"):
            m = re.match(r"\s*(GET|POST|PUT|PATCH|DELETE)(?:\s+`([^`]+)`)?", item)
            assert m, item
            method, raw = m.group(1), m.group(2)
            if raw is None:
                assert first_full is not None, line
                path = first_full
            else:
                path = raw.split("?")[0]
                if first_full is None:
                    first_full = path
                    root = "/" + path.strip("/").split("/")[0]
                elif path.startswith("/{"):
                    path = root + path
            for p in _expand(path):
                out.add((method, re.sub(r"\{[^}]*\}", "{}", p)))
    return out


def openapi_endpoints(spec: dict[str, Any]) -> set[tuple[str, str]]:
    return {
        (method.upper(), re.sub(r"\{[^}]*\}", "{}", path.removeprefix("/api")))
        for path, item in spec["paths"].items()
        for method in item
    }


def test_a0_02_every_endpoint_in_the_docs_exists_in_the_schema_and_nothing_extra() -> None:
    docs = documented_endpoints((ROOT / "docs" / "API.md").read_text(encoding="utf-8"))
    spec = json.loads((ROOT / "docs" / "openapi.json").read_text(encoding="utf-8"))
    schema = openapi_endpoints(spec)
    assert len(docs) >= 50
    assert docs - schema == set(), (
        f"documented but missing from openapi.json: {sorted(docs - schema)}"
    )
    assert schema - docs == set(), f"in openapi.json but not documented: {sorted(schema - docs)}"


def _export(*args: str, cwd: Path = BACKEND) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "scripts/export_openapi.py", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_a0_02_the_export_check_passes_when_current_and_fails_when_stale(tmp_path: Path) -> None:
    assert _export("--check").returncode == 0
    target = ROOT / "docs" / "openapi.json"
    original = target.read_bytes()
    backup = tmp_path / "openapi.json"
    shutil.copy(target, backup)
    try:
        target.write_bytes(
            original.replace(b'"title": "Lakshmi Enterprises API"', b'"title": "Edited"')
        )
        stale = _export("--check")
        assert stale.returncode == 1
        assert "out of date" in stale.stderr
    finally:
        target.write_bytes(original)
    assert _export("--check").returncode == 0
