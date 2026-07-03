"""Safe-zone path enforcement using pathlib.is_relative_to (defeats ../ traversal)."""
from __future__ import annotations
from pathlib import Path
from typing import List, Optional

from src.config.settings import SafeZone


class OutsideSafeZone(Exception):
    pass


def resolve_zone(path: Path, zones: List[SafeZone]) -> Optional[SafeZone]:
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):
        return None
    for z in zones:
        try:
            if p.is_relative_to(Path(z.path).resolve()):
                return z
        except (OSError, ValueError):
            continue
    return None


def assert_within(path: Path, zones: List[SafeZone]) -> None:
    if resolve_zone(path, zones) is None:
        raise OutsideSafeZone(f"path {path} is outside all configured safe zones")
