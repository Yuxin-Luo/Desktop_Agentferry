"""Claude Code runner. Spawns `claude` subprocess with stream-json output.

Header comment:
Based on makocode/server.js (MIT, (c) 2026 liebaojun) and Anthropic Claude Code
CLI docs. Modified for Aemeath (Linux+PyQt6).

  Adapted from makocode/server.js (MIT, (c) 2026 liebaojun)
    Original path: Reference/Code/makocode/server.js
    Original lines: 936 (stream-json flags), 998 (stdin JSON shape)

  License of this file (aemeath):
    SPDX-License-Identifier: GPL-3.0-or-later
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
        # dev-doc/20 §3.3: --input-format stream-json 让 stdin 也走 JSON 协议，
        # 这样我们能用 makocode 同款 user message 格式回写权限答案。
        # dev-doc/21: --append-system-prompt-file 把 aemeath-CC 的输出协议
        # 约定注入 CC：选项列表格式 / 等待用户回复信号。
        cmd = [self.BIN,
               "--output-format", "stream-json",
               "--input-format", "stream-json",
               "--verbose",
               "--permission-mode", "default"]
        # Locate the protocol prompt (relative to package root).  This
        # teaches CC our text output conventions so phase_for_text() can
        # reliably detect option lists / error patterns.
        from pathlib import Path as _P
        # src/cli/runner.py → ../../assets/ameath/prompts/cc_protocol.md
        prompt_file = (_P(__file__).resolve().parents[2]
                       / "assets" / "ameath" / "prompts"
                       / "cc_protocol.md")
        if prompt_file.is_file():
            cmd += ["--append-system-prompt-file", str(prompt_file)]
        if self.mode == "print":
            cmd += ["--print", self.prompt]
        return cmd

    def is_running(self) -> bool:
        """True iff the subprocess is alive (poll() is None ⇒ still running).

        Used by Orchestrator._start_cc for toggle-on-reclick: re-clicking CC
        while a session is alive kills the prior runner and starts a fresh one
        (see dev-doc/20 §3.9).
        """
        return self.proc is not None and self.proc.poll() is None

    def write(self, text: str) -> None:
        """Send a user message via stdin in stream-json format (makocode
        pattern, server.js line 998-1003).

        Message shape (must match makocode):
            {"type": "user", "message": {"role": "user", "content": "<text>"}}

        Newline-terminated.  swallow BrokenPipeError / OSError so callers
        don't have to special-case "CC died mid-write".
        """
        if not self.proc or self.proc.stdin is None:
            return
        msg = {"type": "user",
               "message": {"role": "user", "content": text}}
        line = json.dumps(msg, ensure_ascii=False) + "\n"
        try:
            self.proc.stdin.write(line)
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError, ValueError) as e:
            # BrokenPipeError is OSError subclass — explicit branch kept for
            # log clarity (CC subprocess died between drain and write).
            import logging
            logging.getLogger("cli.runner").warning(
                "write() after stdin closed: %s", e
            )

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
