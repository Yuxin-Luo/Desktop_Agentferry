"""SAFE_TOOLS whitelist (dev-doc/20 §3.5).

Adapted from makocode/server.js (MIT, (c) 2026 liebaojun)
  Original path: Reference/Code/makocode/server.js
  Original lines: 41–47 (SAFE_TOOLS Set) + 1183 (auto-allow check)

License of this file (aemeath):
  SPDX-License-Identifier: GPL-3.0-or-later

Policy (dev-doc/20 §3.5, user decision #7 — 2026-07-04 晚):
  - Default whitelist = {Read, Glob, Grep, LS}  ← strict 4 items.
  - User entries in settings.cc.safe_tools ADD to the default (not replace).
  - Any side-effect tool (Write/Edit/Copy/Bash/Delete/...) is FORBIDDEN in
    the whitelist — even if user adds it, is_safe_tool returns False.
  - Reason: every destructive operation must require explicit user consent;
    no "always allow" persistence needed.

Usage:
  from cli.safe_tools import _DEFAULT_SAFE, is_safe_tool
  ...
  extra = set(settings.cc.safe_tools or [])
  safe_set = _DEFAULT_SAFE | extra        # used by question_detector
  if is_safe_tool(name, settings): ...    # direct check
"""
from __future__ import annotations
from typing import Set, FrozenSet

from config.settings import AppSettings


# Public set so callers (e.g. Orchestrator.__init__) can pre-freeze a combined
# set without hitting settings on every event.  Frozen to prevent accidental
# mutation.
_DEFAULT_SAFE: FrozenSet[str] = frozenset({"Read", "Glob", "Grep", "LS"})

# Tools whose presence in settings.cc.safe_tools we ignore outright — they
# are side-effectful and policy-forbidden from auto-allow.
_FORBIDDEN: FrozenSet[str] = frozenset({
    "Write", "Edit", "MultiEdit", "Delete", "Copy",
    "Bash", "Shell", "NotebookEdit",
})


def is_safe_tool(name: str, settings: AppSettings) -> bool:
    """True iff `name` may be auto-allowed without a user prompt.

    Resolution order:
      1. If `name` is in _FORBIDDEN → False (policy wins over settings).
      2. If `name` is in _DEFAULT_SAFE → True.
      3. If `name` is in settings.cc.safe_tools → True.
      4. Otherwise → False.
    """
    if name in _FORBIDDEN:
        return False
    if name in _DEFAULT_SAFE:
        return True
    extra = set(settings.cc.safe_tools or [])
    return name in extra