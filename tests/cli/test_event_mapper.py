from cli.event_mapper import (
    cc_event_to_pet_state, phase_for, phase_label, _PHASE_KEYS, _PHASE_LABEL,
    EVENT, normalize,
)
from pet.state_machine import PetState, EVENT as PET_EVT


def test_thinking_maps_to_cli_thinking():
    assert cc_event_to_pet_state({"type": "thinking"}) == PET_EVT.CC_THINKING


def test_tool_use_maps_to_cli_thinking():
    assert cc_event_to_pet_state({"type": "tool_use", "name": "Read"}) == PET_EVT.CC_THINKING


def test_content_delta_maps_to_cli_thinking():
    assert cc_event_to_pet_state({"type": "content_delta"}) == PET_EVT.CC_THINKING


def test_result_maps_to_cc_done():
    assert cc_event_to_pet_state({"type": "result"}) == PET_EVT.CC_DONE


def test_error_maps_to_cc_error():
    assert cc_event_to_pet_state({"type": "error"}) == PET_EVT.CC_ERROR


def test_permission_ask_maps_to_thinking_keepalive():
    assert cc_event_to_pet_state({"type": "permission_ask"}) == PET_EVT.CC_THINKING


# ---- dev-doc/20 §3.6: phase_for + phase_label ----------------------------

def test_phase_for_thinking_returns_phase_name_not_filename():
    """phase_for returns phase NAME ('thinking'), NOT screen filename."""
    assert phase_for({"type": "thinking"}) == "thinking"


def test_phase_for_tool_use_returns_thinking():
    assert phase_for({"type": "tool_use"}) == "thinking"


def test_phase_for_content_delta_returns_thinking():
    assert phase_for({"type": "content_delta"}) == "thinking"


def test_phase_for_permission_ask_returns_asking():
    assert phase_for({"type": "permission_ask"}) == "asking"


def test_phase_for_result_returns_default():
    assert phase_for({"type": "result"}) == "default"


def test_phase_for_done_returns_default():
    assert phase_for({"type": "done"}) == "default"


def test_phase_for_error_returns_error():
    assert phase_for({"type": "error"}) == "error"


def test_phase_for_tool_use_result_is_error_returns_error():
    """If claude reports a tool_use_result with is_error=true → error phase."""
    ev = {"type": "tool_use_result",
          "content": {"is_error": True}}
    assert phase_for(ev) == "error"


def test_phase_for_tool_use_result_nonzero_exit_returns_error():
    ev = {"type": "tool_use_result", "content": {"exit_code": 1}}
    assert phase_for(ev) == "error"


def test_phase_for_tool_use_result_zero_exit_returns_none():
    """A successful tool_use_result → no phase change."""
    ev = {"type": "tool_use_result", "content": {"exit_code": 0}}
    assert phase_for(ev) is None


def test_phase_for_exit_nonzero_returns_error():
    """Subprocess exit event with non-zero code → error."""
    assert phase_for({"type": "exit", "code": 1}) == "error"


def test_phase_for_exit_zero_returns_none():
    assert phase_for({"type": "exit", "code": 0}) is None


def test_phase_for_unknown_event_returns_none():
    assert phase_for({"type": "some_future_event"}) is None


def test_phase_for_unwraps_data_wrapper():
    """phase_for handles {'data': {...}} CCStreamReader shape."""
    assert phase_for({"data": {"type": "thinking"}}) == "thinking"


def test_phase_for_handles_data_none():
    """event.data=None should fall back to top-level (not crash)."""
    assert phase_for({"data": None, "type": "thinking"}) == "thinking"


def test_phase_for_never_returns_filename():
    """Regression: phase_for must return phase NAME, not 'screen2.gif'."""
    result = phase_for({"type": "thinking"})
    assert result is None or result in _PHASE_KEYS
    assert not result or not result.endswith(".gif")


def test_phase_keys_is_exactly_four():
    """Defensive: _PHASE_KEYS must match CliScreenRotator.DEFAULT_PHASE_MAP keys."""
    from pet.cli_screen_rotator import CliScreenRotator
    assert _PHASE_KEYS == set(CliScreenRotator.DEFAULT_PHASE_MAP.keys())


def test_phase_label_default():
    assert phase_label("default") == "✓ Idle"


def test_phase_label_thinking():
    assert phase_label("thinking") == "🧠 Thinking…"


def test_phase_label_asking():
    assert phase_label("asking") == "❓ Asking…"


def test_phase_label_error():
    assert phase_label("error") == "⚠ Error"


def test_phase_label_none_returns_default_label():
    """phase_label(None) must return the default label (not None)."""
    assert phase_label(None) == "✓ Idle"


def test_phase_label_unknown_returns_phase_or_default():
    """Unknown phase string falls back to the string itself or 'default'."""
    # No exception; result is a non-empty string.
    out = phase_label("something_else")
    assert isinstance(out, str) and out
