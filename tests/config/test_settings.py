import json
from pathlib import Path
import pytest
from src.config.settings import AppSettings, CodeCli, ChatApi, SafeZone, load_settings, save_settings


def test_roundtrip(tmp_path: Path):
    cfg = AppSettings(
        code_cli=CodeCli(base_url="https://api.x", api_key="k", model="claude-x"),
        chat_api=ChatApi(base_url="https://api.y", api_key="k2", model="haiku"),
        safe_zones=[SafeZone(name="p", path="/home/me/projects", default=True)],
    )
    p = tmp_path / "settings.json"
    save_settings(cfg, p)
    loaded = load_settings(p)
    assert loaded.code_cli.model == "claude-x"
    assert loaded.safe_zones[0].is_relative_to_zone(Path("/home/me/projects/foo")) is True


def test_load_missing_returns_default(tmp_path: Path):
    cfg = load_settings(tmp_path / "nope.json")
    assert cfg.code_cli.api_key == ""


def test_is_relative_to_zone_blocks_traversal(tmp_path: Path):
    z = SafeZone(name="p", path="/home/me/projects", default=True)
    assert z.is_relative_to_zone(Path("/home/me/projects/foo")) is True
    assert z.is_relative_to_zone(Path("/home/me/projects/../etc/passwd")) is False
    assert z.is_relative_to_zone(Path("/etc/passwd")) is False