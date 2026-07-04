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

from pathlib import Path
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


# ---- Bug 5 / dev-doc/15 ---------------------------------------------------
# After xterm dies OR CC reaches a terminal state (CC_DONE / CC_ERROR),
# _title_poll must stop the poll timer + detach the watcher — otherwise
# the 1-second poll keeps firing CC_DONE in IDLE, and every emit calls
# window.set_state(IDLE) → carousel reset → idle1.gif + 嗯.wav replay
# forever (user's report: "ameath 一直重复 嗯.wav 并进入 idle1").

def test_title_poll_stops_after_xterm_dies(qapp, monkeypatch):
    """Regression: Bug 5 — xterm closes externally, _title_poll emits
    CC_DONE once then returns None on subsequent ticks (poll timer
    stopped, watcher detached)."""
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from unittest.mock import MagicMock
    # Inject a fake spawner whose is_running() reports False (dead).
    spawner = MagicMock()
    spawner.pid = 99999
    spawner.is_running.return_value = False
    orch.xterm_spawner = spawner
    # Attach a watcher whose reader returns None (title unreadable).
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: None)
    # Simulate CC_START so state is CLI_THINKING.
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    assert orch.sm.state == PetState.CLI_THINKING
    # First poll → CC_DONE.
    assert orch._title_poll() == EVENT.CC_DONE
    # Polling must be stopped.
    assert orch.cc_poll_timer is None, "cc_poll_timer must be stopped"
    assert orch.title_watcher is None, "title_watcher must be detached"
    # Subsequent polls return None (no more events).
    assert orch._title_poll() is None
    assert orch._title_poll() is None


def test_title_poll_stops_after_terminal_state_done(qapp):
    """Regression: Bug 5 — title 'claude [done]' → CC_DONE once, then
    polling stops."""
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from unittest.mock import MagicMock
    spawner = MagicMock()
    spawner.pid = 99999
    spawner.is_running.return_value = True   # xterm still alive
    orch.xterm_spawner = spawner
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [done]")
    orch.sm.on_event(EVENT.CC_START)  # → CLI_THINKING
    orch.window.set_state(orch.sm.state)
    assert orch._title_poll() == EVENT.CC_DONE
    assert orch.cc_poll_timer is None
    assert orch.title_watcher is None


def test_title_poll_stops_after_terminal_state_error(qapp):
    """Regression: Bug 5 — title 'claude [error]' → CC_ERROR once,
    polling stops."""
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from unittest.mock import MagicMock
    spawner = MagicMock()
    spawner.pid = 99999
    spawner.is_running.return_value = True
    orch.xterm_spawner = spawner
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [error]")
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    assert orch._title_poll() == EVENT.CC_ERROR
    assert orch.cc_poll_timer is None
    assert orch.title_watcher is None


def test_title_poll_keeps_polling_on_thinking(qapp):
    """Sanity: while CC is thinking, polling must NOT stop."""
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from PyQt6.QtCore import QTimer
    from unittest.mock import MagicMock
    spawner = MagicMock()
    spawner.pid = 99999
    spawner.is_running.return_value = True
    orch.xterm_spawner = spawner
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [thinking]")
    # _start_cc creates the cc_poll_timer; in this test we shortcut
    # and create one directly to model the post-CC_START state.
    orch.cc_poll_timer = QTimer(orch.window)
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    # Two consecutive polls: both should return CC_THINKING.
    assert orch._title_poll() == EVENT.CC_THINKING
    assert orch.cc_poll_timer is not None
    assert orch.title_watcher is not None
    assert orch._title_poll() == EVENT.CC_THINKING


def test_carousel_not_reset_after_cc_done(qapp, monkeypatch):
    """End-to-end: Bug 5 — after CC exits, carousel must keep cycling
    its 6-action loop (idle1→idle2→…) and NOT be reset to idle1 by
    residual CC_DONE events."""
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from unittest.mock import MagicMock
    spawner = MagicMock()
    spawner.pid = 99999
    spawner.is_running.return_value = False   # xterm already dead
    orch.xterm_spawner = spawner
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: None)
    # Drive CC_START → CC_DONE manually.
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    orch.sm.on_event(EVENT.CC_DONE)
    orch.window.set_state(orch.sm.state)
    orch.sm.on_event(EVENT.TIMEOUT_5S)         # → IDLE
    orch.window.set_state(orch.sm.state)
    # Carousel reset by entering IDLE.
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    assert orch.sm.state == PetState.IDLE
    # Manually advance carousel to idx=2 (idle3).
    orch._on_idle_variant_changed(2)
    assert Path(orch.window._movie.fileName()).name == "idle3.gif"
    # Multiple residual "polls" must not reset it back to idle1.
    for _ in range(5):
        orch._title_poll()
    # Bug 5 fix: _stop_cc_polling() detaches watcher, so subsequent
    # polls return None and the carousel index stays at 2.
    assert Path(orch.window._movie.fileName()).name == "idle3.gif"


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
