import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QWidget
import pytest

from src.pet.hover_bubble import HoverBubble


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_bubble_shows_and_hides(app, qtbot):
    parent = QWidget()
    parent.resize(200, 200)
    parent.move(0, 0)
    b = HoverBubble(parent, ["嗯哼~找我有事喵?"])
    b.show_near(parent)
    assert b.isVisible()
    qtbot.wait(3500)
    assert not b.isVisible()
