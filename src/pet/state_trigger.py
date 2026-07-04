"""StateTrigger: union of dual-track event sources feeding PetStateMachine."""
from __future__ import annotations
import time
from typing import Callable, Optional

from .state_machine import EVENT, PetStateMachine, PetState
from utils.log import get_logger


_log = get_logger("aemeath.trigger")


class StateTrigger:
    def __init__(self, sm: PetStateMachine,
                 primary: Callable[[], Optional[EVENT]],
                 fallback: Optional[Callable[[], Optional[EVENT]]] = None,
                 window=None,
                 debounce_s: float = 1.0):
        self.sm = sm
        self.primary = primary
        self.fallback = fallback
        self.window = window
        self.debounce_s = debounce_s
        self._last_emit: dict[PetState, float] = {}

    def tick(self) -> None:
        evt = self.primary()
        source = "primary(B)"
        if evt is None and self.fallback is not None:
            evt = self.fallback()
            source = "fallback(A)"
        if evt is None:
            return
        new_state = self.sm.on_event(evt)
        if new_state == self.sm.state and self._is_debounced(new_state):
            return
        try:
            if self.window is not None:
                self.window.set_state(new_state)
        except Exception as e:
            _log.warning(f"window.set_state failed: {e}")
        _log.debug(f"state={new_state} via {source}")
        self._last_emit[new_state] = time.time()

    def _is_debounced(self, state) -> bool:
        last = self._last_emit.get(state)
        return last is not None and (time.time() - last) < self.debounce_s
