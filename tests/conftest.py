import os
import pytest

@pytest.fixture(scope="session", autouse=True)
def _force_offscreen_qt():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
