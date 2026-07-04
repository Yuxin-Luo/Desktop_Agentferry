"""CliScreenRotator unit tests (dev-doc/17 §2.3).

Content-driven screen swap — no QTimer.  Tests centre on `notify_phase`
and the `on_state_changed` entry behaviour.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import pytest

from pet.cli_screen_rotator import CliScreenRotator
from pet.state_machine import PetState


@pytest.fixture
def rotator():
    swaps = []
    r = CliScreenRotator(
        current_state_provider=lambda: PetState.IDLE,  # patched per-test
        swap_cb=lambda n: swaps.append(n),
    )
    r._swaps = swaps
    return r


def test_notify_phase_thinking_swaps_to_screen2(rotator):
    rotator.notify_phase("thinking")
    assert rotator._swaps == ["screen2.gif"]
    assert rotator.current_screen == "screen2.gif"


def test_notify_phase_asking_swaps_to_screen3(rotator):
    rotator.notify_phase("asking")
    assert rotator._swaps == ["screen3.gif"]
    assert rotator.current_screen == "screen3.gif"


def test_notify_phase_error_swaps_to_screen4(rotator):
    rotator.notify_phase("error")
    assert rotator._swaps == ["screen4.gif"]
    assert rotator.current_screen == "screen4.gif"


def test_notify_phase_none_swaps_to_default_screen1(rotator):
    # First set a different screen, then call with None → should swap to screen1.
    rotator.notify_phase("thinking")  # sets screen2
    rotator._swaps.clear()
    rotator.notify_phase(None)  # None → default → screen1
    assert rotator._swaps == ["screen1.gif"]
    assert rotator.current_screen == "screen1.gif"


def test_notify_phase_idle_none_shows_screen1(rotator):
    rotator.notify_phase("thinking")
    rotator._swaps.clear()
    rotator.notify_phase(None)  # e.g. xterm closed, no match
    assert rotator._swaps == ["screen1.gif"]


def test_notify_phase_same_screen_no_op(rotator):
    rotator.notify_phase("thinking")
    rotator._swaps.clear()
    rotator.notify_phase("thinking")  # same phase, no change
    assert rotator._swaps == []


def test_on_state_changed_thinking_shows_screen1(rotator):
    """Entering CLI_THINKING → immediate screen1 (entry/default)."""
    rotator._state = lambda: PetState.CLI_THINKING
    rotator.on_state_changed(PetState.CLI_THINKING)
    assert rotator._swaps == ["screen1.gif"]
    assert rotator.current_screen == "screen1.gif"


def test_on_state_changed_long_wait_shows_screen1(rotator):
    rotator._state = lambda: PetState.CLI_LONG_WAIT
    rotator.on_state_changed(PetState.CLI_LONG_WAIT)
    assert rotator._swaps == ["screen1.gif"]


def test_on_state_changed_idle_does_not_swap(rotator):
    rotator._swaps.clear()
    rotator.on_state_changed(PetState.IDLE)
    # IDLE is handled by the state machine / idle rotator; no CLI screen swap.
    assert rotator._swaps == []


def test_phase_map_can_be_overridden(rotator):
    """screen_for_phase ctor param merges into default map."""
    custom_rotator = CliScreenRotator(
        current_state_provider=lambda: PetState.IDLE,
        swap_cb=lambda n: None,
        screen_for_phase={"thinking": "screen3.gif"},
    )
    assert custom_rotator._phase_to_screen["thinking"] == "screen3.gif"
    assert custom_rotator._phase_to_screen["error"] == "screen4.gif"  # default


def test_stop_is_noop(rotator):
    """stop() must not raise — no QTimer to stop."""
    rotator.stop()  # must not raise
