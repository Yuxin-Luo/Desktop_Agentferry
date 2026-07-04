"""Tests for IdleRotator (now drives a 6-action carousel).

We do NOT drive QTimer with real time — instead we call
`_on_tick()` / `trigger()` directly to trigger the body.  QTimer.start()
itself returns synchronously and we trust Qt to fire on_tick.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
import pytest

from pet.idle_rotator import IdleRotator, ACTIONS, COUNT
from pet.state_machine import PetState, PetStateMachine


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def sm(app):
    return PetStateMachine()


def test_rotator_starts_on_idle(app, sm):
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


def test_carousel_six_actions():
    """IdleRotator now covers idle1..idle4 + drag + ameath (6 actions)."""
    assert COUNT == 6
    assert ACTIONS == ["idle1", "idle2", "idle3", "idle4", "drag", "ameath"]


def test_rotator_cycles_through_six_actions(app, sm):
    """Direct tick() cycles idx 0→1→2→3→4→5→0 (after the initial
    on_state_changed(IDLE) fires set_variant(0))."""
    captured = []
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=captured.append, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)

    # on_state_changed(IDLE) invokes cb(0) once.
    assert captured == [0]

    # Six ticks bring us back to index 0.
    for _ in range(6):
        rotator._on_tick()
    assert captured == [0, 1, 2, 3, 4, 5, 0]
    rotator.stop()


def test_rotator_trigger_jumps_to_named_action(app, sm):
    """trigger('ameath') jumps to that action and starts the timer."""
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    rotator.stop()  # pause timer

    captured = []
    rotator._set_variant = lambda i: captured.append(i)  # type: ignore

    rotator.trigger("ameath")
    assert captured == [ACTIONS.index("ameath")]
    assert rotator._timer.isActive()
    assert rotator.current_name == "ameath"
    rotator.stop()


def test_rotator_trigger_unknown_advances_by_one(app, sm):
    """Unknown name → fall back to +1 advance."""
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    captured = []
    rotator._set_variant = lambda i: captured.append(i)  # type: ignore

    rotator.trigger("nonsense_action")
    assert captured == [1]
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
    assert captured == [0]
    rotator.stop()


def test_rotator_tick_no_op_when_state_left_during_tick(app, sm):
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=lambda i: None, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    sm._state = PetState.CLI_THINKING
    rotator._index = 2
    captured = []
    rotator._set_variant = lambda i: captured.append(i)  # type: ignore
    rotator._on_tick()
    assert captured == []
    rotator.stop()


# ---- Bug A / dev-doc/16 §3.2: music lock -----------------------------------
def test_set_music_lock_skips_tick(app, sm):
    """When music lock is on, _on_tick is a no-op so the carousel does
    NOT advance — Bug A / dev-doc/16 §3.2."""
    captured = []
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=captured.append, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    # Drop the initial-idx-0 swap fired by on_state_changed.
    captured.clear()
    rotator.set_music_lock(True)
    for _ in range(5):
        rotator._on_tick()
    assert captured == [], f"music lock must block tick; got {captured!r}"
    assert rotator.is_music_locked is True
    rotator.stop()


def test_unlocked_tick_resumes(app, sm):
    """Toggling the lock OFF resumes normal rotation."""
    captured = []
    rotator = IdleRotator(current_state_provider=lambda: sm.state,
                         set_variant_cb=captured.append, interval_s=60)
    sm._state = PetState.IDLE
    rotator.on_state_changed(PetState.IDLE)
    captured.clear()
    rotator.set_music_lock(True)
    rotator._on_tick()
    assert captured == []
    rotator.set_music_lock(False)
    rotator._on_tick()
    assert captured == [1], f"after unlock, ticks must advance idx; got {captured!r}"
    rotator.stop()
