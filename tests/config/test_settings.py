import json
from pathlib import Path
import pytest
from config.settings import AppSettings, CodeCli, ChatApi, CcConfig, SafeZone, load_settings, save_settings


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
    # dev-doc/20 §3.5: cc section defaults to empty list, not None.
    assert cfg.cc == CcConfig(safe_tools=[])


def test_is_relative_to_zone_blocks_traversal(tmp_path: Path):
    z = SafeZone(name="p", path="/home/me/projects", default=True)
    assert z.is_relative_to_zone(Path("/home/me/projects/foo")) is True
    assert z.is_relative_to_zone(Path("/home/me/projects/../etc/passwd")) is False
    assert z.is_relative_to_zone(Path("/etc/passwd")) is False


# ---- dev-doc/20 §3.5: cc section ------------------------------------------

def test_load_settings_with_cc_section(tmp_path: Path):
    """If settings.json contains a 'cc' section, load it into CcConfig."""
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({
        "code_cli": {},
        "chat_api": {},
        "safe_zones": [],
        "sound": {},
        "cc": {"safe_tools": ["WebSearch", "WebFetch"]},
    }))
    loaded = load_settings(p)
    assert loaded.cc.safe_tools == ["WebSearch", "WebFetch"]


def test_save_round_trip_preserves_cc(tmp_path: Path):
    """Saving AppSettings with cc.safe_tools and reloading must preserve them."""
    cfg = AppSettings(cc=CcConfig(safe_tools=["WebSearch"]))
    p = tmp_path / "settings.json"
    save_settings(cfg, p)
    raw = json.loads(p.read_text())
    assert "cc" in raw
    assert raw["cc"]["safe_tools"] == ["WebSearch"]
    loaded = load_settings(p)
    assert loaded.cc.safe_tools == ["WebSearch"]


def test_load_settings_without_cc_section_uses_default(tmp_path: Path):
    """Old settings.json without 'cc' must still load (back-compat)."""
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({
        "code_cli": {"api_key": "k"},
        "chat_api": {},
        "safe_zones": [],
        "sound": {},
    }))
    loaded = load_settings(p)
    assert loaded.cc == CcConfig(safe_tools=[])
    assert loaded.code_cli.api_key == "k"