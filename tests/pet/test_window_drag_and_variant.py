"""Tests for PetWindow.set_drag_visual / set_idle_variant.

We do not synthesise real mouse events (PyQt6 lacks a clean headless
API for that).  Instead we call the public setters directly and
inspect the resulting QMovie file name.
"""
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


def test_default_state_is_idle_with_idle1_gif(win):
    w, _ = win
    assert w.state() == PetState.IDLE
    assert Path(w._movie.fileName()).name == "idle1.gif"


def test_set_idle_variant_swaps_gif_in_idle(win):
    w, _ = win
    w.set_idle_variant(2)  # idle3
    assert Path(w._movie.fileName()).name == "idle3.gif"


def test_set_idle_variant_idx_4_shows_drag_gif(win):
    """Regression: Bug 1 / dev-doc/14 — idx 4 must show drag.gif.
    Old impl wrapped with mod 4 and fell back to idle1.gif."""
    from pet.idle_rotator import ACTIONS
    assert ACTIONS[4] == "drag"
    w, _ = win
    w.set_idle_variant(4)
    assert Path(w._movie.fileName()).name == "drag.gif"


def test_set_idle_variant_idx_5_shows_ameath_gif(win):
    """Regression: Bug 1 / dev-doc/14 — idx 5 must show ameath.gif.
    Old impl wrapped with mod 4 and fell back to idle2.gif."""
    from pet.idle_rotator import ACTIONS
    assert ACTIONS[5] == "ameath"
    w, _ = win
    w.set_idle_variant(5)
    assert Path(w._movie.fileName()).name == "ameath.gif"


def test_set_idle_variant_out_of_range_falls_back_to_mod4(win):
    """Backward-compat: idx > len(ACTIONS) still wraps via mod 4 so any
    legacy caller (e.g. a future IdleRotator that uses idx 6+ for an
    extended carousel) keeps working.  7 % 4 = 3 → idle4.gif."""
    w, _ = win
    w.set_idle_variant(7)
    assert Path(w._movie.fileName()).name == "idle4.gif"


def test_set_idle_variant_skipped_outside_idle(win):
    w, _ = win
    w.set_state(PetState.CHAT_ACTIVE)
    prev = Path(w._movie.fileName()).name
    w.set_idle_variant(2)
    # Still CHAT_ACTIVE — gif unchanged
    assert Path(w._movie.fileName()).name == prev


def test_set_drag_visual_on_loads_drag_gif(win):
    w, _ = win
    w.set_drag_visual(True)
    assert w._dragging_visual is True
    assert Path(w._movie.fileName()).name == "drag.gif"


def test_set_drag_visual_off_reverts_to_state_gif(win):
    w, _ = win
    w.set_drag_visual(True)
    assert Path(w._movie.fileName()).name == "drag.gif"
    w.set_drag_visual(False)
    assert w._dragging_visual is False
    assert Path(w._movie.fileName()).name == "idle1.gif"


def test_set_state_during_drag_does_not_change_visual(win):
    w, _ = win
    w.set_drag_visual(True)
    w.set_state(PetState.CLI_THINKING)  # would normally swap to screen1
    # Drag must keep drag.gif
    assert Path(w._movie.fileName()).name == "drag.gif"


def test_set_drag_visual_idempotent(win):
    w, _ = win
    w.set_drag_visual(True)
    initial = w._movie
    w.set_drag_visual(True)  # no transition, no swap
    assert w._movie is initial
