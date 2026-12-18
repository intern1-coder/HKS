"""The demo seed (scripts/seed_demo.py): fake data only, and never on staging or production."""

import asyncio
import importlib.util
import re
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "backend" / "scripts" / "seed_demo.py"


def _load():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("seed_demo", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_demo_customers_have_fake_phone_numbers() -> None:
    seed = _load()
    phones = [seed.customer(n, "X", "Mysuru")["phone"] for n in range(1, 10)]
    assert len(set(phones)) == 9
    assert all(re.fullmatch(r"\+9198765010\d\d", p) for p in phones)


def test_demo_lines_are_labelled_sample() -> None:
    seed = _load()
    for item in (seed.ELBOW, seed.FLANGE, seed.ROD, seed.CLAMP, seed.VALVE):
        assert seed.piece(*item)["description"].startswith("SAMPLE ")


def test_the_demo_seed_refuses_production(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import ConfigError, get_settings

    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        # Production settings do not even load without real secrets, and the script also refuses.
        with pytest.raises(ConfigError):
            asyncio.run(_load().run())
    finally:
        monkeypatch.delenv("APP_ENV")
        get_settings.cache_clear()
