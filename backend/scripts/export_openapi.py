"""Write docs/openapi.json from the FastAPI app, or check it is up to date (--check)."""

import argparse
import json
import sys
from pathlib import Path

from app.main import create_app

OUT = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def render() -> str:
    return json.dumps(create_app(mock=True).openapi(), indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    current = render()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != current:
            print(
                "docs/openapi.json is out of date: run scripts/export_openapi.py", file=sys.stderr
            )
            return 1
        print("docs/openapi.json is up to date")
        return 0
    OUT.write_text(current, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
