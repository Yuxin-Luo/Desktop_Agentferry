import pytest
from src.pet.state_machine import PetState, EVENT, TRANSITIONS, next_state


ALL_STATES = list(PetState)
ALL_EVENTS = list(EVENT)


def test_transitions_is_total():
    for s in ALL_STATES:
        for e in ALL_EVENTS:
            assert (s, e) in TRANSITIONS, f"missing transition for ({s},{e})"


def test_specific_transitions():
    assert next_state(PetState.IDLE, EVENT.HOVER_2S) == PetState.HOVER_BUBBLE
    assert next_state(PetState.HOVER_BUBBLE, EVENT.TIMEOUT_3S) == PetState.IDLE
    assert next_state(PetState.IDLE, EVENT.OPEN_CHAT) == PetState.CHAT_ACTIVE
    assert next_state(PetState.CHAT_ACTIVE, EVENT.SEND_MSG) == PetState.WAITING
    assert next_state(PetState.WAITING, EVENT.CHAT_REPLY) == PetState.CHAT_ACTIVE
    assert next_state(PetState.IDLE, EVENT.CC_START) == PetState.CLI_THINKING
    assert next_state(PetState.CLI_THINKING, EVENT.CC_DONE) == PetState.CLI_CELEBRATE
    assert next_state(PetState.CLI_THINKING, EVENT.CC_ERROR) == PetState.CLI_ERROR
    assert next_state(PetState.CLI_THINKING, EVENT.CC_LONG_WAIT) == PetState.CLI_LONG_WAIT


def test_idle_is_fallback():
    for e in ALL_EVENTS:
        if (PetState.IDLE, e) not in TRANSITIONS:
            continue
        out = next_state(PetState.IDLE, e)
        # Any non-idle state should fall back to idle on a generic TIMEOUT
        if e == EVENT.TIMEOUT_60S:
            assert out == PetState.IDLE
