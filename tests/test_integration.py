"""End-to-end tests for the xterm-watcher flow (pivot 2026-07-04).

The model is:
- _start_cc spawns `xterm -T aemeath-claude -e claude`
- XID is captured via xdotool (mocked here)
- X11TitleWatcher polls xterm title; TitleRegex maps title -> PetState
- watcher drives the state machine via StateTrigger

We bypass real xterm/popen by injecting fake XtermSpawner.
The old permission-dialog / _cc_poll tests are removed because the
stream-consumer path was deleted; this flow does NOT pipe CC stdout
into aemeath.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock

import pytest
from PyQt6.QtWidgets import QApplication

from aemeath.main import build_app
from pet.state_machine import PetState, EVENT


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def test_build_app_runs_idle(qapp):
    orch = build_app(show_window=False)
    assert orch.window.state() == PetState.IDLE


def test_cc_task_xterm_spawner_invoked(qapp, monkeypatch, tmp_path):
    """right-click cc_task must call XtermSpawner.spawn() with safe_zone as cwd."""
    orch = build_app(show_window=False)
    orch.settings.safe_zones = [
        type("Z", (), {"name": "tmp", "path": str(tmp_path), "default": True})()
    ]
    fake_spawner = MagicMock()
    fake_spawner.spawn.return_value = 424242
    fake_spawner.pid = 99999
    fake_spawner.is_running.return_value = True
    monkeypatch.setattr("aemeath.main.XtermSpawner", lambda **kw: fake_spawner)
    orch._on_menu_action("cc_task")
    assert fake_spawner.spawn.called, "xterm_spawner.spawn() must be called"


def test_cc_task_uses_safe_zone_default_dir(qapp, monkeypatch, tmp_path):
    """XtermSpawner must be constructed with cwd=safe_zone.default path."""
    orch = build_app(show_window=False)
    captured_cwd = []
    def factory(**kw):
        captured_cwd.append(kw.get("cwd"))
        m = MagicMock()
        m.spawn.return_value = 111
        m.pid = 22
        m.is_running.return_value = True
        return m
    monkeypatch.setattr("aemeath.main.XtermSpawner", factory)
    orch.settings.safe_zones = [
        type("Z", (), {"name": "z", "path": str(tmp_path), "default": True})()
    ]
    orch._on_menu_action("cc_task")
    assert captured_cwd, "XtermSpawner(...) must be instantiated"
    assert str(captured_cwd[0]) == str(tmp_path)


def test_cc_task_no_zone_shows_warning(qapp, monkeypatch):
    """Without safe_zones, _start_cc must show QMessageBox.warning and skip xterm spawn."""
    orch = build_app(show_window=False)
    orch.settings.safe_zones = []
    shown = []
    from PyQt6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **kw: shown.append(1)))
    factory = MagicMock()
    monkeypatch.setattr("aemeath.main.XtermSpawner", factory)
    orch._on_menu_action("cc_task")
    assert shown, "warning dialog must be shown"
    assert not factory.called, "XtermSpawner must NOT be constructed"


def test_cc_task_toggles_xterm_when_already_running(qapp, monkeypatch, tmp_path):
    """If user re-clicks cc_task while xterm is alive, kill it and stop polling."""
    orch = build_app(show_window=False)
    orch.settings.safe_zones = [
        type("Z", (), {"name": "z", "path": str(tmp_path), "default": True})()
    ]
    fake = MagicMock()
    fake.spawn.return_value = 1
    fake.is_running.return_value = True
    monkeypatch.setattr("aemeath.main.XtermSpawner", lambda **kw: fake)

    orch._on_menu_action("cc_task")  # first click → spawn
    orch._on_menu_action("cc_task")  # second click → kill + stop
    assert fake.kill.called, "prior xterm must be killed on second click"


def test_xterm_title_thinking(qapp):
    """Title 'claude [thinking]' → CLI_THINKING after CC_START."""
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from pet.state_trigger import StateTrigger
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [thinking]")
    orch.sm.on_event(EVENT.CC_START)
    StateTrigger(sm=orch.sm, primary=orch._title_poll, fallback=None,
                 window=orch.window).tick()
    assert orch.sm.state == PetState.CLI_THINKING


def test_xterm_title_done(qapp):
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from pet.state_trigger import StateTrigger
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [done]")
    orch.sm.on_event(EVENT.CC_START)
    StateTrigger(sm=orch.sm, primary=orch._title_poll, fallback=None,
                 window=orch.window).tick()
    assert orch.sm.state == PetState.CLI_CELEBRATE


def test_xterm_title_error(qapp):
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from pet.state_trigger import StateTrigger
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [error]")
    orch.sm.on_event(EVENT.CC_START)
    StateTrigger(sm=orch.sm, primary=orch._title_poll, fallback=None,
                 window=orch.window).tick()
    assert orch.sm.state == PetState.CLI_ERROR


# ---- Bug 2 / dev-doc/14 §2 ------------------------------------------------
# Music must stop when the carousel action leaves ameath (auto-tick or
# user menu pick).  Tested by spying on sound.music.stop() across a
# full Orchestrator wiring.  NOTE: also patch play_voice_for_action —
# the real call constructs a QMediaPlayer which hangs in offscreen
# mode (see aemeath-4-bug-batch memory / dev-doc/13 §2).

def test_carousel_tick_leaving_ameath_stops_music(qapp, monkeypatch):
    """Regression: Bug 2 / dev-doc/14 — when the carousel auto-ticks
    away from idx 5 (ameath) to idx 0 (idle1), music.stop() must fire."""
    orch = build_app(show_window=False)
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    # Manually drive _on_idle_variant_changed at idx 5 then idx 0.
    orch._on_idle_variant_changed(5)  # ameath — must NOT stop
    orch._on_idle_variant_changed(0)  # idle1  — must stop
    assert stops == [1], f"music.stop() must fire exactly once when leaving ameath; got {stops!r}"


def test_carousel_tick_to_ameath_does_not_stop_music(qapp, monkeypatch):
    """Sanity: ameath → music.stop() must NOT fire (Bug 2 spec)."""
    orch = build_app(show_window=False)
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    orch._on_idle_variant_changed(5)  # ameath
    assert stops == [], f"music.stop() must NOT fire on entering ameath; got {stops!r}"


def test_user_picks_non_ameath_action_stops_music(qapp, monkeypatch):
    """End-to-end: right-click idle1 stops music if it was playing
    (Bug 2 / dev-doc/14 §2)."""
    orch = build_app(show_window=False)
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    orch._play_action("idle1")
    assert stops == [1], f"music.stop() must fire on user pick of non-ameath; got {stops!r}"


def test_user_picks_ameath_does_not_stop_music(qapp, monkeypatch):
    """Sanity: right-click ameath does NOT stop music (it actually
    starts it)."""
    orch = build_app(show_window=False)
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    plays = []
    monkeypatch.setattr(orch.sound, "play_music_now", lambda: plays.append(1))
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    orch._play_action("ameath")
    assert stops == [], f"music.stop() must NOT fire on picking ameath; got {stops!r}"
    assert plays == [1], "music.play_music_now() must fire on picking ameath"
