import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
import pytest

from src.main import build_app
from src.pet.state_machine import PetState


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def test_build_app_runs_idle(qapp):
    orch = build_app(show_window=False)
    assert orch.window.state() == PetState.IDLE


def test_pet_reacts_to_fake_cc_event(qapp):
    orch = build_app(show_window=False)
    orch.inject_fake_event("CC_START")  # test-only helper
    QTimer.singleShot(100, orch.app.quit)
    orch.app.exec()
    assert orch.window.state() == PetState.CLI_THINKING