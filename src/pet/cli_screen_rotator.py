"""CliScreenRotator — content-driven screen swap during CC runs.

dev-doc/17 §2.3: replaces the old 8s-QTimer-driven rotation with
phase-driven swaps.  The rotator now receives phase notifications
from the title watcher (`notify_phase`) and swaps to the appropriate
screen GIF without any timer.

Screen mapping:
  default  -> screen1.gif  (CC start / entry)
  thinking -> screen2.gif  (Claude processing)
  asking   -> screen3.gif  (Claude asking user a question)
  error    -> screen4.gif  (error or negative evaluation)
"""
from __future__ import annotations
from typing import Callable, Dict, Optional

from .state_machine import PetState


class CliScreenRotator:
    """Drive `swap_cb(file_name)` based on CC content phase.

    The rotator is driven by `notify_phase()` calls from the
    Orchestrator's title-poll loop.  It holds no QTimer.
    """

    DEFAULT_PHASE_MAP: Dict[str, str] = {
        "default":  "screen1.gif",
        "thinking": "screen2.gif",
        "asking":   "screen3.gif",
        "error":    "screen4.gif",
    }

    def __init__(self,
                 current_state_provider: Callable[[], PetState],
                 swap_cb: Callable[[str], None],
                 screen_for_phase: Optional[Dict[str, str]] = None):
        self._state = current_state_provider
        self._swap = swap_cb
        self._phase_to_screen = dict(self.DEFAULT_PHASE_MAP)
        if screen_for_phase is not None:
            self._phase_to_screen.update(screen_for_phase)
        self._current_screen: str = "screen1.gif"

    @property
    def current_screen(self) -> str:
        return self._current_screen

    def notify_phase(self, phase: Optional[str]) -> None:
        """Called by the Orchestrator whenever the xterm title changes.
        Swap to the screen matching `phase`, or to default if None."""
        target = self._phase_to_screen.get(phase or "default", "screen1.gif")
        if target != self._current_screen:
            print(f"[CliScreenRotator] phase={phase}, screen {self._current_screen} -> {target}")
            self._current_screen = target
            self._swap(target)

    def on_state_changed(self, s: PetState) -> None:
        """When entering CLI_THINKING or CLI_LONG_WAIT, immediately show
        screen1 (entry/default).  On any other state, do nothing — the
        state machine's own transition will bring the IDLE carousel back."""
        if s in (PetState.CLI_THINKING, PetState.CLI_LONG_WAIT):
            self._current_screen = "screen1.gif"
            self._swap(self._current_screen)

    def stop(self) -> None:
        """No-op: no QTimer to stop.  Kept for interface compatibility."""
        pass
