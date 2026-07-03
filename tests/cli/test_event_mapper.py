from src.cli.event_mapper import cc_event_to_pet_state, EVENT, normalize
from src.pet.state_machine import PetState, EVENT as PET_EVT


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
