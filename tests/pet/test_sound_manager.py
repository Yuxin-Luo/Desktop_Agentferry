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


def test_play_specific_uses_given_path(monkeypatch):
    """dev-doc/17 §2.2: play_specific must play the exact path given."""
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    captured = []
    mp._play = lambda p: captured.append(p)
    tracks = mp.tracks_available()
    if not tracks:
        pytest.skip("need at least one track")
    chosen = tracks[0]
    result = mp.play_specific(chosen)
    assert result == chosen
    assert captured == [chosen]


def test_play_specific_resets_finished_latch(monkeypatch):
    """dev-doc/17 §2.2: play_specific resets was_playing/exhausted
    so the natural-end cb fires correctly (same as play_random_now)."""
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    fired = []
    mp.set_on_finished_cb(lambda: fired.append(1))
    tracks = mp.tracks_available()
    if not tracks:
        pytest.skip("need at least one track")
    # Play and exhaust naturally.
    mp.play_specific(tracks[0])
    mp._on_player_state_changed(mp._PLAYBACK_PLAYING)
    mp._on_player_state_changed(mp._PLAYBACK_STOPPED)
    assert fired == [1]
    # Second play: exhausted was reset by play_specific.
    fired.clear()
    mp.play_specific(tracks[0])
    mp._on_player_state_changed(mp._PLAYBACK_PLAYING)
    mp._on_player_state_changed(mp._PLAYBACK_STOPPED)
    assert fired == [1], "exhausted must be reset by play_specific"


def test_play_specific_unknown_path_returns_none(monkeypatch):
    """Giving a path not in _tracks is a no-op."""
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    captured = []
    mp._play = lambda p: captured.append(p)
    from pathlib import Path
    result = mp.play_specific(Path("/nonexistent/track.mp3"))
    assert result is None
    assert captured == []


def test_play_specific_disabled_returns_none(monkeypatch):
    """Disabled player must not play."""
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    mp.set_enabled(False)
    tracks = mp.tracks_available()
    if not tracks:
        pytest.skip("need at least one track")
    result = mp.play_specific(tracks[0])
    assert result is None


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


# ---- Bug A / dev-doc/16 §3.4: natural-finish callback ---------------------

def test_music_finished_cb_fires_on_end_of_media(monkeypatch):
    """Bug A / dev-doc/16 §3.4: PlayingState → StoppedState after at
    least one Playing frame must invoke the on_finished_cb exactly once.

    We invoke `_on_player_state_changed` directly (instead of
    wiring up a fake QMediaPlayer signal) — the bookkeeping logic is
    what we're testing."""
    monkeypatch.setattr(MusicPlayer, "_play", lambda self, p: None)
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    fired = []
    mp.set_on_finished_cb(lambda: fired.append(1))
    mp.play_random_now()  # resets was_playing + exhausted flags
    mp._on_player_state_changed(mp._PLAYBACK_PLAYING)
    mp._on_player_state_changed(mp._PLAYBACK_STOPPED)
    assert fired == [1], f"natural finish must invoke cb once; got {fired!r}"
    # Repeat cycle: must NOT fire again (exhausted latch).
    mp._on_player_state_changed(mp._PLAYBACK_PLAYING)
    mp._on_player_state_changed(mp._PLAYBACK_STOPPED)
    assert fired == [1], "cb must fire at most once per play"


def test_music_stop_does_not_fire_callback(monkeypatch):
    """Bug A / dev-doc/16 §3.4: explicit stop() marks exhausted so the
    consequent StoppedState transition does NOT invoke cb."""
    monkeypatch.setattr(MusicPlayer, "_play", lambda self, p: None)
    mp = MusicPlayer(music_dir=MUSIC_DIR, player_factory=_noaudio_factory)
    fired = []
    mp.set_on_finished_cb(lambda: fired.append(1))
    mp.play_random_now()
    mp._on_player_state_changed(mp._PLAYBACK_PLAYING)   # was_playing=True
    mp.stop()  # user-initiated; sets exhausted=True
    mp._on_player_state_changed(mp._PLAYBACK_STOPPED)  # would fire if not exhausted
    assert fired == [], f"user-initiated stop must NOT fire cb; got {fired!r}"
