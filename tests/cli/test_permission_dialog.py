import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QWidget
import pytest

from src.cli.permission_dialog import ask


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_ask_returns_false_when_no_buttons_pressed(app, monkeypatch):
    parent = QWidget()
    # Patch QMessageBox.exec to return Reject without human interaction
    from src.cli import permission_dialog as pd
    monkeypatch.setattr(pd.QMessageBox, "exec", lambda self: pd.QMessageBox.StandardButton.Cancel)
    ok = ask(parent, "Claude 想写文件 /foo")
    assert ok is False
