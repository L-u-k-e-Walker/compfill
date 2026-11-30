from pathlib import Path

import pytest

from compfill import plotstyle

plotstyle.apply()

VERIFICATION_DIR = Path(__file__).resolve().parents[1] / "reports" / "verification"


@pytest.fixture(scope="session")
def vdir():
    VERIFICATION_DIR.mkdir(parents=True, exist_ok=True)
    return VERIFICATION_DIR
