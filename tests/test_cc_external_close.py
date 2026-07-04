"""Regression test for Issue 1 (CC close stuck at CLI_THINKING):

When the user closes xterm externally (window 'X' or Ctrl-D in claude),
the xterm process dies but our xterm_spawner.is_running() returns False.
The title watcher returns None (window is gone).  Without the fix, no
event would be fired and the pet would stay at CLI_THINKING for 60s
until the state timeout fires.  With the fix, _title_poll detects the
dead xterm and returns EVENT.CC_DONE immediately, transitioning the
pet to CLI_CELEBRATE → IDLE within ~5 seconds.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock

import pytest
from PyQt6.QtWidgets import QApplication

from aemeath.main import build_app
from pet.state_machine import PetState, EVENT
from pet.state_trigger import StateTrigger
from utils.x11_title_watch import X11TitleWatcher


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def test_xterm_external_close_fires_cc_done(qapp, monkeypatch, tmp_path):
    orch = build_app(show_window=False)
    orch.settings.safe_zones = [
        type("Z", (), {"name":"z","path":str(tmp_path),"default":True})()
    ]
    # Inject a "dead" xterm spawner (polled but process gone).
    dead = MagicMock()
    dead.is_running.return_value = False
    orch.xterm_spawner = dead
    # Title reader returns None (no window to query).
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: None)

    orch.sm.on_event(EVENT.CC_START)  # IDLE -> CLI_THINKING
    assert orch.sm.state == PetState.CLI_THINKING

    StateTrigger(sm=orch.sm, primary=orch._title_poll, fallback=None,
                 window=orch.window).tick()

    # Should fire CC_DONE → CLI_CELEBRATE
    assert orch.sm.state == PetState.CLI_CELEBRATE


def test_xterm_alive_no_title_match_remains_in_state(qapp, tmp_path):
    """If xterm is alive but title is unreadable, stay put (don't fire
    spurious CC_DONE)."""
    orch = build_app(show_window=False)
    orch.settings.safe_zones = [
        type("Z", (), {"name":"z","path":str(tmp_path),"default":True})()
    ]
    alive = MagicMock()
    alive.is_running.return_value = True
    orch.xterm_spawner = alive
    orch.title_watcher = X11TitleWatcher(xterm_xid=0, reader=lambda: None)

    orch.sm.on_event(EVENT.CC_START)
    StateTrigger(sm=orch.sm, primary=orch._title_poll, fallback=None,
                 window=orch.window).tick()
    # Should NOT have transitioned out of CLI_THINKING
    assert orch.sm.state == PetState.CLI_THINKING


def test_no_xterm_watcher_no_spawner_returns_none(qapp, tmp_path):
    """Defensive: when both xterm_spawner and title_watcher are None,
    _title_poll returns None (no event fired)."""
    orch = build_app(show_window=False)
    orch.xterm_spawner = None
    orch.title_watcher = None
    orch.sm.on_event(EVENT.CC_START)
    out = orch._title_poll()
    assert out is None
