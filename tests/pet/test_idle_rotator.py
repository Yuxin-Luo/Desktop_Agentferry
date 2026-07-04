"""Tests for IdleRotator.

We do NOT drive QTimer with real time — instead we call
`_on_tick()` directly to trigger the tick body.  QTimer.start()
itself returns synchronously and we trust Qt to fire on_tick.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
import pytest

from pet.idle_rotator import IdleRotator
from pet.state_machine import PetState, PetStateMachine


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def sm(app):
    return PetStateMachine()


def test_rotator_starts_on_idle(app, sm):
    """When state is IDLE, IdleRotator should start its QTimer."""
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=1)
    rotator.on_state_changed(PetState.IDLE)
    assert rotator._timer.isActive()
    rotator.stop()


def test_rotator_stops_outside_idle(app, sm):
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=1)
    rotator.on_state_changed(PetState.IDLE)
    rotator.on_state_changed(PetState.CHAT_ACTIVE)
    assert not rotator._timer.isActive()


def test_rotator_cycles_through_variants(app, sm):
    """Direct tick() invocation cycles idx 0→1→2→3→0."""
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=60)
    sm.on_event = lambda evt: sm._state if hasattr(sm, '_state') else PetState.IDLE
    # Force state to IDLE without using on_event side-effects.
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)  # resets idx=0 and starts timer

    captured = []
    rotator._set_variant = lambda i: captured.append(i)  # type: ignore

    for _ in range(4):
        rotator._on_tick()
    assert captured == [1, 2, 3, 0]
    rotator.stop()


def test_rotator_resets_to_zero_on_re_enter_idle(app, sm):
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    rotator._index = 3
    captured = []
    rotator._set_variant = lambda i: captured.append(i)  # type: ignore
    sm._state = PetState.CHAT_ACTIVE
    rotator.on_state_changed(PetState.CHAT_ACTIVE)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    # Re-entering IDLE must reset index → callback gets 0.
    assert captured == [0]
    rotator.stop()


def test_rotator_tick_no_op_when_state_left_during_tick(app, sm):
    """If SM state changed between timer.start and tick, tick is no-op."""
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    # simulate leaving IDLE between timer.fire and tick body
    sm._state = PetState.CLI_THINKING
    rotator._index = 2
    captured = []
    rotator._set_variant = lambda i: captured.append(i)  # type: ignore
    rotator._on_tick()
    assert captured == []  # no variant change fired
    rotator.stop()
