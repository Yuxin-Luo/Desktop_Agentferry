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
import re
from typing import Optional

from pet.state_machine import EVENT


# dev-doc/20 §3.6 fix: in REPL mode, CC stays alive after each `result`
# (it just answered one user turn; the next user input is coming).
# Only mark CC_DONE when the *subprocess* exits (type="exit" with code).
CC_TO_PET_EVENT = {
    "thinking":       EVENT.CC_THINKING,
    "tool_use":       EVENT.CC_THINKING,
    "content_delta":  EVENT.CC_THINKING,
    "result":         EVENT.CC_THINKING,  # REPL: stays alive, awaiting next turn
    "done":           EVENT.CC_THINKING,  # REPL: stays alive, awaiting next turn
    "exit":           EVENT.CC_DONE,      # subprocess exited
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
      default  ← result, done (REPL: back to waiting state)
      thinking ← thinking, tool_use (non-AskUserQuestion), content_delta,
                 assistant (CC is producing a response right now)
      asking   ← AskUserQuestion tool_use; permission_ask
      error    ← error; tool_use_result{is_error}; exit{code!=0}

    dev-doc/20 §3.6 fix: `result`/`done` keep phase="default" but do
    NOT trigger CC_DONE — the subprocess is still running in REPL mode.
    Also: CC CLI's stream-json is thin — only `assistant` and `result`
    are reliably emitted for plain Q&A turns; finer-grained
    `thinking`/`content_delta` only fire when CC uses tools or with
    specific verbose modes.  Treating every `assistant` as "thinking"
    covers the common case.
    """
    data = event.get("data") if event.get("data") is not None else event
    t = data.get("type")

    if t in ("thinking", "content_delta"):
        return "thinking"
    if t == "tool_use":
        # Detect AskUserQuestion (multi-choice) → asking phase
        msg = data.get("message") or {}
        content = msg.get("content") or []
        if isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                name = block.get("name", "")
                if name == "AskUserQuestion":
                    return "asking"
        # Other tool_use → thinking
        return "thinking"
    if t == "assistant":
        # CC is producing a turn (Q&A or tool call).  Treat as thinking.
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


# ---- dev-doc/21 text-phase fallback ----------------------------------------
# CC CLI does NOT always emit tool_use for AskUserQuestion — in plain Q&A
# it just writes "A. ... B. ..." text.  And tool errors sometimes appear
# as plain text.  Detect both patterns so screen3 / screen4 can fire.

# Conservative: only fire on real signals, not common words.
_ERROR_PATTERNS = [
    re.compile(r"\btraceback\b", re.IGNORECASE),
    re.compile(r"\bexception\b", re.IGNORECASE),
    re.compile(r"\berror[:\s]\b", re.IGNORECASE),
    re.compile(r"\bfail(?:ed|ing|ure)?\b", re.IGNORECASE),
    re.compile(r"^(?:error|exception|fatal)", re.IGNORECASE | re.MULTILINE),
    re.compile(r"(?:异常|失败|致命错误|错误[:：])", re.IGNORECASE),
]

# dev-doc/21 simplify: any list-style enumeration pattern.  Match by
# counting NEWLINE-separated numbered/lettered items (A./B., A/B/, 1./2.,
# 1) 2), bullets -, *) and demanding AT LEAST TWO items so casual
# sentences containing "A." in the middle don't trigger.
_OPTION_ITEM = re.compile(
    r"^\s*(?:"
    r"[A-Da-d][\.\)、]\s*\S"        # A. / A) / A、
    r"|\d{1,2}[\.\)、]\s*\S"        # 1. / 1) / 1、
    r"|[A-Da-d]\s+[A-Da-d]"         # "A B" form fallback (rare)
    r")",
    re.MULTILINE,
)

# Explicit question / selection language — triggers even with a single item.
_OPTION_PROMPT = [
    re.compile(r"(?:请选择|请选择以下|选择|选项|选择:)", re.IGNORECASE),
    re.compile(r"\bdo you want\b", re.IGNORECASE),
    re.compile(r"\bwould you like\b", re.IGNORECASE),
    re.compile(r"\bshall i\b", re.IGNORECASE),
    re.compile(r"\bplease (?:choose|pick|select)\b", re.IGNORECASE),
    re.compile(r"\byou want me to\b", re.IGNORECASE),
    # CC's XML-ish "AskUserQuestion" wrapper that gets emitted as plain
    # text (so user can see what CC offered) — when it shows up, switch
    # to asking phase even without an explicit A./B./1./2. enumeration.
    re.compile(r"<\s*AskUserQuestion\b", re.IGNORECASE),
    re.compile(r'"\s*options"\s*:\s*\[', re.IGNORECASE),
    re.compile(r'"label"\s*:\s*"[^"]+".*"label"\s*:\s*"', re.IGNORECASE
               | re.DOTALL),
]


def phase_for_text(text: str) -> Optional[str]:
    """Detect error / option patterns in plain text output.

    Falls through to None if neither pattern matches.  Used as a
    supplement to `phase_for(event)` so that screens 3 and 4 fire
    even when CC emits plain text (no `tool_use` / `tool_use_result`
    events).

    Order of precedence:
      error > asking > None

    A real `phase_for(event)` hit (e.g. `tool_use` with name=
    AskUserQuestion) still wins because callers check it first.
    """
    if not text or not isinstance(text, str):
        return None
    for pat in _ERROR_PATTERNS:
        if pat.search(text):
            return "error"
    # Two-or-more enumerated items → option list.
    items = _OPTION_ITEM.findall(text)
    if len(items) >= 2:
        return "asking"
    # Explicit "please choose" / "would you like" / AskUserQuestion
    # markers → asking even with a single item.
    for pat in _OPTION_PROMPT:
        if pat.search(text):
            return "asking"
    return None
