"""MusicTimer — schedule a one-shot random-song play after N minutes of IDLE.

Per dev-doc/11 §2.5: each time SM enters IDLE, we (re)start a single-shot
timer.  When it fires, MusicPlayer.play_random_now() picks one mp3 and
plays it (no loop).  Leaving IDLE (e.g. user opens chat) stops the timer.
"""
from __future__ import annotations
from typing import Callable

from PyQt6.QtCore import QTimer

from .state_machine import PetState


class MusicTimer:
    def __init__(self, current_state_provider: Callable[[], PetState],
                 play_cb: Callable[[], None],
                 interval_min: int = 5):
        self._state = current_state_provider
        self._play = play_cb
        self._interval_min = max(1, int(interval_min))
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(self._interval_min * 60 * 1000)
        self._timer.timeout.connect(self._on_fire)

    @property
    def interval_min(self) -> int:
        return self._interval_min

    @interval_min.setter
    def interval_min(self, v: int) -> None:
        """Live-update the interval.  Restarts the timer if it was
        running so the new countdown starts from "now"."""
        self._interval_min = max(1, int(v))
        self._timer.setInterval(self._interval_min * 60 * 1000)
        if self._timer.isActive():
            self._timer.start()  # restart countdown with new interval

    def on_state_changed(self, s: PetState) -> None:
        if s == PetState.IDLE:
            self._timer.start()
        else:
            self._timer.stop()

    def stop(self) -> None:
        self._timer.stop()

    def _on_fire(self) -> None:
        # Only fire if we're still idle — the timer could have raced.
        if self._state() != PetState.IDLE:
            return
        self._play()
