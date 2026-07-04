"""CliScreenRotator unit tests (Bug C / dev-doc/16 §2)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

from PyQt6.QtWidgets import QApplication
import pytest

from pet.cli_screen_rotator import CliScreenRotator
from pet.state_machine import PetState


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def rotator():
    swaps = []
    r = CliScreenRotator(
        current_state_provider=lambda: PetState.IDLE,  # patched per-test
        swap_cb=lambda n: swaps.append(n),
        interval_s=1,           # fast for tests
    )
    r._swaps = swaps
    return r


def test_on_thinking_starts_immediate_screen1(rotator):
    rotator._state = lambda: PetState.CLI_THINKING
    rotator.on_state_changed(PetState.CLI_THINKING)
    assert rotator._swaps == ["screen1.gif"], "must swap to screen1 immediately"
    assert rotator.current_screen == "screen1.gif"


def test_tick_advances_screen(rotator):
    rotator._state = lambda: PetState.CLI_THINKING
    rotator.on_state_changed(PetState.CLI_THINKING)
    # Initial = screen1 (from on_state_changed), then ticks advance.
    assert rotator._swaps == ["screen1.gif"]
    rotator._on_tick()
    assert Path(rotator._swaps[-1]).name == "screen2.gif"
    rotator._on_tick()
    assert Path(rotator._swaps[-1]).name == "screen3.gif"
    rotator._on_tick()
    assert Path(rotator._swaps[-1]).name == "screen4.gif"
    rotator._on_tick()
    assert Path(rotator._swaps[-1]).name == "screen1.gif"  # wraps


def test_left_thinking_stops_rotation(app, rotator):
    rotator._state = lambda: PetState.CLI_THINKING
    rotator.on_state_changed(PetState.CLI_THINKING)
    assert rotator._timer.isActive()
    rotator.on_state_changed(PetState.IDLE)
    assert not rotator._timer.isActive(), "rotation must stop on non-think state"


def test_long_wait_keeps_rotation(app, rotator):
    rotator._state = lambda: PetState.CLI_THINKING
    rotator.on_state_changed(PetState.CLI_THINKING)
    # Don't reset _index on entering LONG_WAIT — keeps continuity.
    rotator._state = lambda: PetState.CLI_LONG_WAIT
    rotator.on_state_changed(PetState.CLI_LONG_WAIT)
    assert rotator._timer.isActive(), "LONG_WAIT must keep rotation active"
    # And subsequent tick still advances
    before = len(rotator._swaps)
    rotator._on_tick()
    assert len(rotator._swaps) == before + 1


def test_tick_after_state_exit_stops_and_does_not_swap(app, rotator):
    """A late QTimer fire (after SM transitioned out) must NOT swap,
    and must stop the timer."""
    rotator._state = lambda: PetState.CLI_THINKING
    rotator.on_state_changed(PetState.CLI_THINKING)
    n_calls = len(rotator._swaps)
    # Now SM has moved on; tick should be a no-op.
    rotator._state = lambda: PetState.IDLE
    rotator._on_tick()
    assert len(rotator._swaps) == n_calls, "no swap allowed after SM exit"
    assert not rotator._timer.isActive()
