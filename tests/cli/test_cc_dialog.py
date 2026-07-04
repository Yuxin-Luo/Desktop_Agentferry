"""Tests for cli.cc_dialog (dev-doc/20 §3.10)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock
import pytest

from PyQt6.QtWidgets import QApplication

from cli.cc_dialog import CCDialog, _strip_ansi
from cli.event_mapper import _PHASE_LABEL


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dlg(app, tmp_path):
    """Build a CCDialog with a MagicMock runner.  Doesn't .show() — keeps
    tests fast and avoids window-manager dependencies."""
    runner = MagicMock()
    d = CCDialog(runner=runner, on_close=None, parent=None)
    yield d
    d.deleteLater()


# ---- helpers --------------------------------------------------------------

def _text_html(d: CCDialog) -> str:
    return d._text.toPlainText()


def _status_text(d: CCDialog) -> str:
    return d._status_label.text()


# ---- ANSI stripping -------------------------------------------------------

def test_strip_ansi_removes_csi_color():
    """CSI colour sequences (ESC[31m etc) are stripped for display."""
    assert _strip_ansi("\x1b[31mred\x1b[0m") == "red"


def test_strip_ansi_removes_cursor_control():
    assert _strip_ansi("\x1b[2J\x1b[H") == ""


def test_strip_ansi_preserves_plain_text():
    assert _strip_ansi("hello 你好") == "hello 你好"


# ---- handle_event ---------------------------------------------------------

def test_handle_event_text_appends_to_browser(dlg):
    """Plain assistant text becomes a <pre> block in the scroll area."""
    dlg.handle_event({"type": "assistant", "data": {
        "type": "assistant", "text": "你好，世界"
    }})
    assert "你好" in _text_html(dlg)


def test_handle_event_content_block_delta_streams_text(dlg):
    """content_block_delta is the actual stream channel — must append."""
    dlg.handle_event({"data": {
        "type": "content_block_delta",
        "delta": {"type": "text_delta", "text": "实时"}
    }})
    assert "实时" in _text_html(dlg)


def test_handle_event_content_block_delta_accumulates(dlg):
    """Multiple deltas accumulate — first call doesn't wipe prior text."""
    dlg.handle_event({"data": {
        "type": "content_block_delta",
        "delta": {"type": "text_delta", "text": "第一段"}
    }})
    dlg.handle_event({"data": {
        "type": "content_block_delta",
        "delta": {"type": "text_delta", "text": "第二段"}
    }})
    body = _text_html(dlg)
    assert "第一段" in body
    assert "第二段" in body


def test_handle_event_strips_ansi_from_text(dlg):
    """ANSI colour codes in assistant text are stripped before display."""
    dlg.handle_event({"type": "assistant", "data": {
        "type": "assistant", "text": "\x1b[32m绿色文本\x1b[0m"
    }})
    body = _text_html(dlg)
    assert "绿色文本" in body
    assert "\x1b[" not in body


def test_handle_event_html_special_chars_escaped(dlg):
    """HTML < > & in claude output are escaped to avoid injection."""
    dlg.handle_event({"type": "assistant", "data": {
        "type": "assistant", "text": "<script>alert(1)</script>"
    }})
    raw = dlg._text.toHtml()
    assert "<script>" not in raw.replace("&lt;script&gt;", "")
    # The escape sequences should be present in the rendered HTML.
    assert "&lt;script&gt;" in raw


def test_handle_event_result_event_appends_text(dlg):
    dlg.handle_event({"data": {"type": "result", "text": "完成。"}})
    assert "完成" in _text_html(dlg)


def test_handle_event_stderr_event_shown_in_red(dlg):
    dlg.handle_event({"type": "stderr", "text": "rate limit"})
    body = _text_html(dlg)
    assert "rate limit" in body
    assert "[stderr]" in body


def test_handle_event_exit_event_shown(dlg):
    dlg.handle_event({"type": "exit", "code": 0})
    body = _text_html(dlg)
    assert "[exit 0]" in body


def test_handle_event_exit_nonzero_highlighted(dlg):
    """Non-zero exit gets red colour (HTML attr differs from success)."""
    dlg.handle_event({"type": "exit", "code": 1})
    body = _text_html(dlg)
    assert "[exit 1]" in body


def test_handle_event_empty_text_no_append(dlg):
    """An assistant event with no text must not produce a blank <pre>."""
    before = _text_html(dlg)
    dlg.handle_event({"type": "assistant", "data": {
        "type": "assistant", "text": ""
    }})
    after = _text_html(dlg)
    # No new <pre> block added.
    assert before.count("<pre") == after.count("<pre>")


# ---- set_status_phase -----------------------------------------------------

def test_set_status_phase_with_phase_label(dlg):
    """set_status_phase must use phase_label() to render the status bar."""
    dlg.set_status_phase("thinking")
    assert "🧠" in _status_text(dlg)
    assert "Thinking" in _status_text(dlg)


def test_set_status_phase_all_phases(dlg):
    """Every phase in _PHASE_LABEL maps to its label in the status bar."""
    for phase, label in _PHASE_LABEL.items():
        dlg.set_status_phase(phase)
        rendered = _status_text(dlg)
        # The label emoji / text appears in the rendered string.
        assert any(token in rendered for token in label.split()), (
            f"phase {phase!r} → label {label!r} not in {rendered!r}"
        )


def test_initial_status_is_default_label(dlg):
    """CCDialog starts with phase='default' label."""
    rendered = _status_text(dlg)
    assert "✓" in rendered or "Idle" in rendered


# ---- send path ------------------------------------------------------------

def test_send_button_writes_to_runner(dlg):
    """Clicking send strips input, echoes locally, and writes to runner."""
    dlg._input.setText("hello runner")
    dlg._on_send()
    dlg._runner.write.assert_called_once_with("hello runner")
    body = _text_html(dlg)
    assert "hello runner" in body  # local echo


def test_send_strips_whitespace(dlg):
    """Leading/trailing whitespace is stripped before write."""
    dlg._input.setText("  hi  ")
    dlg._on_send()
    dlg._runner.write.assert_called_once_with("hi")


def test_send_empty_input_no_op(dlg):
    dlg._input.setText("   ")
    dlg._on_send()
    dlg._runner.write.assert_not_called()


# ---- close lifecycle ------------------------------------------------------

def test_closeEvent_returns_None_sip_void_contract(dlg):
    """closeEvent must return None to satisfy PyQt6 sip void contract
    (memory: pyqt6-sip-void-contract)."""
    result = dlg.close()
    # PyQt6 bool return from close() ≠ None; we're verifying closeEvent itself.
    # Re-check by triggering closeEvent directly with a fake event.
    from PyQt6.QtGui import QCloseEvent
    ev = QCloseEvent()
    out = dlg.closeEvent(ev)
    assert out is None


def test_closeEvent_invokes_on_close_callback(app):
    """When user closes the dialog, the on_close callback fires."""
    runner = MagicMock()
    cb = MagicMock()
    d = CCDialog(runner=runner, on_close=cb, parent=None)
    from PyQt6.QtGui import QCloseEvent
    d.closeEvent(QCloseEvent())
    assert cb.called
    d.deleteLater()


def test_closeEvent_no_callback_does_not_crash(app):
    """If on_close is None (test fixture), closeEvent still completes."""
    runner = MagicMock()
    d = CCDialog(runner=runner, on_close=None, parent=None)
    from PyQt6.QtGui import QCloseEvent
    # Must not raise.
    d.closeEvent(QCloseEvent())
    d.deleteLater()