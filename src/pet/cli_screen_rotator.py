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

dev-doc/21 pin: error/asking phases have a minimum hold time so the
user actually sees screen3/4 even if CC immediately fires `result`/
`default` after.  `asking` is held until the user sends input
(released via `release_asking()`); `error` is held for ≥2 seconds.
"""
from __future__ import annotations
import time
from typing import Callable, Dict, Optional

from PyQt6.QtCore import QTimer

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
        # dev-doc/21 pin: "asking" phase is held until the user replies;
        # `release_asking()` clears it.  While held, `thinking` and
        # `default` notifications are stored in `_pending_phase` but do
        # NOT swap the screen — pet stays on screen3 (asking) so the
        # user actually sees it during the choice modal.  When the pin
        # is released, the most recent pending phase is applied.
        self._asking_held = False
        self._pending_phase: str = "default"
        # "error" phase is held ≥2s so the user actually sees screen4
        # even when CC fires `result` immediately after.
        self._error_hold_until: float = 0.0
        self._hold_timer: Optional[QTimer] = None

    @property
    def current_screen(self) -> str:
        return self._current_screen

    def notify_phase(self, phase: Optional[str]) -> None:
        """Called by the Orchestrator whenever the xterm title changes.
        Swap to the screen matching `phase`, or to default if None.

        Pin rules (dev-doc/21):
          - asking: latch `_asking_held=True`; ignore `thinking` /
            `default` updates while held (stored in `_pending_phase`).
            Released via `release_asking()` → apply pending.
          - error:  latch `_error_hold_until = now + 2s`; ignore
            `default` updates while held.
          - thinking/error: forward progress always wins — clears pins.
        """
        normalized = phase or "default"

        # ---- (a) new asking phase: arm the pin
        if normalized == "asking":
            self._asking_held = True
            self._error_hold_until = 0.0
            self._pending_phase = "asking"
        # ---- (b) error phase: schedule the 2s hold
        elif normalized == "error":
            self._error_hold_until = time.time() + 2.0
            if self._hold_timer is None:
                self._hold_timer = QTimer()
                self._hold_timer.setSingleShot(True)
                self._hold_timer.timeout.connect(self._on_hold_release)
            else:
                self._hold_timer.stop()
            self._hold_timer.start(2000)
        # ---- (c) thinking: forward progress → clear pins + clear ask hold
        elif normalized == "thinking":
            # If a thinking event arrives while asking is held, the
            # user has effectively replied (CC is now processing).
            # Stash it as the pending phase; ask_release_asking()
            # will apply it.
            if self._asking_held:
                self._pending_phase = "thinking"
                return
        # ---- (d) default: check holds
        elif normalized == "default":
            if self._asking_held:
                self._pending_phase = "default"
                print(f"[CliScreenRotator] phase=default deferred (asking held)")
                return
            if time.time() < self._error_hold_until:
                print(f"[CliScreenRotator] phase=default suppressed (error hold)")
                return

        # ---- apply (only when no pin is blocking)
        target = self._phase_to_screen.get(normalized, "screen1.gif")
        if target != self._current_screen:
            print(f"[CliScreenRotator] phase={normalized}, screen {self._current_screen} -> {target}")
            self._current_screen = target
            self._swap(target)

    def release_asking(self) -> None:
        """dev-doc/21: user sent input — release the asking-pin and apply
        whatever phase the most recent (pending) update wanted."""
        if not self._asking_held:
            return
        self._asking_held = False
        # Apply pending (might be "thinking" or "default" depending on
        # what CC emitted while the modal was up).  This is the LAST
        # notification we saw — recent events should win.
        target_phase = self._pending_phase
        self._pending_phase = "default"
        target = self._phase_to_screen.get(target_phase, "screen1.gif")
        if target != self._current_screen:
            print(f"[CliScreenRotator] asking released → pending={target_phase}, "
                  f"screen {self._current_screen} -> {target}")
            self._current_screen = target
            self._swap(target)

    def _on_hold_release(self) -> None:
        """Internal: 2s error-hold timer fires.  Drops the error hold
        so `default` can apply if no fresh signal has arrived."""
        self._error_hold_until = 0.0

    def on_state_changed(self, s: PetState) -> None:
        """When entering CLI_THINKING or CLI_LONG_WAIT, immediately show
        screen1 (entry/default).  On any other state, do nothing — the
        state machine's own transition will bring the IDLE carousel back.
        Also reset phase pins so a new CC run starts clean."""
        if s in (PetState.CLI_THINKING, PetState.CLI_LONG_WAIT):
            self._current_screen = "screen1.gif"
            self._asking_held = False
            self._pending_phase = "default"
            self._error_hold_until = 0.0
            self._swap(self._current_screen)

    def stop(self) -> None:
        """No-op: no QTimer to stop.  Kept for interface compatibility."""
        if self._hold_timer is not None:
            self._hold_timer.stop()
        pass
