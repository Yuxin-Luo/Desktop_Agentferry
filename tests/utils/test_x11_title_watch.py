from utils.x11_title_watch import X11TitleWatcher, title_to_state, phase_from_title
from pet.state_machine import PetState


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


# ---- dev-doc/17 §2.3: phase_from_title --------------------------------------

def test_phase_from_title_error_priority():
    """error keywords must beat asking and thinking."""
    assert phase_from_title("Error: something failed") == "error"
    assert phase_from_title("traceback in module") == "error"
    assert phase_from_title("Exception occurred") == "error"
    assert phase_from_title("任务失败") == "error"
    assert phase_from_title("操作错误") == "error"
    assert phase_from_title("不行，这方案不可行") == "error"
    assert phase_from_title("FAILED compilation") == "error"
    assert phase_from_title("✗ Command exited with code 1") == "error"


def test_phase_from_title_asking_priority():
    """asking beats thinking."""
    assert phase_from_title("Do you want to proceed?") == "asking"
    assert phase_from_title("Choose an option:") == "asking"
    assert phase_from_title("Allow this operation?") == "asking"
    assert phase_from_title("Y/n:") == "asking"
    assert phase_from_title("Yes/No") == "asking"
    assert phase_from_title("请选择文件") == "asking"
    assert phase_from_title("是否继续?") == "asking"
    # Single '?' at end
    assert phase_from_title("What should I do?") == "asking"


def test_phase_from_title_thinking():
    """thinking keywords map to 'thinking'."""
    assert phase_from_title("Claude is thinking...") == "thinking"
    assert phase_from_title("[working on it]") == "thinking"
    assert phase_from_title("Running task 3 of 7...") == "thinking"
    assert phase_from_title("Reading files...") == "thinking"
    assert phase_from_title("Writing output...") == "thinking"
    # Note: "wait"/"waiting" was moved to ASKING in dev-doc/18 — the
    # user-reported scenario is "claude [waiting]" when asking the user,
    # which should drive screen3 not screen2.


def test_phase_from_title_waiting_is_asking():
    """dev-doc/18: \bwait\b / \bwaiting\b / \bawaiting\b map to asking.
    The user-reported scenario is CC's title becoming 'claude [waiting]'
    while it waits for the user to answer — that should drive screen3."""
    assert phase_from_title("claude [waiting]") == "asking"
    assert phase_from_title("claude | waiting for input") == "asking"
    assert phase_from_title("claude (awaiting user input)") == "asking"
    assert phase_from_title("Claude is waiting for your response") == "asking"
    assert phase_from_title("please wait while I prepare a question") == "asking"


def test_phase_from_title_no_match():
    """Plain terminal titles return None."""
    assert phase_from_title("user@host: ~/projects$") is None
    assert phase_from_title("aemeath — bash") is None


def test_phase_from_title_case_insensitive():
    assert phase_from_title("ERROR") == "error"
    assert phase_from_title("Thinking...") == "thinking"
    assert phase_from_title("DO YOU WANT") == "asking"


def test_watcher_current_title_returns_last_read(monkeypatch):
    """current_title() must return the most recent _reader() value."""
    w = X11TitleWatcher(xterm_xid=1, poll_ms=10)
    w._reader = lambda: "Working on task..."
    assert w.current_title() is None  # not read yet
    w.current_state()
    assert w.current_title() == "Working on task..."

