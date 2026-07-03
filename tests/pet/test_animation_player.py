import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtWidgets import QApplication
from src.pet.animation_player import gif_for_state, GIF_PATHS
from src.pet.state_machine import PetState


@pytest.fixture
def app():
    a = QApplication.instance() or QApplication([])
    yield a


def test_gif_paths_complete():
    for s in PetState:
        assert s in GIF_PATHS


def test_gif_for_state_returns_movie(app):
    m = gif_for_state(PetState.IDLE)
    assert m is not None
