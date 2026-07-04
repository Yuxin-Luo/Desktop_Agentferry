"""Tests for XtermSpawner — spy-free, monkeypatch subprocess.* calls.

We fake out both `subprocess.Popen` (xterm itself) and
`subprocess.check_output` (xdotool search) so tests never spawn a
real terminal window.

dev-doc/20 §3.11: xterm-watcher mode deprecated; main path now uses
plain pipe (ClaudeCodeRunner + CCStreamReader + CCDialog).  These tests
are kept (file not deleted) for potential future re-activation but are
currently skipped to keep pytest green.
"""
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from cli.xterm_spawner import XtermSpawner


# dev-doc/20 §3.11: xterm-watcher mode deprecated; main path now uses
# plain pipe.  Tests skipped for future re-activation.
pytestmark = pytest.mark.skip(
    reason="dev-doc/20 §3.11: xterm-watcher mode deprecated; tests skipped "
           "for potential future re-activation.  See tests/cli/test_runner.py, "
           "test_safe_tools.py, test_question_detector.py, test_cc_dialog.py "
           "for the active plain-pipe test suite."
)


class _FakeXtermPopen:
    def __init__(self, args, cwd=None, env=None, **_):
        self.args = args
        self.cwd = cwd
        self.env = env
        self.pid = 12345
        self._dead = False

    def poll(self):
        return None if not self._dead else 0

    def terminate(self):
        self._dead = True

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self._dead = True


def test_xterm_spawn_invokes_with_title_and_claude(tmp_path, monkeypatch):
    """`xterm -T aemeath-claude --title aemeath-claude -e claude` then xdotool search."""
    popen_mock = MagicMock(return_value=_FakeXtermPopen([]))
    monkeypatch.setattr("cli.xterm_spawner.subprocess.Popen", popen_mock)
    # xdotool search returns an XID immediately
    monkeypatch.setattr(
        "cli.xterm_spawner.subprocess.check_output",
        lambda *a, **kw: b"987654321\n",
    )

    s = XtermSpawner(cwd=tmp_path)
    xid = s.spawn()

    assert xid == 987654321
    args, kwargs = popen_mock.call_args
    cmd = args[0]
    assert cmd[0] == "xterm"
    assert "-T" in cmd and "aemeath-claude" in cmd
    assert "-title" in cmd, "xterm rejects --title (GNU long-form); must be -title single dash"
    assert "--title" not in cmd
    assert "-e" in cmd
    assert "claude" in cmd
    assert kwargs.get("cwd") == str(tmp_path)


def test_xterm_spawn_missing_xterm_raises(monkeypatch):
    """If `xterm` isn't on PATH, spawn raises RuntimeError."""
    monkeypatch.setattr("cli.xterm_spawner.shutil.which", lambda n: None if n == "xterm" else "/bin/xdotool")
    s = XtermSpawner(cwd=Path("/tmp"))
    with pytest.raises(RuntimeError, match="xterm"):
        s.spawn()


def test_xterm_spawn_missing_xdotool_raises(monkeypatch):
    """If `xdotool` isn't on PATH, spawn raises RuntimeError."""
    monkeypatch.setattr("cli.xterm_spawner.shutil.which", lambda n: None if n == "xdotool" else "/usr/bin/xterm")
    s = XtermSpawner(cwd=Path("/tmp"))
    with pytest.raises(RuntimeError, match="xdotool"):
        s.spawn()


def test_xterm_spawn_polls_xdotool_until_xid_appears(tmp_path, monkeypatch):
    """If xdotool initially returns empty (window not mapped yet),
    the spawner keeps polling and eventually finds the XID."""
    popen_mock = MagicMock(return_value=_FakeXtermPopen([]))
    monkeypatch.setattr("cli.xterm_spawner.subprocess.Popen", popen_mock)

    call_count = {"n": 0}
    def fake_xdotool(*args, **kwargs):
        call_count["n"] += 1
        if call_count["n"] < 3:
            # CalledProcessError is what xdotool raises when no match
            raise __import__("subprocess").CalledProcessError(1, "xdotool")
        return b"555000\n"

    # Speed up the polling sleep so test stays fast
    monkeypatch.setattr("cli.xterm_spawner.time.sleep", lambda _s: None)
    monkeypatch.setattr("cli.xterm_spawner.subprocess.check_output", fake_xdotool)

    s = XtermSpawner(cwd=tmp_path)
    xid = s.spawn()
    assert xid == 555000
    assert call_count["n"] >= 3


def test_xterm_spawn_times_out_when_window_never_appears(tmp_path, monkeypatch):
    """If xdotool never finds the window, spawn raises RuntimeError after timeout."""
    popen_mock = MagicMock(return_value=_FakeXtermPopen([]))
    monkeypatch.setattr("cli.xterm_spawner.subprocess.Popen", popen_mock)
    monkeypatch.setattr("cli.xterm_spawner.time.sleep", lambda _s: None)
    monkeypatch.setattr("cli.xterm_spawner.time.monotonic",
                        lambda: 0 if not hasattr(_FakeXtermPopen, "_t") else 100)
    # monotonic always small, so deadline never advances: timeout exhausted
    tick = {"v": 0.0}
    def fake_mono():
        tick["v"] += 100.0
        return tick["v"]
    monkeypatch.setattr("cli.xterm_spawner.time.monotonic", fake_mono)
    monkeypatch.setattr("cli.xterm_spawner.subprocess.check_output",
                        lambda *a, **kw: (_ for _ in ()).throw(
                            __import__("subprocess").CalledProcessError(1, "xdotool")))

    s = XtermSpawner(cwd=tmp_path)
    with pytest.raises(RuntimeError, match="xdotool could not find"):
        s.spawn()


def test_xterm_kill_terminates_proc(monkeypatch):
    """kill() calls terminate() and waits."""
    s = XtermSpawner(cwd=Path("/tmp"))
    fake = _FakeXtermPopen([])
    s._proc = fake
    assert s.is_running()
    s.kill()
    assert s._proc is None
