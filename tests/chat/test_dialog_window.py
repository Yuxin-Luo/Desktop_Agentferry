import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
import pytest

from src.chat.dialog_window import ChatDialog
from src.chat.history import History
from src.chat.runner import ChatRunner
from src.pet.character import Character


class _Idle:
    def __init__(self):
        self.events = []
    def __call__(self, s):
        self.events.append(s)


class _FakeStreamCtx:
    def __init__(self, text):
        self._text = text
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    @property
    def text_stream(self):
        for ch in self._text:
            yield ch


class _FakeMessages:
    @staticmethod
    def stream(**kw):
        return _FakeStreamCtx("嗯哼~")


class _FakeClient:
    messages = _FakeMessages()


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_dialog_streams_message_and_emits_state(app, qtbot):
    sent = _Idle()
    h = History(max_turns=10)
    c = Character.from_markdown("# 桌宠人设\n## 基本\n- 名字: Aemeath\n")
    r = ChatRunner(client=_FakeClient(), character=c, history=h)
    dlg = ChatDialog(runner=r, on_event_to_pet=sent, parent=None)
    dlg.show()
    qtbot.wait(50)
    dlg.input_line.setText("哈喽")
    dlg._on_send()
    qtbot.wait(50)
    assert "嗯哼~" in dlg.text_browser.toPlainText()
