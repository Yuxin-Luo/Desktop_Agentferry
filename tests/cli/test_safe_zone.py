from pathlib import Path
import pytest

from src.cli.safe_zone import resolve_zone, OutsideSafeZone, assert_within
from src.config.settings import SafeZone


@pytest.fixture
def zones():
    return [SafeZone(name="p", path="/home/me/projects")]


def test_resolve_zone(zones):
    assert resolve_zone(Path("/home/me/projects/foo"), zones) is not None
    assert resolve_zone(Path("/etc/passwd"), zones) is None


def test_assert_within_blocks_traversal(zones):
    with pytest.raises(OutsideSafeZone):
        assert_within(Path("/home/me/projects/../etc"), zones)
    # allow safe path
    assert_within(Path("/home/me/projects/x.py"), zones)
