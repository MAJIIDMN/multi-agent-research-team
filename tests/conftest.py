from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = str(ROOT / "data" / "fixtures")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def fixtures_path() -> str:
    return FIXTURES
