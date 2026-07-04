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
from pet.sound_manager import SoundManager
from pet.idle_rotator import IdleRotator
from pet.music_timer import MusicTimer

from chat.history import History
from chat.runner import ChatRunner
from chat.dialog_window import ChatDialog
from llm.anthropic_client import make_client

from cli.runner import ClaudeCodeRunner
from cli.event_mapper import cc_event_to_pet_state
from cli.xterm_spawner import XtermSpawner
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
        self.xterm_spawner: Optional[XtermSpawner] = None

        # xterm title watcher (Option A): real usage requires CC started.
        # xterm_xid resolved by XtermSpawner.spawn() which polls xdotool.
        self.title_watcher: Optional[X11TitleWatcher] = None

        # trigger
        self.trigger: Optional[StateTrigger] = None

        # hover bubble
        self.bubble = HoverBubble(self.window, ["嗯哼~"])
        self.bubble.hide()

        # per-state timeout helper
        self._state_timer: Optional[QTimer] = None

        # sound + idle rotation + music (dev-doc/11)
        self.sound = SoundManager()
        self.sound.voice.set_volume(self.settings.sound.voice_volume)
        self.sound.music.set_volume(self.settings.sound.music_volume)
        self.sound.mute_voice(not self.settings.sound.voice_enabled)
        self.sound.enable_music(self.settings.sound.music_enabled)
        self.idle_rotator = IdleRotator(
            current_state_provider=lambda: self.sm.state,
            set_variant_cb=self._on_idle_variant_changed,
            interval_s=self.settings.sound.idle_rotation_seconds,
        )
        self.music_timer = MusicTimer(
            current_state_provider=lambda: self.sm.state,
            play_cb=lambda: self.sound.play_music_now(),
            interval_min=self.settings.sound.music_interval_minutes,
            on_ameath_cb=self._on_music_fire,
        )
        self._wrap_drag_with_voice()

        # hooks
        self._wire_menu()

        if show_window:
            self.window.show()
            self._install_hover_timer()

    def _read_character_md(self) -> str:
        p = Path(__file__).resolve().parent.parent / "CHARACTER.md"
        return p.read_text() if p.exists() else "# 桌宠人设\n## 基本\n- 名字: Aemeath\n"

    def _wire_menu(self):
        menu = build_pet_menu(on_action=self._on_menu_action, settings=self.settings)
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
        elif key == "safe_zone":
            self._open_safe_zone_settings()
        elif key == "toggle_mute":
            new_state = not self.settings.sound.voice_enabled
            self.settings.sound.voice_enabled = new_state
            self.sound.mute_voice(not new_state)
            from config.settings import save_settings
            save_settings(self.settings, self.settings_path)
            _log.info(f"voice muted={not new_state}")
        elif key == "settings":
            self._open_settings_dialog()
        elif key.startswith("play:"):
            self._play_action(key[len("play:"):])
        elif key == "view_log":
            self._open_log_viewer()
        elif key == "quit":
            self.app.quit()

    def _open_chat(self):
        if self.dialog is None:
            client = make_client(self.settings.chat_api.base_url, self.settings.chat_api.api_key)
            runner = ChatRunner(client=client, character=self.character, history=self.history,
                                model=self.settings.chat_api.model)
            self.dialog = ChatDialog(runner=runner,
                                     on_event_to_pet=self._on_dialog_event,
                                     parent=None)
        # Always show+raise+focus, even on re-open.  hide()/minimize() keeps
        # the QWidget alive so we never reconstruct (which would also reset
        # the streaming buffer and history mid-flight).
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def _open_safe_zone_settings(self):
        """Pop a minimal zone editor: list existing zones, allow add/remove/save.

        Saves back to ~/.config/agentferry/settings.json and re-loads into self.settings
        so subsequent Claude Code runs use the new path immediately.
        """
        from config.settings import save_settings, load_settings, SafeZone
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QListWidget, QPushButton, QInputDialog
        dlg = QDialog(self.window)
        dlg.setWindowTitle("安全区设置")
        dlg.resize(420, 300)
        lay = QVBoxLayout(dlg)
        lst = QListWidget(dlg)
        for z in self.settings.safe_zones:
            lst.addItem(f"{'[默认]' if z.default else '     '} {z.name}: {z.path}")
        lay.addWidget(lst)

        def add_zone():
            p, ok = QInputDialog.getText(dlg, "添加安全区", "绝对路径:")
            if not ok or not p.strip():
                return
            np = Path(p.strip()).expanduser()
            if not np.exists():
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(dlg, "路径不存在", f"{np} 不存在。\n请先在文件系统创建。")
                return
            name = np.name or str(np)
            default = not self.settings.safe_zones
            self.settings.safe_zones.append(SafeZone(name=name, path=str(np), default=default))
            lst.clear()
            for z in self.settings.safe_zones:
                lst.addItem(f"{'[默认]' if z.default else '     '} {z.name}: {z.path}")
            save_settings(self.settings, self.settings_path)
            _log.info(f"safe zone added: {np}")

        def del_zone():
            r = lst.currentRow()
            if r < 0 or r >= len(self.settings.safe_zones):
                return
            self.settings.safe_zones.pop(r)
            lst.clear()
            for z in self.settings.safe_zones:
                lst.addItem(f"{'[默认]' if z.default else '     '} {z.name}: {z.path}")
            save_settings(self.settings, self.settings_path)
            _log.info(f"safe zone removed (row {r})")

        btn_add = QPushButton("➕ 添加", dlg)
        btn_add.clicked.connect(add_zone)
        btn_del = QPushButton("➖ 删除选中", dlg)
        btn_del.clicked.connect(del_zone)
        from PyQt6.QtWidgets import QHBoxLayout
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        lay.addLayout(row)
        dlg.exec()

    def _open_settings_dialog(self):
        """Right-click '⚙ 设置' entry: live-tune idle rotation interval,
        music interval, voice + music enable (dev-doc/12 §2)."""
        from config.settings import save_settings
        from pet.settings_dialog import open_settings_dialog

        def _on_apply(new_sound):
            # Live update without restart.
            self.idle_rotator.interval_s = new_sound.idle_rotation_seconds
            self.music_timer.interval_min = new_sound.music_interval_minutes
            self.sound.mute_voice(not new_sound.voice_enabled)
            self.sound.enable_music(new_sound.music_enabled)
            save_settings(self.settings, self.settings_path)
            _log.info(f"settings applied: {new_sound}")

        open_settings_dialog(parent=self.window, settings=self.settings,
                             on_apply=_on_apply)

    def _play_action(self, name: str):
        """Right-click '🎬 动作' submenu entry.

        Behaviour (dev-doc/13 §3):
        1. Window shows the picked GIF (continuous — no self-revert timer
           any more; the ActionCarousel takes over).
        2. Voice plays.
        3. Carousel is told to restart from this action so it keeps
           cycling the SAME picker list forever after the click.
        4. If the action is 'ameath', also kick off a random music track
           — ameath ⇄ music linkage (Issue 3).
        """
        from pet.animation_player import ACTION_FILES
        if name not in ACTION_FILES:
            return
        self.window.play_action(name)
        self.sound.play_voice_for_action(name)
        # If we're not in IDLE, push IDLE first so the carousel ticks.
        if self.sm.state != PetState.IDLE:
            # Best effort: notify SM by routing through TIMEOUT.  We
            # don't have a direct IDLE event, but most transitions
            # settle to IDLE via their timeouts.  Simpler: just call
            # trigger() — it sets the gif + starts the timer regardless.
            pass
        self.idle_rotator.trigger(name)
        # Issue 3: ameath action triggers music.
        if name == "ameath" and self.sound.music.enabled:
            self.sound.play_music_now()
        _log.info(f"play_action: {name}")

    def _open_log_viewer(self):
        """Open chat_errors.log in a viewer (xdg-open or just log path popup)."""
        from PyQt6.QtWidgets import QMessageBox
        p = Path.home() / ".config/agentferry" / "chat_errors.log"
        if not p.exists():
            QMessageBox.information(self.window, "日志", "暂无错误日志。")
            return
        try:
            import subprocess
            subprocess.Popen(["xdg-open", str(p)])
        except Exception as e:
            QMessageBox.information(self.window, "日志路径", f"{p}\n（xdg-open 失败: {e}）")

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
        """xterm-watcher mode (pivot 2026-07-04): aemeath does NOT own
        claude's stdin/stdout.  Instead spawn an xterm with `claude` inside,
        resolve its XID via xdotool, and let X11TitleWatcher drive pet
        state from the xterm title.  The user interacts with CC directly
        inside the xterm window.

        Re-clicks while a session is alive kill the prior xterm and spawn
        a fresh one (user toggle behaviour).
        """
        from PyQt6.QtWidgets import QMessageBox

        zone = next((z for z in self.settings.safe_zones if z.default), None) or (
            self.settings.safe_zones[0] if self.settings.safe_zones else None
        )
        if not zone:
            QMessageBox.warning(
                self.window, "CC 任务",
                "未配置安全区。请先在右键菜单'📁 安全区设置'中添加。",
            )
            return
        if not Path(zone.path).exists():
            QMessageBox.warning(self.window, "CC 任务",
                                f"安全区路径不存在: {zone.path}\n请先创建。")
            return

        # Kill prior xterm if user clicks again (toggle behavior).
        if self.xterm_spawner and self.xterm_spawner.is_running():
            self.xterm_spawner.kill()
            self.xterm_spawner = None
            if self.cc_poll_timer:
                self.cc_poll_timer.stop()
                self.cc_poll_timer = None
            self.sm.on_event(EVENT.CC_DONE)
            return

        try:
            self.xterm_spawner = XtermSpawner(cwd=Path(zone.path))
            xid = self.xterm_spawner.spawn()
        except RuntimeError as e:
            QMessageBox.critical(self.window, "CC 任务", str(e))
            _log.error(f"xterm spawn failed: {e}")
            self.xterm_spawner = None
            return

        _log.info(f"xterm spawned pid={self.xterm_spawner.pid} xid={xid}")
        self.title_watcher = X11TitleWatcher(xterm_xid=xid, poll_ms=1000)
        self.trigger = StateTrigger(
            sm=self.sm,
            primary=self._title_poll,
            fallback=None,
            window=self.window,
        )
        self.cc_poll_timer = QTimer()
        self.cc_poll_timer.timeout.connect(lambda: self.trigger.tick())
        self.cc_poll_timer.start(1000)
        # Mark CC_START so state machine transitions:
        # IDLE -> WAITING (waiting for user/CC to make progress)
        # The xterm title will then push us to CLI_THINKING / CELEBRATE / ERROR.
        self.sm.on_event(EVENT.CC_START)
        self.window.set_state(self.sm.state)

    def _cc_poll(self):
        if not self.cc_runner or not getattr(self, "cc_stream", None):
            return None
        events = self.cc_stream.drain()
        for raw in events:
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

    def _stop_cc_polling(self):
        """Stop the title-poll QTimer and detach the watcher.

        Called when xterm dies OR CC reaches a terminal state
        (CC_DONE / CC_ERROR).  Without this, the 1-second poll loop
        keeps firing CC_DONE on every tick after the user has left CC
        mode; each emit fires window.set_state(IDLE) → carousel reset
        → idle1.gif + 嗯.wav replayed forever (Bug 5 / dev-doc/15).
        """
        if self.cc_poll_timer is not None:
            self.cc_poll_timer.stop()
            self.cc_poll_timer = None
        self.title_watcher = None

    def _title_poll(self):
        if not self.title_watcher:
            return None
        s = self.title_watcher.current_state()
        if s is not None:
            evt = {
                PetState.CLI_THINKING: EVENT.CC_THINKING,
                PetState.CLI_CELEBRATE: EVENT.CC_DONE,
                PetState.CLI_ERROR: EVENT.CC_ERROR,
            }.get(s)
            # Terminal CC events: stop polling — Bug 5.
            if evt in (EVENT.CC_DONE, EVENT.CC_ERROR):
                self._stop_cc_polling()
            return evt
        # Title unreadable OR no regex match.  If the xterm process is
        # gone, the user closed it externally (e.g. xterm window's own
        # close button, or Ctrl-D out of claude).  Treat that as a
        # successful CC_DONE so the pet transitions back to IDLE rather
        # than sitting at CLI_THINKING for 60s.  See dev-doc/12 §1.
        # Bug 5 fix: stop polling here too, otherwise the CC_DONE
        # event keeps firing every second forever (xterm is dead,
        # is_running() keeps returning False, _title_poll keeps
        # returning CC_DONE).
        if self.xterm_spawner and not self.xterm_spawner.is_running():
            self._stop_cc_polling()
            return EVENT.CC_DONE
        return None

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
        """Wrap window.set_state to also schedule per-state timeouts
        and notify the idle rotator + music timer."""
        _log.debug(f"state={s}")
        self._schedule_state_timeouts(s)
        self.idle_rotator.on_state_changed(s)
        self.music_timer.on_state_changed(s)

    def _on_idle_variant_changed(self, idx: int) -> None:
        """ActionCarousel tick → window GIF swap + voice cue + music
        stop when leaving ameath (Bug 2 / dev-doc/14 §2).

        idx maps onto ACTIONS list in idle_rotator.py.  set_idle_variant
        now resolves the full 6-action range (Bug 1 / dev-doc/14 §1).
        """
        from pet.idle_rotator import ACTIONS
        if not (0 <= idx < len(ACTIONS)):
            return
        name = ACTIONS[idx]
        self.window.set_idle_variant(idx)
        # Voice pairing per dev-doc/9: each action name has its own wavs.
        self.sound.play_voice_for_action(name)
        # Bug 2: ameath ⇄ music is a two-way link — when the displayed
        # action leaves ameath (carousel auto-tick OR user menu pick),
        # stop music immediately.  QMediaPlayer.stop() while not
        # playing is a safe no-op, so this is idempotent.
        if name != "ameath":
            self.sound.music.stop()

    def _on_music_fire(self) -> None:
        """MusicTimer fire → also swap the pet GIF to ameath so the user
        sees 墨镜点头 alongside the song (Issue 3 / dev-doc/13 §4)."""
        self.window.play_action("ameath")
        _log.info("music fired: ameath gif override")

    def _wrap_drag_with_voice(self) -> None:
        """Wrap PetWindow.set_drag_visual so the first time drag starts
        we play 嘿嘿.wav once per drag session (the underlying impl is
        idempotent on transitions, so this fires exactly once per
        press→release)."""
        _orig_set_drag = self.window.set_drag_visual
        def _set_drag(on: bool) -> None:
            is_start = on and not getattr(self.window, "_dragging_visual", False)
            _orig_set_drag(on)
            if is_start:
                self.sound.play_voice_for_action("drag")
        # Monkey-patched method on a QObject subclass — return None to satisfy
        # sip void contract (see aemeath-4-bug-batch memory).
        self.window.set_drag_visual = _set_drag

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
