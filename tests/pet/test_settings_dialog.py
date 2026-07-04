"""Live-update tests for settings_dialog + IdleRotator / MusicTimer setters."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
import pytest

from pet.idle_rotator import IdleRotator
from pet.music_timer import MusicTimer
from pet.state_machine import PetState


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_idle_rotator_interval_s_setter_updates_timer(app):
    rotator = IdleRotator(current_state_provider=lambda: PetState.IDLE,
                          set_variant_cb=lambda i: None, interval_s=15)
    rotator._timer.start()
    assert rotator._timer.interval() == 15000
    rotator.interval_s = 90
    assert rotator.interval_s == 90
    assert rotator._timer.interval() == 90000
    assert rotator._timer.isActive()  # setter preserves active state
    rotator.stop()


def test_idle_rotator_setter_clamps_to_range(app):
    """dev-doc/17 §2.1: interval_s must clamp to [5, 1800]."""
    rotator = IdleRotator(current_state_provider=lambda: PetState.IDLE,
                          set_variant_cb=lambda i: None, interval_s=15)
    rotator.interval_s = 0
    assert rotator.interval_s == 5   # floor: 5
    rotator.interval_s = 9999
    assert rotator.interval_s == 1800  # cap: 1800
    rotator.interval_s = 100
    assert rotator.interval_s == 100   # unchanged when in-range
    rotator.stop()


def test_music_timer_interval_min_setter_updates_timer(app):
    timer = MusicTimer(current_state_provider=lambda: PetState.IDLE,
                       play_cb=lambda: None, interval_min=5)
    timer._timer.start()
    assert timer._timer.interval() == 5 * 60 * 1000
    timer.interval_min = 15
    assert timer.interval_min == 15
    assert timer._timer.interval() == 15 * 60 * 1000
    timer.stop()


def test_music_timer_setter_clamps_to_range(app):
    """dev-doc/17 §2.1: interval_min must clamp to [1, 3000]."""
    timer = MusicTimer(current_state_provider=lambda: PetState.IDLE,
                       play_cb=lambda: None, interval_min=5)
    timer.interval_min = 0
    assert timer.interval_min == 1    # floor: 1
    timer.interval_min = 9999
    assert timer.interval_min == 3000  # cap: 3000
    timer.interval_min = 10
    assert timer.interval_min == 10    # unchanged when in-range
    timer.stop()


def test_settings_dialog_constants_in_supported_range():
    """dev-doc/17 §2.1: idle 5-1800s, music 1-3000min."""
    from pet.settings_dialog import (
        IDLE_ROT_MIN_S, IDLE_ROT_MAX_S,
        MUSIC_INT_MIN_MIN, MUSIC_INT_MAX_MIN,
    )
    assert IDLE_ROT_MIN_S == 5
    assert IDLE_ROT_MAX_S == 1800
    assert MUSIC_INT_MIN_MIN == 1
    assert MUSIC_INT_MAX_MIN == 3000


def test_sound_class_is_module_level_importable():
    """Regression 2026-07-04: settings_dialog crashed with
    'AppSettings.Sound' AttributeError because Sound is module-level,
    not nested under AppSettings."""
    from config.settings import Sound, AppSettings
    assert Sound is not AppSettings
    # Smoke: instantiate a Sound and confirm it has the right fields
    s = Sound()
    assert hasattr(s, "voice_enabled")
    assert hasattr(s, "music_enabled")
    assert hasattr(s, "idle_rotation_seconds")
    assert hasattr(s, "music_interval_minutes")


def test_music_timer_on_ameath_callback_fires_on_play(app):
    """MusicTimer.on_fire calls on_ameath_cb in addition to play_cb
    (Issue 3 / dev-doc/13 §4)."""
    from pet.music_timer import MusicTimer

    played = []
    ameath_calls = []
    timer = MusicTimer(
        current_state_provider=lambda: PetState.IDLE,
        play_cb=lambda: played.append(1),
        interval_min=5,
        on_ameath_cb=lambda: ameath_calls.append(1),
    )
    timer._state = lambda: PetState.IDLE
    timer._on_fire()
    assert played == [1]
    assert ameath_calls == [1]  # <-- the bug fix


def test_music_timer_on_ameath_callback_none_when_omitted(app):
    """Default behaviour: on_ameath_cb is optional; missing → no ameath call."""
    from pet.music_timer import MusicTimer
    timer = MusicTimer(
        current_state_provider=lambda: PetState.IDLE,
        play_cb=lambda: None,
    )
    timer._state = lambda: PetState.IDLE
    # Must not raise even though on_ameath is None.
    timer._on_fire()
