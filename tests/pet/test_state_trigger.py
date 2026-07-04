import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from unittest.mock import MagicMock
import pytest

from pet.state_machine import PetStateMachine, PetState, EVENT
from pet.state_trigger import StateTrigger


class _FakeWindow:
    def __init__(self):
        self.last = None
    def set_state(self, s):
        self.last = s


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_primary_takes_precedence(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: EVENT.CC_START, fallback=lambda: EVENT.OPEN_CHAT, window=win)
    trig.tick()
    assert sm.state == PetState.CLI_THINKING
    assert win.last == PetState.CLI_THINKING


def test_fallback_only_when_primary_none(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: None, fallback=lambda: EVENT.OPEN_CHAT, window=win)
    trig.tick()
    assert sm.state == PetState.CHAT_ACTIVE


def test_idempotent_when_both_none(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: None, fallback=lambda: None, window=win)
    trig.tick()
    assert sm.state == PetState.IDLE
    assert win.last is None


def test_debounce_repeats(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    counter = {"n": 0}
    def primary():
        counter["n"] += 1
        return EVENT.CC_START
    trig = StateTrigger(sm, primary=primary, fallback=lambda: None, window=win, debounce_s=0.0)
    trig.tick(); trig.tick(); trig.tick()
    # CC_START on IDLE -> CLI_THINKING always; subsequent ticks the state is already CLI_THINKING
    # and CC_THINKING keeps it; should still only advance the state once visibly
    assert sm.state == PetState.CLI_THINKING
    assert counter["n"] == 3


def test_fallback_actually_used_when_primary_none(app):
    """When primary() returns None and fallback() returns an event, fallback is used."""
    sm = PetStateMachine()
    win = _FakeWindow()

    # Fallback returns CC_START (which transitions IDLE -> CLI_THINKING)
    trig = StateTrigger(sm, primary=lambda: None, fallback=lambda: EVENT.CC_START, window=win)
    trig.tick()
    assert sm.state == PetState.CLI_THINKING
    assert win.last == PetState.CLI_THINKING


def test_no_fallback_primary_none_does_not_raise(app):
    """Regression 2026-07-04: xterm-watcher path passes fallback=None.
    When primary() returns None and fallback is None, tick must be a no-op
    rather than raising TypeError 'NoneType object is not callable'."""
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: None, fallback=None, window=win)
    # Must not raise
    trig.tick()
    trig.tick()
    trig.tick()
    assert sm.state == PetState.IDLE
    assert win.last is None


def test_no_fallback_primary_event_drives_state(app):
    """xterm-watcher happy path: fallback=None, primary returns events,
    state should advance normally."""
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: EVENT.CC_START, fallback=None, window=win)
    trig.tick()
    assert sm.state == PetState.CLI_THINKING
    assert win.last == PetState.CLI_THINKING


def test_no_window_safe(app):
    """StateTrigger must work without a QWidget window (window param is now optional).
    Used when trigger drives state without animating."""
    sm = PetStateMachine()
    trig = StateTrigger(sm, primary=lambda: EVENT.CC_START, fallback=None, window=None)
    trig.tick()  # must not raise
    assert sm.state == PetState.CLI_THINKING
