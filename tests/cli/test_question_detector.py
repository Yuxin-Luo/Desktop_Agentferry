"""Tests for cli.question_detector (dev-doc/20 §3.4).

Adapted from makocode/server.js detectQuestion (server.js lines 1169–1197).

Key contract:
  - Returns None for non-question events.
  - Returns {"kind": "permission", ...} for tool_use requiring user consent.
  - Returns {"kind": "choice", "options": [str], "options_raw": [dict]} for
    multi-choice prompts (AskUserQuestion-style).
  - `safe_tool_set` is a frozen set, NOT a settings object — keeps this
    module independent of AppSettings (self-review #B).
"""
import pytest
from cli.question_detector import detect_question


SAFE = frozenset({"Read", "Glob", "Grep", "LS"})


def _tool_use_assistant(name, input_dict=None):
    """Build an assistant event with a single tool_use block."""
    return {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [{"type": "tool_use", "name": name,
                         "input": input_dict or {}}],
        },
    }


def _assistant_with_text(text):
    return {"type": "assistant",
            "message": {"role": "assistant",
                        "content": [{"type": "text", "text": text}]}}


# ---- None paths ---------------------------------------------------------

def test_no_question_for_result_event():
    assert detect_question({"type": "result"}, SAFE) is None


def test_no_question_for_assistant_text_only():
    """An assistant message with just text → not a question."""
    assert detect_question(_assistant_with_text("hello"), SAFE) is None


def test_no_question_for_user_message():
    """User messages are never questions."""
    assert detect_question({"type": "user"}, SAFE) is None


def test_no_question_for_thinking_event():
    assert detect_question({"type": "thinking"}, SAFE) is None


def test_no_question_for_assistant_no_content():
    """assistant event with no `message.content` array → None."""
    assert detect_question({"type": "assistant", "message": {}}, SAFE) is None


def test_no_question_when_event_has_no_data_key():
    """Events without 'data' key fall back to top-level (legacy path)."""
    assert detect_question({"type": "result"}, SAFE) is None


def test_no_question_for_non_dict_content():
    """If message.content is a string (legacy), not a list → None."""
    ev = {"type": "assistant",
          "message": {"role": "assistant", "content": "plain text"}}
    assert detect_question(ev, SAFE) is None


# ---- permission (auto-allow SAFE_TOOLS) ---------------------------------

def test_detect_permission_with_safe_tool():
    """Read is in safe_tool_set → auto-allow (no prompt)."""
    q = detect_question(_tool_use_assistant("Read"), SAFE)
    assert q == {"kind": "permission", "tool_name": "Read",
                 "auto_allow": True, "text": "工具 Read（自动允许）"}


def test_detect_permission_auto_allow_for_each_default_safe_tool():
    """All 4 default safe tools get auto-allow."""
    for tool in ("Read", "Glob", "Grep", "LS"):
        q = detect_question(_tool_use_assistant(tool), SAFE)
        assert q is not None
        assert q["kind"] == "permission"
        assert q["auto_allow"] is True
        assert q["tool_name"] == tool


def test_detect_permission_with_extra_safe_tool():
    """Extra tools passed in safe_tool_set → auto-allow."""
    extended = SAFE | {"WebSearch"}
    q = detect_question(_tool_use_assistant("WebSearch"), extended)
    assert q["auto_allow"] is True


def test_detect_permission_yields_question_for_non_safe_tool():
    """Write is not in SAFE → yields a Y/N permission question."""
    q = detect_question(_tool_use_assistant("Write"), SAFE)
    assert q == {"kind": "permission", "tool_name": "Write",
                 "auto_allow": False,
                 "text": "是否允许 Claude 使用 Write?"}


# ---- choice (multi-select) ----------------------------------------------

def test_detect_choice_options_raw_is_dict_list():
    """AskUserQuestion-style input with [{label, value}] options."""
    input_dict = {
        "question": "Pick a color",
        "options": [
            {"label": "红色", "value": "red"},
            {"label": "蓝色", "value": "blue"},
        ],
    }
    q = detect_question(_tool_use_assistant("AskUserQuestion", input_dict), SAFE)
    assert q["kind"] == "choice"
    assert q["text"] == "Pick a color"
    assert q["options"] == ["红色", "蓝色"]
    assert q["options_raw"] == [
        {"label": "红色", "value": "red"},
        {"label": "蓝色", "value": "blue"},
    ]


def test_detect_choice_falls_back_to_default_text():
    """When tool is non-safe AND input has no question field, use a default."""
    input_dict = {"options": [{"label": "yes", "value": "yes"}]}
    q = detect_question(_tool_use_assistant("SomeTool", input_dict), SAFE)
    assert q["kind"] == "choice"
    assert q["text"] == "请选择使用 SomeTool 的方式"
    assert q["options"] == ["yes"]
    assert q["options_raw"] == [{"label": "yes", "value": "yes"}]


def test_detect_choice_normalizes_string_options():
    """If options are plain strings (legacy), treat each as both label & value."""
    input_dict = {"options": ["yes", "no"]}
    q = detect_question(_tool_use_assistant("SomeTool", input_dict), SAFE)
    assert q["options"] == ["yes", "no"]
    assert q["options_raw"] == [
        {"label": "yes", "value": "yes"},
        {"label": "no", "value": "no"},
    ]


def test_detect_choice_handles_dict_missing_keys():
    """If a dict option has only label or only value, the other falls back."""
    input_dict = {"options": [{"label": "only-label"},
                              {"value": "only-value"}]}
    q = detect_question(_tool_use_assistant("SomeTool", input_dict), SAFE)
    assert q["options_raw"] == [
        {"label": "only-label", "value": "only-label"},
        {"label": "only-value", "value": "only-value"},
    ]


def test_detect_choice_skips_empty_dict_options():
    """Empty {} options are dropped (no label or value)."""
    input_dict = {"options": [{"label": "valid", "value": "v"}, {}, {"value": ""}]}
    q = detect_question(_tool_use_assistant("SomeTool", input_dict), SAFE)
    assert q["options_raw"] == [{"label": "valid", "value": "v"}]


def test_no_choice_when_options_empty():
    """Empty options list → falls through to permission Y/N."""
    q = detect_question(_tool_use_assistant("Write", {"options": []}), SAFE)
    assert q["kind"] == "permission"
    assert q["auto_allow"] is False


def test_no_choice_when_options_field_missing():
    """No 'options'/'choices' field in input → permission Y/N."""
    q = detect_question(_tool_use_assistant("Write", {"foo": "bar"}), SAFE)
    assert q["kind"] == "permission"
    assert q["auto_allow"] is False


def test_choices_alias_supported():
    """'choices' is an alias for 'options'."""
    input_dict = {"choices": [{"label": "L", "value": "V"}]}
    q = detect_question(_tool_use_assistant("SomeTool", input_dict), SAFE)
    assert q["kind"] == "choice"
    assert q["options_raw"] == [{"label": "L", "value": "V"}]


# ---- structural edge cases ----------------------------------------------

def test_event_with_data_wrapper_unwraps_to_inner():
    """If event is {data: {...}} (CCStreamReader shape), unwrap it."""
    ev = {"data": _tool_use_assistant("Read")}
    q = detect_question(ev, SAFE)
    assert q["auto_allow"] is True
    assert q["tool_name"] == "Read"


def test_event_data_none_falls_back_to_top_level():
    """event.data=None should not crash — fall back to top-level."""
    ev = {"data": None, "type": "result"}
    assert detect_question(ev, SAFE) is None


def test_malformed_tool_use_block_skipped():
    """tool_use block without 'type' field → not recognized as a question."""
    ev = {"type": "assistant",
          "message": {"content": [{"name": "Read"}]}}
    assert detect_question(ev, SAFE) is None


def test_multiple_tool_use_blocks_first_match_wins():
    """When content has multiple tool_use blocks, first one wins."""
    ev = {"type": "assistant",
          "message": {"content": [
              {"type": "tool_use", "name": "Read", "input": {}},
              {"type": "tool_use", "name": "Write", "input": {}},
          ]}}
    q = detect_question(ev, SAFE)
    assert q["tool_name"] == "Read"
    assert q["auto_allow"] is True