import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QMenu
import pytest

from src.pet.menu import build_pet_menu


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_menu_has_expected_actions(app):
    captured = []
    m = build_pet_menu(on_action=captured.append)
    titles = [a.text() for a in m.actions() if a.text()]
    for needle in ["打开对话", "安全区", "Claude Code 任务", "设置", "查看日志", "退出"]:
        assert any(needle in t for t in titles), f"missing: {needle}"


def test_menu_emits_on_action(app):
    seen = []
    m = build_pet_menu(on_action=seen.append)
    # trigger action programmatically
    for a in m.actions():
        if "打开对话" in (a.text() or ""):
            a.trigger()
            break
    assert "open_chat" in seen
