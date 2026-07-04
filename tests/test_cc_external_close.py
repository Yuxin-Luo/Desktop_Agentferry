"""Regression test for Issue 1 (CC close stuck at CLI_THINKING).

dev-doc/20 §3.11: xterm-watcher mode deprecated; the entire file is
skipped because all 3 tests exercise the removed _title_poll /
xterm_spawner / title_watcher attributes.  These will be rewritten
against the plain-pipe path in a follow-up commit (cc_process_dies
equivalents).  Kept verbatim per user decision #10 to preserve xterm
code for potential future re-activation.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


pytestmark = pytest.mark.skip(
    reason="dev-doc/20 §3.11: xterm-watcher mode deprecated; all tests "
           "exercise removed _title_poll / xterm_spawner / title_watcher "
           "attributes.  Rewrite against plain-pipe path in a follow-up."
)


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
