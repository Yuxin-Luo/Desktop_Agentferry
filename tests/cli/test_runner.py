"""Tests for ClaudeCodeRunner. Rewritten per user decision (2026-07-03) to use
monkeypatch fixture cleanly — no pytest.MonkeyPatch() as constructor, no _spawn method.
"""
import json
import pytest

from src.cli.runner import ClaudeCodeRunner


class _FakePopen:
    """Stand-in for subprocess.Popen that emits scripted JSON lines."""

    def __init__(self, script_lines):
        self.stdout = iter(script_lines)
        self.returncode = 0
        self.stdin = None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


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

    monkeypatch.setattr("src.cli.runner.subprocess.Popen", fake_popen(lines))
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

    monkeypatch.setattr("src.cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m")
    r.start()
    assert captured.get("cwd") == str(tmp_path)
    r.stop()
