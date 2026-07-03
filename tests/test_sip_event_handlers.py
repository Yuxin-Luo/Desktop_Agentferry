"""Regression: PyQt6 sip wrapper rejects non-None returns from monkey-patched QWidget event handlers.

Bug history (2026-07-04):
- `main.py` monkey-patched `enterEvent` / `leaveEvent` / `contextMenuEvent` via lambdas
  whose expression value could be non-None (e.g. `t.start(2000) if cond else None` evaluates
  to whatever QTimer.start(...) returns in the user's PyQt6 build, and `menu.exec(...)` to
  a QAction).  sip wrapper validates the C++ `void` return on these handlers and aborts
  with "TypeError: invalid argument to sipBadCatcherResult()".

These tests send real Qt events through `QApplication.sendEvent` and assert no exception
flows out of the framework.  If anyone replaces the patched handler with a lambda whose
expression value is non-None (bool / QAction / string / etc.), the test will repro the
exact kernel-aborted scenario the user reported.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPointF, QTimer
from PyQt6.QtGui import QEnterEvent, QContextMenuEvent
from PyQt6.QtWidgets import QApplication
import pytest

from aemeath.main import build_app
from pet.state_machine import PetState


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _enter_event():
    p = QPointF(5.0, 5.0)
    return QEnterEvent(p, p, p)


def _context_event():
    pos = QPointF(10.0, 10.0)
    return QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse,
        pos,
        pos,
    )


def test_enter_event_does_not_sip_abort(app):
    """Sending a real enter event through sendEvent must not raise sipBadCatcherResult.

    The pet window has `_install_hover_timer` patching its enterEvent.  If that patch
    returns non-None, sip aborts.
    """
    orch = build_app(show_window=True)
    orch.window.show()
    # If this raises TypeError(sipBadCatcherResult), the bug is back.
    QApplication.sendEvent(orch.window, _enter_event())


def test_right_click_then_open_chat_does_not_sip_abort(app):
    """End-to-end regression: right-click → 💬 打开对话 must not raise.

    This is the path the user reported on 2026-07-04 (TypeError/abort after opening chat).
    """
    orch = build_app(show_window=True)
    orch.window.show()

    closure = orch.window.contextMenuEvent.__closure__ or []
    menu = next((c.cell_contents for c in closure
                 if hasattr(c.cell_contents, "addAction")), None)
    assert menu is not None, "context menu not wired (should be unreachable)"
    target = next((a for a in menu.actions() if "打开对话" in (a.text() or "")), None)
    assert target is not None

    # Step 1: trigger the open_chat menu action.
    target.trigger()
    assert orch.dialog is not None
    assert orch.dialog.isVisible()
    assert orch.sm.state == PetState.CHAT_ACTIVE

    # Step 2: enter event on the pet window (mouse hover after dialog appeared).
    # This is where the user-reported sipBadCatcherResult used to abort.
    QApplication.sendEvent(orch.window, _enter_event())

    # Reached here without exception == sip void contract honored.
    assert orch.sm.state == PetState.CHAT_ACTIVE


def test_patched_handlers_return_none(app):
    """Static guard: every monkey-patched QWidget event handler in main._wire_menu and
    main._install_hover_timer must have None as its explicit `return` value.

    This is cheap to maintain and catches regressions where someone replaces the
    standalone `def` with a terse lambda that leaks a non-None expression value.
    """
    from PyQt6.QtWidgets import QWidget
    orch = build_app(show_window=True)
    win = orch.window
    for name in ("enterEvent", "leaveEvent", "contextMenuEvent"):
        h = getattr(win, name)
        # Bound built-in methods aren't introspectable; check call signature instead.
        import inspect
        try:
            src = inspect.getsource(h)
        except (OSError, TypeError):
            continue  # can't introspect builtins → skip
        # `def ... : ... return None` is the only safe pattern; reject bare `lambda`.
        assert "lambda" not in src, (
            f"{name} is monkey-patched via lambda; sip void contract requires explicit "
            f"`return None`.  Replace with a top-level def."
        )
        assert "return None" in src, (
            f"{name} patched handler does not end in `return None`; sip will reject any "
            f"non-None value returned from this C++ void slot."
        )
