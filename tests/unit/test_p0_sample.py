"""P0-05: one sample unit test proves pytest runs."""

from app.main import API_VERSION


def test_api_version_is_set() -> None:
    assert API_VERSION.count(".") == 2
