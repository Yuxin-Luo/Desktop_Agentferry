import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
import pytest
from unittest.mock import MagicMock

from aemeath.main import build_app
from pet.state_machine import PetState, EVENT


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def test_build_app_runs_idle(qapp):
    orch = build_app(show_window=False)
    assert orch.window.state() == PetState.IDLE


def test_pet_reacts_to_fake_cc_event(qapp):
    orch = build_app(show_window=False)
    orch.inject_fake_event("CC_START")  # test-only helper
    QTimer.singleShot(100, orch.app.quit)
    orch.app.exec()
    assert orch.window.state() == PetState.CLI_THINKING


def test_permission_dialog_denied_blocks_event(qapp, monkeypatch):
    """permission_ask + user denies -> _cc_poll returns None, state stays IDLE."""
    from cli import permission_dialog as pd

    orch = build_app(show_window=False)

    # _cc_poll drains events from cc_stream.queue, so we bypass the QThread
    # by injecting a fake stream that returns the events directly.
    class _FakeStream:
        def drain(self):
            return [{"type": "raw", "data": {
                "type": "permission_ask",
                "description": "写入文件 /tmp/test.txt",
            }}]
    orch.cc_stream = _FakeStream()
    orch.cc_runner = MagicMock()

    monkeypatch.setattr(pd, "ask", lambda *a, **kw: False)
    result = orch._cc_poll()
    assert result is None, "permission denied should yield None"
    assert orch.sm.state == PetState.IDLE


def test_permission_dialog_approved_continues_processing(qapp, monkeypatch):
    """permission_ask + user approves -> dialog called with description, event returned."""
    from cli import permission_dialog as pd

    orch = build_app(show_window=False)

    class _FakeStream:
        def drain(self):
            return [{"type": "raw", "data": {
                "type": "permission_ask",
                "description": "写入文件 /tmp/test.txt",
            }}]
    orch.cc_stream = _FakeStream()
    orch.cc_runner = MagicMock()

    captured_desc = []
    def capture_ask(parent, desc):
        captured_desc.append(desc)
        return True
    monkeypatch.setattr(pd, "ask", capture_ask)

    result = orch._cc_poll()
    assert result == EVENT.CC_THINKING, "approved permission should return CC_THINKING event"
    assert "写入文件" in captured_desc[0]
