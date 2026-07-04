"""Settings dialog for sound + idle behaviour (right-click '⚙ 设置').

Covers the items the user can sensibly tune at runtime:
  - idle_rotation_seconds   15 .. 180   (default 15)
  - music_interval_minutes  1  .. 30    (default 5)
  - voice_enabled / music_enabled (checkboxes)

Persists to settings.json on OK; live-updates the IdleRotator / MusicTimer
so changes take effect immediately without restart (dev-doc/12 §2).
"""
from __future__ import annotations
from typing import Callable, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QSpinBox, QVBoxLayout, QWidget,
)

from config.settings import AppSettings


# Hard limits per user direction (2026-07-04):
IDLE_ROT_MIN_S = 15
IDLE_ROT_MAX_S = 180
MUSIC_INT_MIN_MIN = 1
MUSIC_INT_MAX_MIN = 30


def open_settings_dialog(
    parent: Optional[QWidget],
    settings: AppSettings,
    on_apply: Callable[[AppSettings], None],
) -> QDialog:
    """Build + show the settings dialog (modal).  On OK, persists
    settings.json and calls on_apply(new_settings) for live updates.

    Returns the QDialog (already shown via .exec()).
    """
    dlg = QDialog(parent)
    dlg.setWindowTitle("⚙ 动作 & 声音设置")
    dlg.resize(380, 220)

    # Working copy so we don't mutate until user clicks OK.
    new_sound = AppSettings.Sound(**{f: getattr(settings.sound, f)
                                     for f in settings.sound.__dataclass_fields__})

    idle_spin = QSpinBox(dlg)
    idle_spin.setRange(IDLE_ROT_MIN_S, IDLE_ROT_MAX_S)
    idle_spin.setValue(new_sound.idle_rotation_seconds)
    idle_spin.setSuffix(" s")

    music_spin = QSpinBox(dlg)
    music_spin.setRange(MUSIC_INT_MIN_MIN, MUSIC_INT_MAX_MIN)
    music_spin.setValue(new_sound.music_interval_minutes)
    music_spin.setSuffix(" min")

    voice_cb = QCheckBox("开启语音", dlg)
    voice_cb.setChecked(new_sound.voice_enabled)

    music_cb = QCheckBox("开启背景音乐", dlg)
    music_cb.setChecked(new_sound.music_enabled)

    form = QFormLayout()
    form.addRow("IDLE 动作切换间隔", idle_spin)
    form.addRow("背景音乐触发间隔", music_spin)
    form.addRow("", voice_cb)
    form.addRow("", music_cb)

    help_label = QLabel(
        f"IDLE 切换间隔范围 {IDLE_ROT_MIN_S}–{IDLE_ROT_MAX_S} 秒；\n"
        f"音乐间隔范围 {MUSIC_INT_MIN_MIN}–{MUSIC_INT_MAX_MIN} 分钟。\n"
        f"修改后立即生效，重启后保留。"
    )
    help_label.setStyleSheet("color: gray; font-size: 11px;")

    layout = QVBoxLayout(dlg)
    layout.addLayout(form)
    layout.addWidget(help_label)

    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    layout.addWidget(buttons)

    def on_accept():
        new_sound.idle_rotation_seconds = idle_spin.value()
        new_sound.music_interval_minutes = music_spin.value()
        new_sound.voice_enabled = voice_cb.isChecked()
        new_sound.music_enabled = music_cb.isChecked()
        # Apply live via callback, then mutate the live settings object.
        on_apply(new_sound)
        # Copy values back into the live settings so subsequent saves
        # keep them.
        for f in settings.sound.__dataclass_fields__:
            setattr(settings.sound, f, getattr(new_sound, f))
        dlg.accept()

    buttons.accepted.connect(on_accept)
    buttons.rejected.connect(dlg.reject)

    dlg.exec()
    return dlg
