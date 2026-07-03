"""Background reader for Claude Code subprocess stdout.

The CC subprocess emits stream-json line by line.  Reading its stdout from the
Qt main thread (synchronously inside a QTimer tick) both blocks the event loop
and yields at most one line per 500ms tick — which manifests as a perceived
"freeze" then "no visible feedback" on the pet window.

This module moves the blocking read into a QThread, decodes JSON, and pushes
events to a thread-safe queue.  The main thread drains the queue every tick and
maps events to the pet state machine in the same non-blocking, batch-friendly
way the pet's trigger already expects.
"""
from __future__ import annotations
import json
from typing import Optional
from queue import Queue, Empty
from PyQt6.QtCore import QThread

from .runner import CLIRunner


class CCStreamReader(QThread):
    """Reads stdout from a CLIRunner line-by-line off the Qt main thread.

    Lifecycle:
        r = CCStreamReader(cc_runner)
        r.start()
        while r.isRunning():
            events = r.drain()         # all events queued since last drain
            handle(events)
        r.stop_and_join()
    """

    def __init__(self, runner: CLIRunner, parent=None):
        super().__init__(parent)
        self._runner = runner
        self._queue: "Queue[dict]" = Queue()
        self._stopping = False

    def run(self):
        """Loop runs in the QThread — never on the Qt main thread."""
        try:
            for ev in self._runner.stream_events():
                if self._stopping:
                    break
                self._queue.put(ev)
        except Exception:
            # Subprocess likely died; signal end by sentinel None.
            self._queue.put(None)

    def drain(self) -> list[dict]:
        """Pull every event currently in the queue.  Returned list may be empty."""
        out = []
        while True:
            try:
                ev = self._queue.get_nowait()
            except Empty:
                break
            if ev is None:
                self._stopping = True
                break
            out.append(ev)
        return out

    def stop(self):
        self._stopping = True
