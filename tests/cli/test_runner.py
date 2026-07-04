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
        self.stdin = None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return self.returncode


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
