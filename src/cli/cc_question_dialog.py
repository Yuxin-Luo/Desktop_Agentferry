"""Multi-choice overlay dialog for Claude's AskUserQuestion.

Adapted from makocode/galchat.html (MIT, (c) 2026 liebaojun)
  Original path: Reference/Code/makocode/galchat.html
  Original structure: #question-overlay + .q-option-btn (lines 936–972)
  Original behaviour: showQuestion (line 2787) → button click → answerQuestion

License of this file (aemeath):
  SPDX-License-Identifier: GPL-3.0-or-later

Behaviour:
  - Modal, frameless.
  - One QPushButton per option (label only); click → accept() with index.
  - Primary (first) option styled distinctly to match the makocode button
    where the answer yes/allow is treated as primary.
  - Dismissed by Esc / window-close → returns None (treated as no answer).

This is the block-modal alternative to typing a number into the CCDialog
input.  The handoff rejects "always allow" persistence; this dialog
doesn't expose that concept.
"""
from __future__ import annotations
from typing import Optional, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton, QWidget,
)


class CCQuestionDialog(QDialog):
    def __init__(self, parent: QWidget, text: str, options: List[str]):
        super().__init__(parent)
        self.setWindowTitle("Claude 需要选择")
        self.setModal(True)
        # Frameless modal feels like an overlay; user dismisses via Esc.
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self._choice: Optional[int] = None

        v = QVBoxLayout(self)
        lbl = QLabel(text or "请选择一个选项：")
        lbl.setWordWrap(True)
        lbl.setMinimumWidth(360)
        v.addWidget(lbl)

        # Match makocode's `.q-option-btn` styling (gold border, hover lift).
        # Qt stylesheet approximation; exact pixels aren't critical for v1.
        self.setStyleSheet(
            "QDialog { background: rgba(42,26,14,0.92); }"
            "QLabel { color: #f4ecd8; font-size: 14px; padding: 8px; }"
            "QPushButton {"
            "  padding: 12px 28px; min-width: 240px;"
            "  background: rgba(42,26,14,0.88);"
            "  border: 1.5px solid rgba(212,168,83,0.4);"
            "  border-radius: 8px; color: #f4ecd8;"
            "  font-size: 13px; letter-spacing: 1px;"
            "}"
            "QPushButton:hover {"
            "  background: rgba(212,168,83,0.15);"
            "  border: 1.5px solid #d4a853;"
            "}"
            "QPushButton#primary {"
            "  border: 1.5px solid rgba(197,59,59,0.5);"
            "  background: rgba(197,59,59,0.12);"
            "}"
        )

        for i, opt in enumerate(options):
            btn = QPushButton(opt)
            btn.setMinimumHeight(40)
            if i == 0:
                # Mirror galchat's `isPrimary` heuristic — first option is the
                # primary (default-accept) choice; styled in red-tinted border.
                btn.setObjectName("primary")
                btn.setDefault(True)
                btn.setAutoDefault(True)
            # Capture index in the default arg — late-binding trap avoided.
            btn.clicked.connect(lambda _=False, idx=i: self._choose(idx))
            v.addWidget(btn)

    def _choose(self, idx: int) -> None:
        self._choice = idx
        self.accept()

    def keyPressEvent(self, ev):
        # Esc cancels (returns None).  Enter triggers default (primary) button.
        from PyQt6.QtCore import QEvent
        from PyQt6.QtGui import QKeyEvent
        if ev.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(ev)


def ask_choice(parent: QWidget, text: str,
               options: List[str]) -> Optional[int]:
    """Block-modal multi-choice prompt.  Returns the chosen index, or
    None if the user dismissed without choosing.
    """
    if not options:
        return None
    dlg = CCQuestionDialog(parent, text, options)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return dlg._choice
    return None