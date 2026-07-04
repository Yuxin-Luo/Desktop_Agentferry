"""Spawn an xterm running `claude` and resolve its X11 window id.

Architecture (pivot 2026-07-04):
    aemeath is a watcher, not a runner.  The user wants to interact with
    Claude Code inside an xterm in real time, while aemeath observes the
    xterm title (via _NET_WM_NAME / WM_NAME polled by X11TitleWatcher)
    and reflects the pet state.  We do NOT pipe stream-json into aemeath
    in this mode — claude's normal CLI TUI lives inside xterm, owned by
    the user's terminal.

Title convention we set inside xterm:
    user@host: ~/cwd  claude  [THINKING]
The bracketed tag is what title_to_state regexes on.  We deliberately
keep the rest of the title human-readable so the user can still see cwd.
"""
from __future__ import annotations
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional


XTERM_TITLE = "aemeath-claude"


class XtermSpawner:
    """Spawn `xterm -T <title> -e claude --continue` and return its xid.

    Lifecycle:
        s = XtermSpawner(cwd=Path("/some/safe_zone"))
        xid = s.spawn()            # returns int, raises if xterm missing
        # (xterm now runs as a child process; title polls drive state)
        s.kill()                   # when user wants to stop CC
    """

    def __init__(self, cwd: Path, title: str = XTERM_TITLE):
        self.cwd = str(cwd)
        self.title = title
        self._proc: Optional[subprocess.Popen] = None

    @staticmethod
    def _have(bin_name: str) -> bool:
        return shutil.which(bin_name) is not None

    def spawn(self) -> int:
        """Spawn xterm with claude inside. Return its X11 window id (XID).

        Raises RuntimeError if xterm/xdotool unavailable or xid not found
        within timeout.
        """
        if not self._have("xterm"):
            raise RuntimeError("xterm not found in PATH; install xterm")
        if not self._have("xdotool"):
            raise RuntimeError("xdotool not found; install xdotool")

        # -T sets WM_NAME (legacy); -title sets _NET_WM_NAME (preferred by
        # modern WMs and what `xdotool search --name` reads).  xterm XTerm(372)
        # does NOT accept `--title` (GNU double-dash long form) — only `-title`
        # single dash.  Bug 2026-07-04: --title made xterm exit with
        # "bad command line option" before mapping a window.
        cmd = [
            "xterm",
            "-T", self.title,
            "-title", self.title,
            "-e", "claude",
        ]
        env = os.environ.copy()  # ANTHROPIC_* already in env from outer shell
        self._proc = subprocess.Popen(cmd, cwd=self.cwd, env=env)

        # xterm takes ~200-500ms to map its window.  Poll xdotool up to 5s.
        xid = self._search_xid(timeout_s=5.0)
        if xid is None:
            self.kill()
            raise RuntimeError(
                "xterm spawned but xdotool could not find window with "
                f"name={self.title!r}; check $DISPLAY and that no other "
                "WM stole the title"
            )
        return xid

    def _search_xid(self, timeout_s: float) -> Optional[int]:
        """Run `xdotool search --name <title>` until a window appears or
        timeout elapses.  Returns the first XID (int) or None.
        """
        deadline = time.monotonic() + timeout_s
        last_exc: Optional[Exception] = None
        while time.monotonic() < deadline:
            try:
                out = subprocess.check_output(
                    ["xdotool", "search", "--onlyvisible", "--name", self.title],
                    text=True, timeout=1.0,
                )
                for line in out.splitlines():
                    line = line.strip()
                    if line.isdigit():
                        return int(line)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
                # xdotool exits non-zero when no match yet — keep polling.
                last_exc = e
            time.sleep(0.1)
        return None

    def kill(self):
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None

    @property
    def pid(self) -> Optional[int]:
        return self._proc.pid if self._proc else None

    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None
