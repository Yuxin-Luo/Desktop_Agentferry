"""Secondary permission dialog triggered by Aemeath before CC executes side-effect ops."""
from __future__ import annotations
from PyQt6.QtWidgets import QMessageBox, QWidget, QCheckBox


def ask(parent: QWidget, description: str) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Aemeath 风险操作确认")
    box.setText("Claude Code 想进行副作用操作:")
    box.setInformativeText(description)
    box.setStandardButtons(
        QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok
    )
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    remember = QCheckBox("记住本次会话的选择")
    box.setCheckBox(remember)
    res = box.exec()
    return res == QMessageBox.StandardButton.Ok
