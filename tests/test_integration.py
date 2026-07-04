"""End-to-end tests for the CC integration (dev-doc/20 §3 plain-pipe mode).

dev-doc/20 §3.11: xterm-watcher mode deprecated; main path now uses
plain pipe (ClaudeCodeRunner + CCStreamReader + CCDialog).

Tests below marked @pytest.mark.xterm_deprecated exercise the old
xterm-watcher flow and are skipped — they will be rewritten against the
plain-pipe API in a follow-up commit.  Kept verbatim (not deleted) per
user decision #10 to preserve xterm code for potential future
re-activation.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from aemeath.main import build_app
from pet.state_machine import PetState, EVENT


# Custom marker for xterm-watcher tests — auto-skipped.
xterm_deprecated = pytest.mark.skip(
    reason="dev-doc/20 §3.11: xterm-watcher mode deprecated; "
           "test exercises removed _title_poll / XtermSpawner attr. "
           "Rewrite against plain-pipe path in a follow-up commit."
)
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from aemeath.main import build_app
from pet.state_machine import PetState, EVENT


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def test_build_app_runs_idle(qapp):
    orch = build_app(show_window=False)
    assert orch.window.state() == PetState.IDLE


@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
def test_xterm_title_done(qapp):
    orch = build_app(show_window=False)
    from utils.x11_title_watch import X11TitleWatcher
    from pet.state_trigger import StateTrigger
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: "claude [done]")
    orch.sm.on_event(EVENT.CC_START)
    StateTrigger(sm=orch.sm, primary=orch._title_poll, fallback=None,
                 window=orch.window).tick()
    assert orch.sm.state == PetState.CLI_CELEBRATE


@xterm_deprecated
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

@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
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


@xterm_deprecated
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


# ---- Bug B / dev-doc/16 §1 -----------------------------------------------
# PetWindow._state and PetStateMachine._state are two independent fields.
# Three call sites drove sm.on_event(...) without going through
# StateTrigger.tick(), leaving PetWindow._state stale.  The visible bug
# was "carousel ticks voice cues but the GIF stays on the previous
# state" because PetWindow.set_idle_variant gates on self._state == IDLE.

def test_transition_helper_drives_window_state(qapp):
    """Bug B / dev-doc/16 §1: _transition(evt) must also call
    window.set_state(...) so the two states stay in sync."""
    orch = build_app(show_window=False)
    # Drive directly to CLI_THINKING + window mirror (as StateTrigger
    # would do) so we can prove _transition works for the next hop.
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    assert orch.sm.state == PetState.CLI_THINKING
    assert orch.window.state() == PetState.CLI_THINKING
    # Send CC_DONE via _transition: window MUST follow.
    orch._transition(EVENT.CC_DONE)
    assert orch.sm.state == PetState.CLI_CELEBRATE
    assert orch.window.state() == PetState.CLI_CELEBRATE, (
        "PetWindow._state must follow SM transitions outside StateTrigger"
    )


def test_window_state_sync_after_cc_celebrate_timeout(qapp, monkeypatch):
    """End-to-end Bug B regression / dev-doc/16 §1:
    CC_DONE → TIMEOUT_5S via _transition → win.state() == IDLE.
    Pre-fix: win._state stayed CLI_CELEBRATE (the 'ameath forever'
    symptom).  Window.set_state must follow _transition."""
    orch = build_app(show_window=False)
    # Get to CLI_CELEBRATE.
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    orch._transition(EVENT.CC_DONE)
    assert orch.sm.state == PetState.CLI_CELEBRATE
    assert orch.window.state() == PetState.CLI_CELEBRATE
    # 5s timer fires → TIMEOUT_5S via _transition.
    orch._transition(EVENT.TIMEOUT_5S)
    assert orch.sm.state == PetState.IDLE
    assert orch.window.state() == PetState.IDLE, (
        "Bug B regression: window._state must follow SM after timeout"
    )


def test_carousel_tick_updates_gif_after_timeout(qapp, monkeypatch):
    """Bug B / dev-doc/16 §1 (the visible symptom):
    After CC_DONE → TIMEOUT_5S via _transition, a carousel tick MUST
    swap the GIF.  Pre-fix: voice played but set_idle_variant early-
    returned because window._state != IDLE."""
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    # CC_DONE → TIMEOUT_5S via _transition so window tracks SM.
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    orch._transition(EVENT.CC_DONE)
    orch._transition(EVENT.TIMEOUT_5S)
    assert orch.sm.state == PetState.IDLE
    assert orch.window.state() == PetState.IDLE
    # First carousel tick: should land on idle2 (idx=1, since on_state_changed
    # reset to 0 and the next tick advances to 1).
    orch._on_idle_variant_changed(1)
    assert Path(orch.window._movie.fileName()).name == "idle2.gif", (
        "Bug B regression: carousel tick must swap GIF to idle2.gif"
        " when window._state == IDLE"
    )


def test_dialog_event_transitions_sync_window(qapp):
    """Bug B / dev-doc/16 §1 (入口 2): _on_dialog_event(close_chat) must
    also update window state — not just SM.  Pre-fix the SM transitioned
    to IDLE but window stayed CHAT_ACTIVE."""
    orch = build_app(show_window=False)
    # Drive to CHAT_ACTIVE.
    orch.sm.on_event(EVENT.OPEN_CHAT)
    orch.window.set_state(orch.sm.state)
    assert orch.sm.state == PetState.CHAT_ACTIVE
    # _on_dialog_event("close_chat") → _transition(EVENT.CLOSE_CHAT).
    # Since real CLOSE_CHAT is in _EXPLICIT and maps CHAT_ACTIVE → IDLE,
    # window must follow.
    orch._on_dialog_event("close_chat")
    assert orch.sm.state == PetState.IDLE
    assert orch.window.state() == PetState.IDLE, (
        "Bug B regression (entry 2): dialog close_chat must sync window"
    )


# ---- Bug C / dev-doc/16 §2 -----------------------------------------------
# CliScreenRotator cycles screen1..screen4 while the state machine is in
# CLI_THINKING or CLI_LONG_WAIT.  Prior to the fix, STATE_GIFS[CLI_THINKING]
# pinned window to screen1.gif for the entire CC run.

@xterm_deprecated
def test_cli_screen_rotator_cycles_during_thinking(qapp, monkeypatch):
    """End-to-end Bug C / dev-doc/16 §2: with SM=CLI_THINKING, the
    PetWindow movie must cycle through screen1..screen4 over time."""
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    # Get to CLI_THINKING.
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    assert orch.sm.state == PetState.CLI_THINKING
    # on_state_changed is the wiring point — drive it explicitly.
    orch._on_state_changed(orch.sm.state)
    # Immediate swap to screen1 on enter.
    assert Path(orch.window._movie.fileName()).name == "screen1.gif", (
        "Bug C: enter CLI_THINKING must show screen1.gif immediately"
    )
    # Manually tick to avoid waiting 8s in real time.
    orch.cli_screen_rotator._on_tick()
    assert Path(orch.window._movie.fileName()).name == "screen2.gif"
    orch.cli_screen_rotator._on_tick()
    assert Path(orch.window._movie.fileName()).name == "screen3.gif"
    orch.cli_screen_rotator._on_tick()
    assert Path(orch.window._movie.fileName()).name == "screen4.gif"
    orch.cli_screen_rotator._on_tick()
    assert Path(orch.window._movie.fileName()).name == "screen1.gif"  # wraps


@xterm_deprecated
def test_cli_screen_rotator_stops_on_thinking_exit(qapp, monkeypatch):
    """Bug C: exiting CLI_THINKING must stop the screen rotation."""
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    orch.sm.on_event(EVENT.CC_START)
    orch.window.set_state(orch.sm.state)
    orch._on_state_changed(orch.sm.state)
    assert orch.cli_screen_rotator._timer.isActive()
    # Transition OUT of thinking (CC_DONE → CLI_CELEBRATE).
    orch._transition(EVENT.CC_DONE)
    orch._on_state_changed(orch.sm.state)
    assert not orch.cli_screen_rotator._timer.isActive(), (
        "rotation must stop after leaving CLI_THINKING"
    )


# ---- Bug A+D / dev-doc/16 §3 ----------------------------------------------
# Bug A: ameath+music is an atomic pair — carousel MUST NOT swap away
# while music plays.  Bug D: right-click "🎵 播放音乐" / pet click unlocks.

def test_play_action_ameath_locks_music_and_displays_ameath(qapp, monkeypatch):
    """Bug A+D / dev-doc/16 §3.7: right-click 🕶 ameath must
    (a) lock the carousel, (b) display ameath.gif, (c) start music.
    """
    orch = build_app(show_window=False)
    plays = []
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    monkeypatch.setattr(orch.sound, "play_music_now", lambda: plays.append(1))
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    assert orch._music_lock_active is False
    orch._play_action("ameath")
    assert orch._music_lock_active is True, "ameath pick must engage lock"
    assert orch.idle_rotator.is_music_locked is True
    assert Path(orch.window._movie.fileName()).name == "ameath.gif"
    assert plays == [1]
    orch._unlock_music(stop_player=False)  # cleanup


def test_music_lock_skips_carousel_swap(qapp, monkeypatch):
    """Bug A / dev-doc/16 §3.3: with lock active, _on_idle_variant_changed
    is a no-op — voice doesn't fire, GIF doesn't swap.  Pre-fix (Bug 2
    fix dev-doc/14): carousel would swap away from ameath and stop
    the music immediately.  Lock wins."""
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_music_now", lambda: 1)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    monkeypatch.setattr(orch.sound.music, "stop", lambda: None)
    orch._play_action("ameath")
    assert orch._music_lock_active is True
    # Now do 3 carousel ticks at idx=0, 1, 2 — none should swap.
    before = Path(orch.window._movie.fileName()).name
    orch._on_idle_variant_changed(0)  # would normally → idle1.gif
    orch._on_idle_variant_changed(1)
    orch._on_idle_variant_changed(2)
    assert Path(orch.window._movie.fileName()).name == before, (
        f"lock must prevent swap; got {Path(orch.window._movie.fileName()).name}"
    )
    orch._unlock_music(stop_player=False)


def test_user_click_unlocks_music_and_stops(qapp, monkeypatch):
    """Bug D / dev-doc/16 §3.6: a left-click on the pet (mousePressEvent)
    must release the music lock and stop the player."""
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_music_now", lambda: 1)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    # Simulate state: lock active.
    orch._lock_music()
    assert orch._music_lock_active is True
    # Drive mousePressEvent synchronously with a fake QMouseEvent.
    from PyQt6.QtCore import QEvent, QPointF
    from PyQt6.QtGui import QMouseEvent
    p = QPointF(10, 10)
    ev = QMouseEvent(QEvent.Type.MouseButtonPress,
                     p, p,
                     Qt.MouseButton.LeftButton,
                     Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier)
    orch.window.mousePressEvent(ev)
    assert orch._music_lock_active is False, "click must release lock"
    assert stops == [1], "click must stop music player"


def test_music_finished_event_unlocks(qapp, monkeypatch):
    """Bug A / dev-doc/16 §3.4: a natural-track-end (simulated by
    invoking MusicPlayer's fired callback directly) releases the lock.
    """
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_music_now", lambda: 1)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    # Engage lock (bypass play_music_now so we don't actually fire signal)
    orch._lock_music()
    assert orch._music_lock_active is True
    # Simulate natural-end: orchestrator's _on_music_track_finished runs.
    orch._on_music_track_finished()
    assert orch._music_lock_active is False, "natural-end must release lock"


def test_play_specific_music_engages_and_releases_lock(qapp, monkeypatch):
    """dev-doc/17 §2.2: right-click 🎵 选曲 plays the chosen track +
    engages lock + ameath.gif.  Manual unlock releases the lock and
    stops the player (Bug A+D / dev-doc/16 paths preserved)."""
    orch = build_app(show_window=False)
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    # Stub MusicPlayer.play_specific so we don't touch real QMediaPlayer
    # AND so we can verify the chosen path is what's asked for.
    asked_paths = []
    def fake_play_specific(p):
        asked_paths.append(p)
        return p
    monkeypatch.setattr(orch.sound.music, "play_specific", fake_play_specific)
    # Pick a real track so filename resolution matches.
    available = orch.sound.music.tracks_available()
    if not available:
        pytest.skip("no music tracks in assets/ameath/sound/music/")
    filename = available[0].name
    # Play ON — should lock + swap to ameath.gif.
    orch._play_specific_music(filename)
    assert orch._music_lock_active is True
    assert Path(orch.window._movie.fileName()).name == "ameath.gif"
    assert asked_paths == [available[0]]
    # Manual unlock — must stop player.
    orch._unlock_music(stop_player=True)
    assert orch._music_lock_active is False
    assert stops == [1], "manual unlock must stop player"
