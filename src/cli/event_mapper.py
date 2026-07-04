"""Map CC stream-json events to Aemeath state-machine EVENTS.

dev-doc/20 §3.6 adds two phase-oriented functions:
  - phase_for(event)   → Optional[str]  (phase NAME, not filename)
  - phase_label(phase) → str            (display string for the CCDialog status bar)

The phase name ("default"/"thinking"/"asking"/"error") is consumed by:
  - cli_screen_rotator.notify_phase(...) which internally maps to screen{1..4}.gif
  - CCDialog.set_status_phase(...) via phase_label()

Returning a phase NAME (not a filename) keeps screen→asset mapping in one
place (the rotator).  See dev-doc/20 §3.6 self-review #1.
"""
from __future__ import annotations
from typing import Optional

from pet.state_machine import EVENT


CC_TO_PET_EVENT = {
    "thinking":       EVENT.CC_THINKING,
    "tool_use":       EVENT.CC_THINKING,
    "content_delta":  EVENT.CC_THINKING,
    "result":         EVENT.CC_DONE,
    "done":           EVENT.CC_DONE,
    "error":          EVENT.CC_ERROR,
    "permission_ask": EVENT.CC_THINKING,  # CC is awaiting user → keep current thinking state alive
}


def cc_event_to_pet_state(evt: dict) -> Optional[EVENT]:
    return CC_TO_PET_EVENT.get(evt.get("type"))


# ---- dev-doc/20 §3.6: phase mapping (name only) ---------------------------

_PHASE_KEYS = {"default", "thinking", "asking", "error"}

# Display labels for the CCDialog status bar (dev-doc/20 §3.6).
_PHASE_LABEL = {
    "default":  "✓ Idle",
    "thinking": "🧠 Thinking…",
    "asking":   "❓ Asking…",
    "error":    "⚠ Error",
}


def phase_for(event: dict) -> Optional[str]:
    """Return the phase NAME for an event, or None if no phase change.

    Important: returns the phase key (e.g. "thinking"), NOT a filename
    ("screen2.gif").  cli_screen_rotator owns phase→filename mapping.

    Drives:
      default  ← result, done
      thinking ← thinking, tool_use, content_delta
      asking   ← permission_ask
      error    ← error; tool_use_result{is_error}; exit{code!=0}
    """
    data = event.get("data") if event.get("data") is not None else event
    t = data.get("type")

    if t in ("thinking", "tool_use", "content_delta"):
        return "thinking"
    if t == "permission_ask":
        return "asking"
    if t in ("result", "done"):
        return "default"
    if t == "error":
        return "error"

    # Fine-grained error detection on tool results.
    if t == "tool_use_result":
        result = data.get("content") or {}
        if isinstance(result, dict):
            if result.get("is_error"):
                return "error"
            if result.get("exit_code", 0) != 0:
                return "error"

    # Subprocess exit event with non-zero code (runner.stream_events yield).
    if t == "exit" and data.get("code", 0) != 0:
        return "error"

    return None


def phase_label(phase: Optional[str]) -> str:
    """Return the human-readable label for a phase key.

    Falls back to phase or "default" if phase is None — never returns None
    so it's safe to pass to QLabel.setText.
    """
    return _PHASE_LABEL.get(phase or "default", phase or "default")


def normalize(raw_event: dict) -> dict:
    """Promote a raw stdout JSON event into Aemeath's internal shape."""
    return {"source": "cc_stdout", "type": raw_event.get("type"), "data": raw_event}
