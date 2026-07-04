"""PetWindow.play_action override + revert."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

from PyQt6.QtWidgets import QApplication
import pytest

from pet.window import PetWindow
from pet.state_machine import PetState


GIF_ROOT = Path(__file__).resolve().parents[2] / "assets" / "ameath" / "gifs"


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app):
    states = []
    w = PetWindow(state_changed_cb=lambda s: states.append(s))
    return w, states


def test_play_action_idle3_swaps_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("idle3", duration_s=60)
    assert Path(w._movie.fileName()).name == "idle3.gif"


def test_play_action_ameath_swaps_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("ameath", duration_s=60)
    assert Path(w._movie.fileName()).name == "ameath.gif"


def test_play_action_drag_swaps_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("drag", duration_s=60)
    assert Path(w._movie.fileName()).name == "drag.gif"


def test_play_action_revert_restores_state_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("drag", duration_s=60)
    assert Path(w._movie.fileName()).name == "drag.gif"
    w._revert_play_action()
    assert Path(w._movie.fileName()).name == "idle1.gif"


def test_play_action_unknown_noop(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    prev = Path(w._movie.fileName()).name
    w.play_action("bogus_action_name", duration_s=1)
    assert Path(w._movie.fileName()).name == prev


def test_play_action_outside_idle_does_not_affect_state(win):
    """Revert returns to the state's gif, not idle gif."""
    w, _ = win
    w.set_state(PetState.CHAT_ACTIVE)  # idle3.gif
    w.play_action("drag", duration_s=60)
    w._revert_play_action()
    assert Path(w._movie.fileName()).name == "idle3.gif"
