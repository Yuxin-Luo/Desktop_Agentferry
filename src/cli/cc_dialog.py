"""Streaming dialog for the Claude Code subprocess (dev-doc/20 §3.10).

Adapted from makocode/galchat.html (MIT, (c) 2026 liebaojun)
  Original path: Reference/Code/makocode/galchat.html
  Original layout: #input-area + #chat-history (lines 1248–1256)
  Original streaming: response handling, delta append (lines 2828–2870)

License of this file (aemeath):
  SPDX-License-Identifier: GPL-3.0-or-later

Layout:
    ┌─ CCDialog ────────────────────────────┐
    │ 状态: 🧠 Thinking…                    │  ← phase_label(phase)
    ├──────────────────────────────────────┤
    │ (scroll: claude output, ANSI-stripped)│
    ├──────────────────────────────────────┤
    │ [input line____________________] [发送]│
    └──────────────────────────────────────┘

Public API:
    dlg = CCDialog(runner, on_close, parent=None)
    dlg.show()
    dlg.handle_event(raw_event)            ← _cc_poll calls per event
    dlg.set_status_phase(phase)            ← _cc_poll calls for status bar

Design points (dev-doc/20 §3.10):
  - Phase computation is NOT done here — main.py is the single authority
    calling set_status_phase(phase).  Avoids double-dispatch (self-review #8).
  - content_block_delta is handled so users see real-time typing
    (self-review #E).
  - ANSI escape codes are stripped for display (regex on CSI sequences).
  - closeEvent returns None explicitly to satisfy PyQt6 sip void contract
    (see aemeath-4-bug-batch memory).
"""
from __future__ import annotations
import re
from typing import Callable, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QTextBrowser, QLineEdit, QPushButton, QLabel,
)

from .event_mapper import phase_label


# CSI escape: ESC [ ... letter — sufficient for v1 colour stripping.
_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub('', text)


class CCDialog(QDialog):
    def __init__(self, runner, on_close: Optional[Callable[[], None]] = None,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Claude Code 任务")
        self.resize(720, 520)
        self._runner = runner
        self._on_close = on_close

        v = QVBoxLayout(self)
        # Top: status.  Phase key is a NAME (see event_mapper.phase_label).
        self._status_label = QLabel(f"状态: {phase_label('default')}")
        v.addWidget(self._status_label)

        # Middle: scrolling history of claude output (ANSI-stripped).
        self._text = QTextBrowser()
        self._text.setOpenExternalLinks(False)
        v.addWidget(self._text, stretch=1)

        # Bottom: input + send.
        h = QHBoxLayout()
        self._input = QLineEdit()
        self._input.setPlaceholderText("输入指令或回复…（Enter 发送）")
        self._input.returnPressed.connect(self._on_send)
        send_btn = QPushButton("发送")
        send_btn.clicked.connect(self._on_send)
        h.addWidget(self._input, stretch=1)
        h.addWidget(send_btn)
        v.addLayout(h)

    # ---- user input --------------------------------------------------

    def _on_send(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._append_user(text)
        self._runner.write(text)

    def _append_user(self, text: str) -> None:
        # Use a distinct colour for the user echo so users can scan their
        # input vs claude's output.
        safe = (text.replace('&', '&amp;').replace('<', '&lt;')
                    .replace('>', '&gt;'))
        self._text.append(f'<div style="color:#888; margin: 4px 0;">'
                          f'&gt; {safe}</div>')

    def _append_assistant(self, text: str) -> None:
        cleaned = _strip_ansi(text)
        safe = (cleaned.replace('&', '&amp;').replace('<', '&lt;')
                       .replace('>', '&gt;'))
        if safe.strip():
            self._text.append(f'<pre style="color:#ddd; '
                              f'white-space: pre-wrap; '
                              f'margin: 2px 0;">{safe}</pre>')

    # ---- main.py hooks ----------------------------------------------

    def handle_event(self, raw: dict) -> None:
        """Append claude text to the scroll area.  Called per raw event
        from _cc_poll.  Does NOT compute phase — that comes from
        set_status_phase (single-authority pattern).
        """
        # runner.stream_events yields {"type": "stderr", "text": ...} /
        # {"type": "exit", "code": ...} directly (no `data` wrapper).
        # Claude stream-json events are emitted as {"type": "raw",
        # "data": {...}} by CCStreamReader.  Handle both shapes.
        if raw.get("type") in ("stderr", "stdout_text", "exit"):
            t = raw.get("type")
        else:
            data = raw.get("data") or {}
            t = data.get("type") if isinstance(data, dict) else None

        if t == "content_block_delta":
            # Real-time typing — claude streams text deltas here.
            data = raw.get("data") or {}
            delta = data.get("delta") or {}
            if delta.get("type") == "text_delta":
                text = delta.get("text", "")
                if text:
                    self._append_assistant(text)
            return

        if t in ("assistant", "result"):
            data = raw.get("data") or {}
            text = data.get("text") or data.get("message") or ""
            if isinstance(text, str):
                self._append_assistant(text)
            elif isinstance(text, list):
                for block in text:
                    if (isinstance(block, dict)
                            and block.get("type") == "text"):
                        self._append_assistant(block.get("text", ""))
            return

        if t == "stdout_text":
            self._append_assistant(raw.get("text", ""))
            return

        if t == "stderr":
            self._text.append(
                f'<i style="color:#f88">[stderr] '
                f'{_strip_ansi(raw.get("text", ""))}</i>'
            )
            return

        if t == "exit":
            code = raw.get("code", 0)
            color = "#f88" if code != 0 else "#888"
            self._text.append(f'<i style="color:{color}">[exit {code}]</i>')

    def set_status_phase(self, phase: str) -> None:
        """Update the status bar with the phase label.

        `phase` is the phase NAME key from phase_for(...) — NOT a filename.
        """
        self._status_label.setText(f"状态: {phase_label(phase)}")

    # ---- close lifecycle --------------------------------------------

    def closeEvent(self, ev: QCloseEvent) -> None:
        # PyQt6 sip void contract: explicit None return guards against
        # sipBadCatcherResult on certain sip builds (memory: pyqt6-sip-void).
        if self._on_close:
            self._on_close()
        super().closeEvent(ev)
        return None