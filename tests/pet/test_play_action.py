"""PetWindow.play_action override (no QTimer revert; carousel manages transitions)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QSize
import pytest

from pet.window import PetWindow, MAX_GIF_PX, _clamp_size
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


def _movie_name(w):
    return Path(w._movie.fileName()).name


# ---- GIF size clamp (Issue 4) --------------------------------------------

def test_clamp_size_small_gif_passes_through():
    s = QSize(200, 200)
    out = _clamp_size(s)
    assert out == s


def test_clamp_size_large_gif_scaled_down():
    """ameath.gif is 1000x1000 — must be scaled to <= MAX_GIF_PX."""
    s = QSize(1000, 1000)
    out = _clamp_size(s)
    assert max(out.width(), out.height()) == MAX_GIF_PX
    # aspect ratio preserved (square -> still square)
    assert out.width() == out.height() == MAX_GIF_PX


def test_clamp_size_horizontally_wide_gif():
    s = QSize(1600, 400)
    out = _clamp_size(s)
    # 1600 is the largest dim -> scale to MAX_PX horizontally; preserve ratio
    assert out.width() == MAX_GIF_PX
    assert out.height() == int(400 * MAX_GIF_PX / 1600)


def test_clamp_size_empty_falls_back():
    """No natural size -> fall back to cap × cap."""
    out = _clamp_size(QSize(0, 0))
    assert out == QSize(MAX_GIF_PX, MAX_GIF_PX)


def test_petwindow_clamps_ameath_size(app):
    """Loading ameath.gif via set_state() must cap the window to MAX_GIF_PX."""
    from pet.state_machine import PetState
    states = []
    w = PetWindow(state_changed_cb=lambda s: states.append(s))
    # ameath.gif natural is 1000x1000 per upstream; capped at MAX_GIF_PX (240).
    w.set_state(PetState.CLI_CELEBRATE)  # mapped to ameath.gif
    assert w.base_size().width() <= MAX_GIF_PX
    assert w.base_size().height() <= MAX_GIF_PX


# ---- play_action ---------------------------------------------------------

def test_play_action_idle3_swaps_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("idle3")
    assert _movie_name(w) == "idle3.gif"


def test_play_action_ameath_swaps_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("ameath")
    assert _movie_name(w) == "ameath.gif"


def test_play_action_drag_swaps_gif(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    w.play_action("drag")
    assert _movie_name(w) == "drag.gif"


def test_play_action_unknown_noop(win):
    w, _ = win
    w.set_state(PetState.IDLE)
    prev = _movie_name(w)
    w.play_action("bogus_action_name")
    assert _movie_name(w) == prev
