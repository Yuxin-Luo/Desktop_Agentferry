"""Claude Code runner. Spawns `claude` subprocess with stream-json output.

Header comment:
Based on makocode/server.js (MIT) and Anthropic Claude Code CLI docs. Modified
for Aemeath (Linux+PyQt6) on 2026-07-03.
"""
from __future__ import annotations
import json
import os
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Optional


class CLIRunner(ABC):
    @abstractmethod
    def start(self) -> None: ...
    @abstractmethod
    def stream_events(self) -> Iterator[dict]: ...
    @abstractmethod
    def stop(self) -> None: ...


class ClaudeCodeRunner(CLIRunner):
    BIN = "claude"

    def __init__(self, safe_zone_path: Path, base_url: str, api_key: str, model: str):
        self.cwd = str(safe_zone_path)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.proc: Optional[subprocess.Popen] = None

    def start(self) -> None:
        env = os.environ.copy()
        env["ANTHROPIC_BASE_URL"] = self.base_url
        env["ANTHROPIC_AUTH_TOKEN"] = self.api_key
        env["ANTHROPIC_MODEL"] = self.model
        self.proc = subprocess.Popen(
            [self.BIN, "--output-format", "stream-json",
             "--verbose", "--permission-mode", "default"],
            cwd=self.cwd, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1,
        )

    def stream_events(self) -> Iterator[dict]:
        if not self.proc:
            return iter(())
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                yield {"type": "raw", "data": json.loads(line)}
            except json.JSONDecodeError:
                yield {"type": "stdout_text", "text": line}

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
