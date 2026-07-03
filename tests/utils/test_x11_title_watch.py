from src.utils.x11_title_watch import X11TitleWatcher, title_to_state
from src.pet.state_machine import PetState


def test_title_to_state_thinking():
    assert title_to_state("Claude thinking…") == PetState.CLI_THINKING
    assert title_to_state("[working on it]") == PetState.CLI_THINKING


def test_title_to_state_done():
    assert title_to_state("Done ✓") == PetState.CLI_CELEBRATE
    assert title_to_state("Task complete") == PetState.CLI_CELEBRATE


def test_title_to_state_error():
    assert title_to_state("Error: bad token") == PetState.CLI_ERROR
    assert title_to_state("FAILED to compile") == PetState.CLI_ERROR


def test_title_to_state_no_match():
    assert title_to_state("user@host: ~/projects$") is None


def test_watcher_returns_none_without_real_x():
    w = X11TitleWatcher(xterm_xid=999999, poll_ms=10)
    # In a test environment with no X server or invalid window,
    # the implementation must not raise — just return None.
    assert w.current_state() is None


def test_watcher_uses_injected_poll(monkeypatch):
    """Demonstrate deterministic reads via a stub reader."""
    w = X11TitleWatcher(xterm_xid=1, poll_ms=10)
    w._reader = lambda: "thinking about foo"
    assert w.current_state() == PetState.CLI_THINKING
