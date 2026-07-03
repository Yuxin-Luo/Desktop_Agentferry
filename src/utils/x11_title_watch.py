from __future__ import annotations
import re
from typing import Optional, Callable

from src.pet.state_machine import PetState

_PATTERNS = [
    (re.compile(r"thinking|\bworking\b|\.\.\.|\bwait\b", re.I), PetState.CLI_THINKING),
    (re.compile(r"\bdone\b|\bsuccess\b|\bcomplete\b|✓|完成", re.I), PetState.CLI_CELEBRATE),
    (re.compile(r"\berror\b|\bexception\b|\bfailed\b|失败|错误", re.I), PetState.CLI_ERROR),
]


def title_to_state(title: str) -> Optional[PetState]:
    for pat, state in _PATTERNS:
        if pat.search(title):
            return state
    return None


class X11TitleWatcher:
    """Read xterm title and map via regex.

    `reader` is injectable for testing. Production uses python-xlib.
    """

    def __init__(self, xterm_xid: int, poll_ms: int = 2000,
                 reader: Optional[Callable[[], Optional[str]]] = None):
        self.xterm_xid = xterm_xid
        self.poll_ms = poll_ms
        self._reader = reader or self._default_reader
        self._last_state: Optional[PetState] = None

    def _default_reader(self) -> Optional[str]:
        """Use python-xlib to read _NET_WM_NAME / WM_NAME. Fail silently."""
        try:
            from Xlib import X, display
            from Xlib.error import XError
            d = display.Display()
            win = d.create_resource_object("window", self.xterm_xid)
            for atom_name in ("_NET_WM_NAME", "WM_NAME"):
                try:
                    prop = win.get_full_property(d.intern_atom(atom_name), 0)
                except (XError, AttributeError):
                    prop = None
                if prop and prop.value:
                    try:
                        return prop.value.decode("utf-8", errors="replace")
                    except AttributeError:
                        return str(prop.value)
            return None
        except Exception:
            return None

    def current_state(self) -> Optional[PetState]:
        title = self._reader()
        if title is None:
            return None
        s = title_to_state(title)
        self._last_state = s
        return s
