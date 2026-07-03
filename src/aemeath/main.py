"""Aemeath main entrypoint."""
from __future__ import annotations
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from pet.window import PetWindow
from pet.state_machine import PetStateMachine, PetState, EVENT
from pet.state_trigger import StateTrigger
from pet.character import Character
from pet.menu import build_pet_menu
from pet.hover_bubble import HoverBubble

from chat.history import History
from chat.runner import ChatRunner
from chat.dialog_window import ChatDialog
from llm.anthropic_client import make_client

from cli.runner import ClaudeCodeRunner
from cli.event_mapper import cc_event_to_pet_state
from cli import permission_dialog

from utils.x11_title_watch import X11TitleWatcher
from utils.errors import ERROR_FALLBACK_PHRASE
from utils.log import get_logger


_log = get_logger("aemeath.main")

# Per-state timeout map: state -> (timeout_ms, timeout_event)
_STATE_TIMEOUTS = {
    PetState.CLI_CELEBRATE: (5000, EVENT.TIMEOUT_5S),
    PetState.CLI_ERROR: (2000, EVENT.TIMEOUT_2S),
    PetState.CLI_THINKING: (60000, EVENT.TIMEOUT_60S),
    PetState.HOVER_BUBBLE: (3000, EVENT.TIMEOUT_3S),
}


class Orchestrator:
    def __init__(self, app: QApplication, show_window: bool = True):
        self.app = app
        cfg_dir = Path.home() / ".config" / "agentferry"
        self.settings_path = cfg_dir / "settings.json"
        # late import to keep side-effect-free for tests that build_app
        from config.settings import load_settings
        self.settings = load_settings(self.settings_path)

        # pet
        self.sm = PetStateMachine()
        self.window = PetWindow(state_changed_cb=self._on_state_changed)
        self.history = History()
        self.character = Character.from_markdown(self._read_character_md())
        self.dialog: Optional[ChatDialog] = None

        # cli
        self.cc_runner: Optional[ClaudeCodeRunner] = None
        self.cc_poll_timer: Optional[QTimer] = None

        # xterm title watcher (Option A): real usage requires CC started.
        # TODO: resolve xterm XID via xdotool search --pid $CC_PID after CC spawn.
        self.title_watcher: Optional[X11TitleWatcher] = None

        # trigger
        self.trigger: Optional[StateTrigger] = None

        # hover bubble
        self.bubble = HoverBubble(self.window, ["嗯哼~"])
        self.bubble.hide()

        # per-state timeout helper
        self._state_timer: Optional[QTimer] = None

        # hooks
        self._wire_menu()

        if show_window:
            self.window.show()
            self._install_hover_timer()

    def _read_character_md(self) -> str:
        p = Path(__file__).resolve().parent.parent / "CHARACTER.md"
        return p.read_text() if p.exists() else "# 桌宠人设\n## 基本\n- 名字: Aemeath\n"

    def _wire_menu(self):
        menu = build_pet_menu(on_action=self._on_menu_action)
        # Monkey-patched QWidget event handler must return None (sip void contract);
        # see _install_hover_timer for the same safeguard.
        def _on_context_menu(ev):
            menu.exec(ev.globalPos())
            return None
        self.window.contextMenuEvent = _on_context_menu

    def _on_menu_action(self, key: str):
        _log.debug(f"menu action: {key}")
        if key == "open_chat":
            self._open_chat()
        elif key == "cc_task":
            self._start_cc()
        elif key == "quit":
            self.app.quit()
        # ... other keys deferred

    def _open_chat(self):
        if self.dialog is None or not self.dialog.isVisible():
            client = make_client(self.settings.chat_api.base_url, self.settings.chat_api.api_key)
            runner = ChatRunner(client=client, character=self.character, history=self.history,
                                model=self.settings.chat_api.model)
            self.dialog = ChatDialog(runner=runner,
                                     on_event_to_pet=self._on_dialog_event,
                                     parent=None)
            self.dialog.show()

    def _on_dialog_event(self, evt: str):
        m = {
            "open_chat": EVENT.OPEN_CHAT,
            "close_chat": EVENT.CLOSE_CHAT,
            "send_msg": EVENT.SEND_MSG,
            "chat_reply": EVENT.CHAT_REPLY,
        }.get(evt)
        if m:
            self.sm.on_event(m)

    def _start_cc(self):
        zone = next((z for z in self.settings.safe_zones if z.default), None) or (
            self.settings.safe_zones[0] if self.settings.safe_zones else None
        )
        if not zone:
            _log.warning("no safe zone configured; cannot start CC")
            return
        self.cc_runner = ClaudeCodeRunner(
            safe_zone_path=Path(zone.path),
            base_url=self.settings.code_cli.base_url,
            api_key=self.settings.code_cli.api_key,
            model=self.settings.code_cli.model,
        )
        self.cc_runner.start()
        self.window.set_state(PetState.IDLE)
        self.sm.on_event(EVENT.CC_START)
        # Option A: xterm_xid=0 placeholder; future upgrade via xdotool search --pid $CC_PID
        self.title_watcher = X11TitleWatcher(xterm_xid=0)
        self.trigger = StateTrigger(
            sm=self.sm,
            primary=self._cc_poll,
            fallback=self._title_poll,
            window=self.window,
        )
        self.cc_poll_timer = QTimer()
        self.cc_poll_timer.timeout.connect(lambda: self.trigger.tick())
        self.cc_poll_timer.start(500)

    def _cc_poll(self):
        if not self.cc_runner:
            return None
        for raw in list(self.cc_runner.stream_events()) or []:
            data = raw.get("data") or {}
            # Intercept permission_ask: show modal dialog, return None if denied
            if data.get("type") == "permission_ask":
                desc = data.get("description") or data.get("text") or data.get("command") or "执行副作用操作"
                if not permission_dialog.ask(self.window, desc):
                    _log.debug("permission denied by user")
                    return None
                # User approved: fall through to normal event processing
            ev = cc_event_to_pet_state(data)
            if ev:
                return ev
        return None

    def _title_poll(self):
        if not self.title_watcher:
            return None
        s = self.title_watcher.current_state()
        return {
            PetState.CLI_THINKING: EVENT.CC_THINKING,
            PetState.CLI_CELEBRATE: EVENT.CC_DONE,
            PetState.CLI_ERROR: EVENT.CC_ERROR,
        }.get(s)

    def _install_hover_timer(self):
        t = QTimer(self.window)
        t.setSingleShot(True)
        def on_enter():
            self.bubble.show_near(self.window)
        def on_leave():
            pass
        # NOTE: monkey-patched QWidget event handlers in PyQt6 must return None —
        # sip wrapper validates the C++ `void` return type and rejects any non-None
        # Python value (including bool/int from QTimer.start overloads).
        def _on_window_enter(ev):
            if not t.isActive():
                t.start(2000)
            return None
        def _on_window_leave(ev):
            return None
        self.window.enterEvent = _on_window_enter
        self.window.leaveEvent = _on_window_leave
        t.timeout.connect(on_enter)

    # --- per-state timeout helper ---
    def _schedule_state_timeouts(self, s: PetState):
        """Schedule a single-shot QTimer to fire TIMEOUT_X if state sits too long."""
        if s not in _STATE_TIMEOUTS:
            return
        timeout_ms, timeout_evt = _STATE_TIMEOUTS[s]
        # Cancel any pending timer for the previous state
        if self._state_timer is not None and self._state_timer.isActive():
            self._state_timer.stop()
        self._state_timer = QTimer(self.window)
        self._state_timer.setSingleShot(True)
        self._state_timer.timeout.connect(lambda: self.sm.on_event(timeout_evt))
        self._state_timer.start(timeout_ms)

    def _on_state_changed(self, s: PetState):
        """Wrap window.set_state to also schedule per-state timeouts."""
        _log.debug(f"state={s}")
        self._schedule_state_timeouts(s)

    # --- test helpers ---
    def inject_fake_event(self, name: str):
        m = {"CC_START": EVENT.CC_START, "CC_DONE": EVENT.CC_DONE,
             "CC_ERROR": EVENT.CC_ERROR}.get(name)
        if m:
            self.sm.on_event(m)
            self.window.set_state(self.sm.state)


def build_app(show_window: bool = True) -> Orchestrator:
    import sys
    app = QApplication.instance() or QApplication(sys.argv if __import__("sys").argv else ["aemeath"])
    return Orchestrator(app=app, show_window=show_window)


def run() -> int:
    orch = build_app(show_window=True)
    return orch.app.exec()


if __name__ == "__main__":
    import sys
    sys.exit(run())
