"""IdleRotator — cycles idle1~idle4.gif while the pet sits in IDLE state.

Why not in PetStateMachine?  Idle rotation is purely a *visual* effect
on top of the IDLE state — the SM doesn't care which idle variant the
window is showing.  Keeping it out of the SM keeps the state enum
small and the rotation trivially testable.
"""
from __future__ import annotations
from typing import Callable, Optional

from PyQt6.QtCore import QTimer

from .state_machine import PetState


# Slot 0..3 maps onto idle1..idle4.gif.  Order is fixed (cycle).
IDLE_VARIANT_COUNT = 4


class IdleRotator:
    """Drive `window.set_idle_variant(i)` every `interval_s` seconds
    while SM state is IDLE."""

    def __init__(self, current_state_provider: Callable[[], PetState],
                 set_variant_cb: Callable[[int], None],
                 interval_s: int = 15):
        self._state = current_state_provider
        self._set_variant = set_variant_cb
        self._interval_s = max(1, int(interval_s))
        self._index = 0
        self._timer = QTimer()
        self._timer.setInterval(self._interval_s * 1000)
        self._timer.timeout.connect(self._on_tick)

    @property
    def interval_s(self) -> int:
        return self._interval_s

    @interval_s.setter
    def interval_s(self, v: int) -> None:
        """Live-update the rotation interval.  Restarts the timer if it
        was running so the new interval takes effect immediately."""
        self._interval_s = max(1, int(v))
        self._timer.setInterval(self._interval_s * 1000)
        if self._timer.isActive():
            # restart to apply new interval from "now"
            self._timer.start()

    def on_state_changed(self, s: PetState) -> None:
        """Hook this into the same callback that updates the window."""
        if s == PetState.IDLE:
            # Reset to index 0 every time we (re)enter IDLE so the user
            # sees a consistent start.
            self._index = 0
            self._set_variant(0)
            self._timer.start()
        else:
            self._timer.stop()

    def stop(self) -> None:
        self._timer.stop()

    def _on_tick(self) -> None:
        # Only rotate if we're still idle (state may have changed during wait).
        if self._state() != PetState.IDLE:
            self._timer.stop()
            return
        self._index = (self._index + 1) % IDLE_VARIANT_COUNT
        self._set_variant(self._index)
