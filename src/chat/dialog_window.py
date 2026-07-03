"""Floating chat dialog. Independent QWidget; ESC to close; Enter to send."""
from __future__ import annotations
from typing import Callable, Optional
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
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
            self.close()
            self.on_event_to_pet("close_chat")
        else:
            super().keyPressEvent(ev)
