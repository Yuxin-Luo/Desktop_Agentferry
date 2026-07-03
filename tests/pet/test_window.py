import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
import pytest

from src.pet.window import PetWindow
from src.pet.state_machine import PetState


@pytest.fixture
def app():
    a = QApplication.instance() or QApplication([])
    yield a


def test_window_starts_idle(app):
    states = []
    w = PetWindow(state_changed_cb=lambda s: states.append(s))
    assert w.state() == PetState.IDLE
    w.set_state(PetState.CLI_THINKING)
    assert w.state() == PetState.CLI_THINKING
    assert PetState.CLI_THINKING in states


def test_window_scales_within_bounds(app):
    w = PetWindow(state_changed_cb=lambda s: None)
    w._scale = 0.3  # below min
    w.wheelEvent(type("E", (), {"angleDelta": lambda self: type("D", (), {"y": lambda self: 120})()})())
    assert 0.5 <= w._scale <= 2.0
