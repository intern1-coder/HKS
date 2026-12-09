"""Make tests/fixtures importable (factory, mock_walk) from unit and integration tests."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
