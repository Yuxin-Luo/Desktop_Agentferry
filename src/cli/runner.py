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

    def __init__(self, safe_zone_path: Path, base_url: str, api_key: str,
                 model: str, prompt: str = ""):
        self.cwd = str(safe_zone_path)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.prompt = prompt or ""
        self.proc: Optional[subprocess.Popen] = None
        # If prompt is given, use --print (one-shot, non-interactive).
        # If empty, fall back to REPL mode (stdin left open).
        self.mode = "print" if self.prompt.strip() else "repl"

    def _build_cmd(self) -> list[str]:
        cmd = [self.BIN, "--output-format", "stream-json",
               "--verbose", "--permission-mode", "default"]
        if self.mode == "print":
            cmd += ["--print", self.prompt]
        return cmd

    def start(self) -> None:
        env = os.environ.copy()
        env["ANTHROPIC_BASE_URL"] = self.base_url
        env["ANTHROPIC_AUTH_TOKEN"] = self.api_key
        env["ANTHROPIC_MODEL"] = self.model
        # REPL mode keeps stdin=PIPE so future input from chat can be piped;
        # print mode closes stdin so claude exits when prompt done.
        stdin = subprocess.DEVNULL if self.mode == "print" else subprocess.PIPE
        self.proc = subprocess.Popen(
            self._build_cmd(),
            cwd=self.cwd, env=env,
            stdin=stdin, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1,
        )

    def stream_events(self) -> Iterator[dict]:
        """Yield stdout events line by line; after stdout EOF, drain stderr."""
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
        # stdout closed → process either exited or moved to stderr-only mode.
        stderr_text = self.proc.stderr.read() or ""
        if stderr_text.strip():
            yield {"type": "stderr", "text": stderr_text}
        rc = self.proc.wait()
        if rc != 0:
            yield {"type": "exit", "code": rc}

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
