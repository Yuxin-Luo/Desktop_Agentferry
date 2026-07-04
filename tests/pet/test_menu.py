import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QMenu
import pytest

from pet.menu import build_pet_menu, PLAY_ACTION_LABELS
from config.settings import AppSettings


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_menu_has_expected_actions(app):
    captured = []
    m = build_pet_menu(on_action=captured.append)
    titles = [a.text() for a in m.actions() if a.text()]
    for needle in ["打开对话", "安全区", "Claude Code 任务", "设置", "查看日志", "退出"]:
        assert any(needle in t for t in titles), f"missing: {needle}"


def test_menu_emits_on_action(app):
    seen = []
    m = build_pet_menu(on_action=seen.append)
    # trigger action programmatically
    for a in m.actions():
        if "打开对话" in (a.text() or ""):
            a.trigger()
            break
    assert "open_chat" in seen


def test_menu_has_action_submenu(app):
    """'🎬 动作' submenu must be present and contain all 6 actions
    (dev-doc/12 §3)."""
    m = build_pet_menu(on_action=lambda *a: None)
    submenu = None
    for a in m.actions():
        if a.menu() is not None and "动作" in (a.text() or ""):
            submenu = a.menu()
            break
    assert submenu is not None, "missing 🎬 动作 submenu"
    items = [a.text() for a in submenu.actions()]
    for k in PLAY_ACTION_LABELS:
        assert any(k in t for t in items), f"missing play action: {k}"


def test_menu_action_submenu_emits_play_keys(app):
    """Clicking each submenu item triggers on_action('play:<key>')."""
    seen = []
    m = build_pet_menu(on_action=seen.append)
    submenu = None
    for a in m.actions():
        if a.menu() is not None and "动作" in (a.text() or ""):
            submenu = a.menu()
            break
    assert submenu is not None
    for child in submenu.actions():
        child.trigger()
    assert any(s.startswith("play:") for s in seen)
    # 6 children = 6 keys
    play_keys = [s for s in seen if s.startswith("play:")]
    assert len(play_keys) == 6


def test_mute_checked_reflects_settings(app):
    """If voice_enabled=False, mute item must show checked=True."""
    settings = AppSettings()
    settings.sound.voice_enabled = False
    m = build_pet_menu(on_action=lambda *a: None, settings=settings)
    mute = None
    for a in m.actions():
        if "静音" in (a.text() or ""):
            mute = a
            break
    assert mute is not None
    assert mute.isChecked()
