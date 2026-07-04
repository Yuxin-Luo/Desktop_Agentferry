"""Tests for SoundManager / VoicePlayer / MusicPlayer.

Strategy: monkeypatch `_play` on VoicePlayer / MusicPlayer so we never
actually instantiate QMediaPlayer (and thus never need an audio
backend).  The tests assert *what* would be played (file paths) and
the bookkeeping around it (mute, enable, anti-repeat).
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from unittest.mock import patch

import pytest

from pet.sound_manager import (
    SoundManager, VoicePlayer, MusicPlayer,
    VOICE_BY_ACTION, ASSET_ROOT,
)
from pet.state_machine import PetState


VOICE_DIR = ASSET_ROOT / "voice"
MUSIC_DIR = ASSET_ROOT / "music"


# ---- VoicePlayer -----------------------------------------------------------

def test_voice_by_action_has_idle1_to_idle4():
    for i in range(1, 5):
        assert f"idle{i}" in VOICE_BY_ACTION
        assert len(VOICE_BY_ACTION[f"idle{i}"]) >= 1


def test_voice_player_init_no_assets_does_not_raise(tmp_path):
    """Empty voice dir is allowed: player simply has no playable actions."""
    vp = VoicePlayer(voice_dir=tmp_path)
    assert vp.play_for_action("idle1") is None


def _noaudio_factory():
    """Returns a MagicMock mimicking QMediaPlayer just enough for
    setSource/stop/play; avoids the offscreen-mode hang of a real
    QMediaPlayer.play() in test environments."""
    from unittest.mock import MagicMock
    p = MagicMock()
    p.audioOutput.return_value = type("AO", (), {"setVolume": lambda self, v: None})()
    return p


def test_voice_player_returns_real_path_when_action_has_assets():
    """Verify VoicePlayer.play_for_action picks a real wav on disk for
    an action whose assets exist.  Uses _noaudio_factory to bypass
    offscreen FFmpeg hang on real QMediaPlayer.play()."""
    vp = VoicePlayer(voice_dir=VOICE_DIR, player_factory=_noaudio_factory)
    p = vp.play_for_action("idle1")
    assert p is not None
    assert p.exists()
    assert p.suffix == ".wav"
    assert p.name in VOICE_BY_ACTION["idle1"]


def test_voice_player_recorded_when_real_assets(tmp_path, monkeypatch):
    """When the real voice dir is used and action resolves, _play is
    called with the chosen file path."""
    vp = VoicePlayer(voice_dir=VOICE_DIR, player_factory=_noaudio_factory)
    captured = []
    monkeypatch.setattr(vp, "_play", lambda p: captured.append(p))
    out = vp.play_for_action("drag")
    assert out is not None
    assert out in captured


def test_voice_player_mute_short_circuits():
    vp = VoicePlayer(voice_dir=VOICE_DIR, player_factory=_noaudio_factory)
    captured = []
    vp._play = lambda p: captured.append(p)
    vp.set_enabled(False)
    assert vp.play_for_action("idle1") is None
    assert captured == []


def test_voice_player_returns_none_for_unknown_action():
    vp = VoicePlayer(voice_dir=VOICE_DIR, player_factory=_noaudio_factory)
    assert vp.play_for_action("bogus_state") is None


def test_voice_player_avoids_three_consecutive_same():
    """If the action has 2+ wavs and we force first pick to repeat,
    the third call must pick something else."""
    vp = VoicePlayer(voice_dir=VOICE_DIR, player_factory=_noaudio_factory)
    captured = []
    vp._play = lambda p: captured.append(p)

    def only_first(seq):
        return seq[0]

    with patch("pet.sound_manager.random.choice", only_first):
        # idle2 has 2 candidates — force always returning the first.
        a = vp.play_for_action("idle2")
        b = vp.play_for_action("idle2")
        c = vp.play_for_action("idle2")
        d = vp.play_for_action("idle2")
    assert a == b == c  # first 3 will keep being same
    assert d != c       # after 3-in-a-row anti-repeat kicks in
    assert Path(d).name in VOICE_BY_ACTION["idle2"]


# ---- MusicPlayer -----------------------------------------------------------

def test_music_player_init_no_assets_does_not_raise(tmp_path):
    mp = MusicPlayer(music_dir=tmp_path, player_factory=_noaudio_factory)
    assert mp.tracks_available() == []
    assert mp.play_random_now() is None


def test_music_player_picks_one_of_available_tracks(monkeypatch):
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    assert len(mp.tracks_available()) >= 1
    picked = mp.play_random_now()
    assert picked is not None
    assert picked.exists()


def test_music_player_disabled_no_op(monkeypatch):
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    captured = []
    mp._play = lambda p: captured.append(p)
    mp.set_enabled(False)
    assert mp.play_random_now() is None
    assert captured == []


def test_music_player_avoids_immediate_repeat(monkeypatch):
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    captured = []
    mp._play = lambda p: captured.append(p)
    if len(mp.tracks_available()) < 2:
        pytest.skip("need ≥2 music tracks")
    a = mp.play_random_now()
    b = mp.play_random_now()
    c = mp.play_random_now()
    assert a != b  # anti-repeat kicks in immediately
    assert len(captured) == 3


# ---- SoundManager facade ---------------------------------------------------

def test_sound_manager_init_no_assets(tmp_path):
    sm = SoundManager(voice_dir=tmp_path / "v", music_dir=tmp_path / "m")
    assert sm.voice.enabled is True
    assert sm.music.enabled is True


def test_sound_manager_mute_voice_toggles(monkeypatch):
    monkeypatch.setattr(VoicePlayer, "_play", lambda self, p: None)
    sm = SoundManager(voice_dir=VOICE_DIR)
    sm.mute_voice(True)
    assert sm.voice.enabled is False
    assert sm.play_voice_for_action("idle1") is None
    sm.mute_voice(False)
    assert sm.voice.enabled is True


def test_sound_manager_music_disabled(monkeypatch):
    monkeypatch.setattr(MusicPlayer, "_play", lambda self, p: None)
    sm = SoundManager(music_dir=MUSIC_DIR)
    sm.enable_music(False)
    assert sm.music.enabled is False
    assert sm.play_music_now() is None
