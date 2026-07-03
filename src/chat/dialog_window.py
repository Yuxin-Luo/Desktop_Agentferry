"""Floating chat dialog. Independent QWidget; ESC to close; Enter to send."""
from __future__ import annotations
from typing import Callable, Optional
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCloseEvent, QKeyEvent
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTextBrowser, QLineEdit


class ChatDialog(QWidget):
    def __init__(self, runner, on_event_to_pet: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.runner = runner
        self.on_event_to_pet = on_event_to_pet
        self.setWindowTitle("Aemeath")
        self.resize(280, 320)

        self.text_browser = QTextBrowser(self)
        self.input_line = QLineEdit(self)
        self.input_line.setPlaceholderText("和 Aemeath 聊点什么...")
        self.input_line.returnPressed.connect(self._on_send)

        lay = QVBoxLayout(self)
        lay.addWidget(self.text_browser)
        lay.addWidget(self.input_line)

        # Defer the OPEN_CHAT signal until the dialog is actually visible — emits
        # from __init__ would fire before the widget is shown, which some PyQt6
        # versions (6.7+) treat as a state-machine violation.
        # The orchestrator side calls show() right after construction, so we
        # connect to showEvent.

    def showEvent(self, ev):
        super().showEvent(ev)
        # Emit ONCE on the first show.  Subsequent show() calls (after hide) must
        # not re-emit, otherwise the pet state would oscillate between IDLE and
        # CHAT_ACTIVE on every re-open.
        if not getattr(self, "_open_emitted", False):
            self._open_emitted = True
            self.on_event_to_pet("open_chat")

    def _on_send(self):
        text = self.input_line.text().strip()
        if not text:
            return
        self.input_line.clear()
        self.text_browser.append(f"我: {text}")
        self.on_event_to_pet("send_msg")
        buf = ""
        for ev in self.runner.stream_reply(text):
            if ev["type"] == "delta":
                buf += ev["text"]
            elif ev["type"] == "done":
                self.text_browser.append(f"Aemeath: {buf}")
                self.on_event_to_pet("chat_reply")
            elif ev["type"] == "error":
                self.text_browser.append(f"Aemeath: {ev['text']}")
                self.on_event_to_pet("chat_reply")

    def keyPressEvent(self, ev: QKeyEvent):
        if ev.key() == Qt.Key.Key_Escape:
            self._hide_and_notify()
        else:
            super().keyPressEvent(ev)

    def closeEvent(self, ev: QCloseEvent):
        """Don't actually close the dialog (which would trigger Qt's
        quitOnLastWindowClosed and kill the whole aemeath app if the pet
        window is currently considered inactive).  Just hide + emit close_chat
        so the pet state machine can react.
        """
        ev.ignore()
        self._hide_and_notify()

    def _hide_and_notify(self):
        self.hide()
        self.on_event_to_pet("close_chat")
