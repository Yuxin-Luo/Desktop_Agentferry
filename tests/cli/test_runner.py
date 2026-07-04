"""Tests for ClaudeCodeRunner. Rewritten per user decision (2026-07-03) to use
monkeypatch fixture cleanly — no pytest.MonkeyPatch() as constructor, no _spawn method.
"""
import json
import pytest

from cli.runner import ClaudeCodeRunner


class _FakePopen:
    """Stand-in for subprocess.Popen that emits scripted JSON lines."""

    def __init__(self, script_lines, stderr_text="", rc=0):
        self.stdout = iter(script_lines)
        self.stderr = _FakeStderr(stderr_text)
        self.returncode = rc
        # dev-doc/20 §3.3: stdin must be a writable pipe-like object for
        # REPL-mode tests that exercise runner.write().
        self.stdin = _FakeStdin()

    def poll(self):
        # None means "still running" — matches real Popen semantics so
        # runner.is_running() works correctly under test.
        return None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return self.returncode


class _FakeStdin:
    """Captures bytes written by runner.write(); supports .write + .flush."""

    def __init__(self):
        self.buf: list[str] = []

    def write(self, s: str) -> None:
        self.buf.append(s)

    def flush(self) -> None:
        pass


class _FakeStderr:
    def __init__(self, text=""):
        self._text = text

    def read(self):
        return self._text


def test_runner_parses_stream_json(monkeypatch, tmp_path):
    """Feed 3 JSON lines through the fake Popen; assert runner yields 3 parsed events."""
    script = tmp_path / "script.jsonl"
    script.write_text(
        json.dumps({"type": "thinking", "text": "..."}) + "\n"
        + json.dumps({"type": "tool_use", "name": "Read"}) + "\n"
        + json.dumps({"type": "result", "text": "ok"}) + "\n"
    )
    lines = script.read_text().splitlines()

    def fake_popen(script_lines):
        def fake(args, **kwargs):
            return _FakePopen(script_lines)
        return fake

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen(lines))
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="http://x", api_key="k", model="m")
    r.start()
    events = list(r.stream_events())
    raw_events = [e["data"] for e in events if e.get("type") == "raw"]
    assert [e["type"] for e in raw_events] == ["thinking", "tool_use", "result"]
    r.stop()


def test_runner_safe_zone_passed_via_cwd(monkeypatch, tmp_path):
    """Verify that the cwd parameter passed to subprocess.Popen equals safe_zone_path."""
    captured = {}

    def fake_popen(args, **kwargs):
        captured.update(kwargs)
        return _FakePopen([])

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m")
    r.start()
    assert captured.get("cwd") == str(tmp_path)
    r.stop()


def test_runner_with_prompt_uses_print_mode(monkeypatch, tmp_path):
    """When prompt is given, cmdline must include --print with the prompt text.
    Without --print, claude CLI starts as REPL and hangs forever (bug 2026-07-04).
    """
    captured_cmd = {}

    def fake_popen(args, **kwargs):
        captured_cmd["args"] = args
        return _FakePopen([])

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(
        safe_zone_path=tmp_path, base_url="u", api_key="k", model="m",
        prompt="重构 src/cli/runner.py",
    )
    r.start()
    assert "--print" in captured_cmd["args"]
    assert "重构 src/cli/runner.py" in captured_cmd["args"]
    r.stop()


def test_runner_empty_prompt_uses_repl_mode(monkeypatch, tmp_path):
    """When prompt is empty, cmdline must NOT include --print (REPL fallback)."""
    captured_cmd = {}

    def fake_popen(args, **kwargs):
        captured_cmd["args"] = args
        return _FakePopen([])

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    assert "--print" not in captured_cmd["args"]
    r.stop()


def test_runner_whitespace_prompt_treated_as_empty(monkeypatch, tmp_path):
    """Whitespace-only prompt must not trigger print mode (would crash --print with empty arg)."""
    captured_cmd = {}

    def fake_popen(args, **kwargs):
        captured_cmd["args"] = args
        return _FakePopen([])

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="   ")
    r.start()
    assert "--print" not in captured_cmd["args"]
    r.stop()


def test_runner_print_mode_closes_stdin(monkeypatch, tmp_path):
    """In print mode, stdin must be closed so claude exits after prompt done."""
    captured = {}

    def fake_popen(args, **kwargs):
        captured.update(kwargs)
        return _FakePopen([])

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="hi")
    r.start()
    # DEVNULL is a sentinel; assert it's NOT a PIPE (so process can exit).
    from subprocess import PIPE, DEVNULL
    assert captured.get("stdin") != PIPE
    r.stop()


def test_runner_yields_stderr_after_stdout_eof(monkeypatch, tmp_path):
    """When subprocess writes to stderr, runner should drain it as a stderr event
    so the user sees errors (e.g. rate limit, auth failure) instead of hanging.
    """
    def fake_popen(args, **kwargs):
        return _FakePopen([], stderr_text="rate limit exceeded", rc=1)

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="x")
    r.start()
    events = list(r.stream_events())
    stderr_events = [e for e in events if e.get("type") == "stderr"]
    exit_events = [e for e in events if e.get("type") == "exit"]
    assert stderr_events, "stderr content must be surfaced as an event"
    assert "rate limit" in stderr_events[0]["text"]
    assert exit_events and exit_events[0]["code"] == 1


# ---- dev-doc/20 §3.3: write() + is_running() -----------------------------

def test_runner_cmd_includes_input_format_stream_json(monkeypatch, tmp_path):
    """dev-doc/20 §3.3: REPL mode must include --input-format stream-json
    so stdin user messages are JSON-parseable on the other side."""
    captured_cmd = {}

    def fake_popen(args, **kwargs):
        captured_cmd["args"] = args
        return _FakePopen([])

    monkeypatch.setattr("cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    assert "--input-format" in captured_cmd["args"]
    idx = captured_cmd["args"].index("--input-format")
    assert captured_cmd["args"][idx + 1] == "stream-json"
    r.stop()


def test_write_sends_json_user_message(monkeypatch, tmp_path):
    """dev-doc/20 §3.3: write(text) must send a single JSON line to stdin with
    the makocode-shaped user message ({type, message: {role, content}}).
    """
    popen = _FakePopen([])
    monkeypatch.setattr("cli.runner.subprocess.Popen", lambda *a, **kw: popen)

    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    r.write("hello")

    assert len(popen.stdin.buf) == 1, "write() must emit exactly one line"
    line = popen.stdin.buf[0]
    assert line.endswith("\n"), "stdin line must be newline-terminated"
    payload = json.loads(line.rstrip("\n"))
    assert payload == {
        "type": "user",
        "message": {"role": "user", "content": "hello"},
    }
    r.stop()


def test_write_handles_chinese_text(monkeypatch, tmp_path):
    """write() must not escape non-ASCII (CJK input goes through verbatim)."""
    popen = _FakePopen([])
    monkeypatch.setattr("cli.runner.subprocess.Popen", lambda *a, **kw: popen)

    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    r.write("你好")

    line = popen.stdin.buf[0].rstrip("\n")
    payload = json.loads(line)
    assert payload["message"]["content"] == "你好"
    r.stop()


def test_write_after_stdin_closed_does_not_raise(monkeypatch, tmp_path):
    """If CC subprocess died, write() must swallow BrokenPipeError rather
    than crash the orchestrator's _cc_poll loop."""
    popen = _FakePopen([])
    # Replace stdin with one that raises BrokenPipeError on write.
    class _ClosedStdin:
        def write(self, s):
            raise BrokenPipeError("stdin closed")
        def flush(self):
            pass
    popen.stdin = _ClosedStdin()
    monkeypatch.setattr("cli.runner.subprocess.Popen", lambda *a, **kw: popen)

    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    # Must not raise.
    r.write("anything")
    r.stop()


def test_is_running_returns_true_while_proc_alive(monkeypatch, tmp_path):
    """is_running() must return True when poll() is None."""
    popen = _FakePopen([])
    monkeypatch.setattr("cli.runner.subprocess.Popen", lambda *a, **kw: popen)

    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    assert r.is_running() is True
    r.stop()


def test_is_running_returns_false_after_stop(monkeypatch, tmp_path):
    """is_running() must return False after stop() cleared self.proc."""
    popen = _FakePopen([])
    monkeypatch.setattr("cli.runner.subprocess.Popen", lambda *a, **kw: popen)

    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m", prompt="")
    r.start()
    r.stop()
    assert r.is_running() is False
