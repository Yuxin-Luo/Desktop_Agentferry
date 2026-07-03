from __future__ import annotations
from collections import deque
from typing import Deque, Dict, List


class History:
    def __init__(self, max_turns: int = 20):
        self.max_turns = max_turns
        self._buf: Deque[Dict] = deque(maxlen=max_turns)

    def append(self, msg: Dict) -> None:
        self._buf.append(msg)

    def get_messages(self) -> List[Dict]:
        return list(self._buf)

    def clear(self) -> None:
        self._buf.clear()
