"""Regression tests for Issue 4 (aemeath silent):
VoicePlayer / MusicPlayer keep a Python reference to their QMediaPlayer so
the underlying C++ object is NOT garbage-collected before play() emits audio.

Root cause (dev-doc/12 §4): `_mk_player` created `p = QMediaPlayer()`
locally but never stored it on `self._player` — Qt destroyed the
underlying player during the next GC cycle, so `play()` silently
no-op'd.

We test the *bookkeeping* via the `player_factory` injection point
that VoicePlayer/MusicPlayer already expose.  We don't call real
QMediaPlayer.play() because that blocks waiting on the audio
backend in offscreen / no-sound-server test environments.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
from unittest.mock import MagicMock

from PyQt6.QtWidgets import QApplication
import pytest

from pet.sound_manager import VoicePlayer, MusicPlayer, ASSET_ROOT


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _fake_player_factory():
    """Returns a fresh MagicMock per call, mimicking QMediaPlayer's API
    enough for VoicePlayer._play() to call setSource/stop/play."""
    p = MagicMock()
    p.audioOutput.return_value = SimpleNamespace(setVolume=lambda v: None)
    return p


def test_voice_player_keeps_player_after_first_play(app):
    """After play_for_action, _player is the factory's instance — not None.

    Regression for: `_mk_player` returned local `p` but never assigned
    `self._player = p`, so `p` was GC'd and play() no-op'd.
    """
    factory_calls = []
    def factory():
        pl = _fake_player_factory()
        factory_calls.append(pl)
        return pl

    vp = VoicePlayer(voice_dir=ASSET_ROOT / "voice", player_factory=factory)
    assert vp._player is None
    vp.play_for_action("idle1")
    assert vp._player is not None, (
        "_player must survive after play() — regression to Issue 4 in dev-doc/12"
    )
    assert vp._player is factory_calls[0]


def test_voice_player_reuses_same_player_each_call(app):
    """Second/third play_for_action reuses the same QMediaPlayer
    (don't leak or recreate)."""
    factory_calls = []
    def factory():
        pl = _fake_player_factory()
        factory_calls.append(pl)
        return pl

    vp = VoicePlayer(voice_dir=ASSET_ROOT / "voice", player_factory=factory)
    vp.play_for_action("idle1")
    first = vp._player
    assert first is not None
    vp.play_for_action("idle2")
    vp.play_for_action("idle3")
    vp.play_for_action("drag")
    assert vp._player is first
    # factory should be called exactly once (the very first play).
    assert len(factory_calls) == 1


def test_music_player_keeps_player_after_first_play(app):
    mp = MusicPlayer(music_dir=ASSET_ROOT / "music",
                     player_factory=_fake_player_factory)
    assert mp._player is None
    mp.play_random_now()
    assert mp._player is not None


def test_music_player_reuses_same_player_each_call(app):
    factory_calls = []
    def factory():
        pl = _fake_player_factory()
        factory_calls.append(pl)
        return pl
    mp = MusicPlayer(music_dir=ASSET_ROOT / "music", player_factory=factory)
    mp.play_random_now()
    first = mp._player
    mp.play_random_now()
    mp.play_random_now()
    assert mp._player is first
    assert len(factory_calls) == 1
