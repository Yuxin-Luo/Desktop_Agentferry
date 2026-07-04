"""Extract multi-choice / permission questions from Claude stream-json events.

Adapted from makocode/server.js detectQuestion (server.js lines 1169–1197).

License of this file (aemeath):
  SPDX-License-Identifier: GPL-3.0-or-later
  See https://github.com/<原作者>/makocode

Returns one of:
  None
  {"kind": "permission", "tool_name": str,
   "auto_allow": bool, "text": str}
  {"kind": "choice", "text": str,
   "options": [str],                  # display labels
   "options_raw": [{label, value}]}   # raw dicts for stdin write

options_raw vs options:
  - `options` is a label-only list for the dialog UI.
  - `options_raw` keeps the original dict (or {label=value} synthetic dict
    when the source was a plain string) so callers can write the correct
    *value* to claude's stdin (often different from the displayed label,
    e.g. Chinese label "是" → English value "yes").
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Set


def detect_question(event: dict, safe_tool_set: Set[str]) -> Optional[Dict[str, Any]]:
    """Inspect a stream-json event; return a question dict or None.

    `safe_tool_set` is the orchestrator's pre-frozen union of the default
    safe-tools whitelist and any user-configured extras.  Passed as a set
    (not settings) so this module has zero coupling to AppSettings — see
    dev-doc/20 §3.4 self-review #B.

    dev-doc/21: AskUserQuestion has a special branch — it ALWAYS returns
    a `choice` kind (never the Y/N permission fallback) so that
    AskUserQuestion is handled as a multi-choice modal, matching the
    user's UX expectation.  Any other tool that happens to have an
    `options` / `choices` key in its input also returns `choice`.
    """
    # CCStreamReader wraps payloads under {"data": <inner>}; tolerate both.
    data = event.get("data") if event.get("data") is not None else event
    if data.get("type") != "assistant":
        return None
    msg = data.get("message") or {}
    content = msg.get("content")
    if not isinstance(content, list):
        return None

    for block in content:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        name = block.get("name", "")
        input_dict = block.get("input") or {}

        # dev-doc/21: AskUserQuestion ALWAYS routes through the choice
        # modal, regardless of whether options were cleanly parsed.  We
        # synthesise empty options so ask_choice shows a message and the
        # caller (main.py) can still drive the asking-phase screen.
        if name == "AskUserQuestion":
            raw_opts = _extract_options_raw(input_dict)
            return {
                "kind": "choice",
                "text": input_dict.get("question",
                                       "CC 想问你一个问题 — 但选项格式异常"),
                "options": [o["label"] for o in raw_opts],
                "options_raw": raw_opts,
            }

        # Auto-allow: tool is in safe_tool_set.
        if name in safe_tool_set:
            return {"kind": "permission", "tool_name": name,
                    "auto_allow": True,
                    "text": f"工具 {name}（自动允许）"}

        # Structured choice: any tool with options / choices input.
        raw_opts = _extract_options_raw(input_dict)
        if raw_opts:
            return {
                "kind": "choice",
                "text": input_dict.get("question",
                                        f"请选择使用 {name} 的方式"),
                "options": [o["label"] for o in raw_opts],
                "options_raw": raw_opts,
            }

        # Fallback: Y/N permission (user decision #4: no "always allow").
        return {"kind": "permission", "tool_name": name,
                "auto_allow": False,
                "text": f"是否允许 Claude 使用 {name}?"}

    return None


def _extract_options_raw(inp: dict) -> List[Dict[str, str]]:
    """Pull [{label, value}, ...] from an AskUserQuestion-shaped `input`.

    Supports both `options` and `choices` keys (makocode uses `options`).
    Tolerant of mixed dict / string items.
    """
    raw = inp.get("options") or inp.get("choices")
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, str]] = []
    for o in raw:
        if isinstance(o, dict):
            label = str(o.get("label") or o.get("text") or o.get("title") or "")
            value = str(o.get("value") or o.get("label") or label)
            if label or value:
                out.append({"label": label or value, "value": value or label})
        else:
            s = str(o)
            if s:
                out.append({"label": s, "value": s})
    return out