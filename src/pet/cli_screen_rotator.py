"""CliScreenRotator — cycles through screen1..screen4.gif while the
pet is in CLI_THINKING or CLI_LONG_WAIT.

Why outside PetStateMachine: pure visual rotation, mirrors the
IdleRotator pattern (current_state_provider, swap_cb, interval).
Keeping it out of the SM keeps the state enum small and the rotation
trivially testable.

Bug C / dev-doc/16 §2: prior to this fix, STATE_GIFS[CLI_THINKING]
was hard-coded to 'screen1.gif', so the user only ever saw screen1
during CC runs.  This rotator swaps GIFs every `interval_s` seconds.

Note: the rotator does NOT mutate the state machine — it only swaps
PetWindow's GIF file directly.  The state stays at CLI_THINKING /
CLI_LONG_WAIT until SM transitions out; CliScreenRotator stops on
exit.
"""
from __future__ import annotations
from typing import Callable

from PyQt6.QtCore import QTimer

from .state_machine import PetState


class CliScreenRotator:
    """Drive `swap_cb(file_name)` every `interval_s` seconds while SM
    state is CLI_THINKING or CLI_LONG_WAIT.

    The swap callback receives the basename ('screen1.gif' etc.) so
    callers can sanity-check the request before re-loading the GIF.
    """

    SCREENS = ["screen1.gif", "screen2.gif", "screen3.gif", "screen4.gif"]
    DEFAULT_INTERVAL_S = 8

    def __init__(self,
                 current_state_provider: Callable[[], PetState],
                 swap_cb: Callable[[str], None],
                 interval_s: int = DEFAULT_INTERVAL_S):
        self._state = current_state_provider
        self._swap = swap_cb
        self._interval_s = max(1, int(interval_s))
        self._index = 0
        # QTimer with no parent can be GC'd mid-test, killing the
        # underlying C++ timer and triggering "current thread's event
        # dispatcher has already been destroyed" warnings when the
        # fixture is torn down between tests.  Tests pass an `app` via
        # the QTimer parent binding (see tests/pet/test_cli_screen_rotator.py).
        self._timer = QTimer()
        self._timer.setInterval(self._interval_s * 1000)
        self._timer.timeout.connect(self._on_tick)

    @property
    def interval_s(self) -> int:
        return self._interval_s

    @interval_s.setter
    def interval_s(self, v: int) -> None:
        """Live-update the rotation interval."""
        self._interval_s = max(1, int(v))
        self._timer.setInterval(self._interval_s * 1000)
        if self._timer.isActive():
            self._timer.start()  # restart countdown from "now"

    def on_state_changed(self, s: PetState) -> None:
        """Wire to PetWindow state-changed callback.

        CLI_THINKING and CLI_LONG_WAIT both keep the rotation active so
        the user sees screen cycling throughout the entire CC run.  Any
        other state stops it (we don't fight with IdleRotator or any
        fixed mapping in STATE_GIFS).
        """
        if s in (PetState.CLI_THINKING, PetState.CLI_LONG_WAIT):
            if not self._timer.isActive():
                self._index = 0
                # Immediate first swap so we don't sit on whatever was
                # last rendered (likely idle1.gif from IDLE→CLI_THINKING
                # transition).  Swap to screen1 right away.
                self._swap(self.SCREENS[0])
                self._timer.start()
        else:
            if self._timer.isActive():
                self._timer.stop()

    def stop(self) -> None:
        self._timer.stop()

    def _on_tick(self) -> None:
        if self._state() not in (PetState.CLI_THINKING, PetState.CLI_LONG_WAIT):
            self._timer.stop()
            return
        self._index = (self._index + 1) % len(self.SCREENS)
        self._swap(self.SCREENS[self._index])

    # --- test helpers ---
    @property
    def current_screen(self) -> str:
        return self.SCREENS[self._index % len(self.SCREENS)]
