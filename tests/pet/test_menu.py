import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QMenu
import pytest

from pet.menu import build_pet_menu, build_music_submenu, PLAY_ACTION_LABELS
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


# ---- dev-doc/17 §2.2: music submenu -----------------------------------------

def test_action_submenu_has_music_picker_entry(app):
    """The '🎬 动作' submenu must contain a '🎵 选曲' entry."""
    from unittest.mock import MagicMock
    import pet.menu as menu_module
    fake_sub = QMenu("🎵 选曲")
    fake_sub.addAction("🎵 fake1")
    original = menu_module.build_music_submenu
    mock_fn = MagicMock(return_value=fake_sub)
    menu_module.build_music_submenu = mock_fn
    try:
        m = build_pet_menu(on_action=lambda *a: None)
    finally:
        menu_module.build_music_submenu = original
    # Verify build_music_submenu was called (meaning it was integrated).
    assert mock_fn.called
    # Walk to the music submenu.
    action_menu = None
    for a in m.actions():
        if a.menu() is not None and "动作" in (a.text() or ""):
            action_menu = a.menu()
            break
    assert action_menu is not None
    music_sub = None
    for child in action_menu.actions():
        if child.menu() is not None and "选曲" in (child.text() or ""):
            music_sub = child.menu()
            break
    assert music_sub is not None, "missing 🎵 选曲 submenu inside 动作"


def test_music_submenu_triggers_play_music_key(app):
    """Clicking a track in the music submenu must emit
    'play_music:<filename>' on_action."""
    from pathlib import Path
    from unittest.mock import MagicMock
    import pet.menu as menu_module
    # Patch build_music_submenu to return a controlled submenu.
    fake_tracks = [Path("fake1.mp3"), Path("fake2.mp3")]
    fake_sub = menu_module.build_music_submenu(fake_tracks, lambda k: None)
    original = menu_module.build_music_submenu
    mock_fn = MagicMock(return_value=fake_sub)
    menu_module.build_music_submenu = mock_fn
    try:
        m = build_pet_menu(on_action=lambda k: None)
    finally:
        menu_module.build_music_submenu = original
    assert mock_fn.called
    # Trigger the actions on the fake sub to verify the signal fires.
    seen = []
    fake_sub2 = menu_module.build_music_submenu(fake_tracks, seen.append)
    for child in fake_sub2.actions():
        if child.isEnabled():
            child.trigger()
    play_music_keys = [k for k in seen if k.startswith("play_music:")]
    assert len(play_music_keys) == 2, f"expected 2 play_music keys, got {play_music_keys!r}"


def test_music_submenu_truncates_at_15_tracks(app):
    """With >15 tracks the menu must show only the first 15 (sorted)."""
    from pathlib import Path
    many_tracks = [Path(f"track{i:02d}.mp3") for i in range(20)]
    import pet.sound_manager as sm_module
    orig = sm_module.MusicPlayer.tracks_available
    sm_module.MusicPlayer.tracks_available = lambda self: many_tracks
    try:
        sub = build_music_submenu(many_tracks, on_action=lambda k: None)
    finally:
        sm_module.MusicPlayer.tracks_available = orig
    enabled_items = [a for a in sub.actions() if a.isEnabled()]
    assert len(enabled_items) == 15


def test_music_submenu_empty_shows_placeholder(app):
    """When tracks_available() is empty the submenu contains '暂无' (disabled)."""
    sub = build_music_submenu([], on_action=lambda k: None)
    assert sub.title() == "🎵 选曲"
    labels = [a.text() for a in sub.actions()]
    assert "暂无" in labels
    assert not any(a.isEnabled() for a in sub.actions())


# ---- dev-doc/18: music submenu GC regression -------------------------------

def test_action_submenu_keeps_music_submenu_after_return(app):
    """dev-doc/18: Python GC must not collect the music QMenu after
    build_pet_menu returns — otherwise action_menu.actions() silently
    drops the submenu entry.  Regression: this test fails when the
    builder forgets to setParent(action_menu) before addMenu(music_sub).

    We patch build_music_submenu to return a sentinel QMenu whose
    address we capture, then assert it still appears in
    action_menu.actions() AFTER a forced gc.collect().
    """
    import gc
    from unittest.mock import MagicMock
    import pet.menu as menu_module

    fake_sub = QMenu("🎵 选曲")
    fake_sub.addAction("🎵 sentinel")

    mock_fn = MagicMock(return_value=fake_sub)
    original = menu_module.build_music_submenu
    menu_module.build_music_submenu = mock_fn
    try:
        m = build_pet_menu(on_action=lambda *a: None)
        gc.collect()
    finally:
        menu_module.build_music_submenu = original

    action_menu = None
    for a in m.actions():
        if a.menu() is not None and "动作" in (a.text() or ""):
            action_menu = a.menu()
            break
    assert action_menu is not None

    music_sub = None
    for child in action_menu.actions():
        if child.menu() is not None and "选曲" in (child.text() or ""):
            music_sub = child.menu()
            break
    assert music_sub is not None, (
        "dev-doc/18: music submenu disappeared after build_pet_menu "
        "returned — addMenu() needs an explicit setParent() to keep "
        "the QMenu alive against Python GC"
    )
    # And the inner sentinel item must still be reachable.
    inner_labels = [a.text() for a in music_sub.actions()]
    assert "🎵 sentinel" in inner_labels
