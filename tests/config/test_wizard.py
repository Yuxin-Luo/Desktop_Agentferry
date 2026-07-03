from pathlib import Path
from src.config.wizard import run_first_time


def test_wizard_creates_settings(tmp_path: Path, monkeypatch):
    inputs = iter(["/home/me/projects", "/home/me/sandbox", "", "", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    out = tmp_path / "settings.json"
    cfg = run_first_time(out)
    assert len(cfg.safe_zones) == 2
    assert out.exists()
