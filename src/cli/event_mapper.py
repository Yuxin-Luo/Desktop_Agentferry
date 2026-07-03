"""Map CC stream-json events to Aemeath state-machine EVENTS."""
from __future__ import annotations
from typing import Optional

from src.pet.state_machine import EVENT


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


def normalize(raw_event: dict) -> dict:
    """Promote a raw stdout JSON event into Aemeath's internal shape."""
    return {"source": "cc_stdout", "type": raw_event.get("type"), "data": raw_event}
