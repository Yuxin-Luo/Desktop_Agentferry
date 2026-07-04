"""Aemeath main entrypoint."""
from __future__ import annotations
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QTimer, Qt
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
from pet.cli_screen_rotator import CliScreenRotator

from chat.history import History
from chat.runner import ChatRunner
from chat.dialog_window import ChatDialog
from llm.anthropic_client import make_client

from cli.runner import ClaudeCodeRunner
from cli.cc_stream_reader import CCStreamReader
from cli.event_mapper import cc_event_to_pet_state, phase_for, phase_for_text
from cli.question_detector import detect_question
from cli.safe_tools import _DEFAULT_SAFE
from cli.cc_dialog import CCDialog
# dev-doc/20 §3.11: xterm-watcher mode deprecated; main path now uses
# plain pipe (ClaudeCodeRunner + CCStreamReader + CCDialog).  Imports kept
# (commented) for future re-activation if aemeath decides to delegate CC
# back to a terminal-based UI.
# from cli.xterm_spawner import XtermSpawner
from cli import permission_dialog
# dev-doc/21 simplify: ask_choice no longer invoked (multi-choice is
# fully text-driven via phase_for_text + input field).  The
# cc_question_dialog.py module is kept for future use.
# from cli.cc_question_dialog import ask_choice

# from utils.x11_title_watch import X11TitleWatcher, phase_from_title
from utils.errors import ERROR_FALLBACK_PHRASE
from utils.log import get_logger


_log = get_logger("aemeath.main")

# Per-state timeout map: state -> (timeout_ms, timeout_event)
# dev-doc/20 fix: CLI_THINKING has no timeout — it should stay in CC
# states until CC_DONE or CC_ERROR events arrive, not fall back to IDLE
# after 60s.
_STATE_TIMEOUTS = {
    PetState.CLI_CELEBRATE: (5000, EVENT.TIMEOUT_5S),
    PetState.CLI_ERROR: (2000, EVENT.TIMEOUT_2S),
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
        self.cc_stream = None  # CCStreamReader, set in _start_cc
        self.cc_dialog: Optional[CCDialog] = None
        self.cc_poll_timer: Optional[QTimer] = None

        # dev-doc/21: rolling buffer for the last ~2 KB of assistant text
        # so phase_for_text can scan across multiple content_block_delta
        # events.  Streamed CC replies often split one answer into many
        # deltas — scanning a single fragment won't catch option lists.
        self._cc_text_buffer: str = ""
        self._cc_text_buffer_max: int = 2048

        # dev-doc/20 §3.11: xterm-spawner / title-watcher fields kept
        # (commented, with deprecation note) for future re-activation.
        # self.xterm_spawner: Optional[XtermSpawner] = None
        # self.title_watcher: Optional[X11TitleWatcher] = None

        # dev-doc/20 §3.5: freeze the safe-tool whitelist at init time so
        # question_detector doesn't hit settings.cc on every event.
        self._safe_tool_set: set = _DEFAULT_SAFE | set(
            self.settings.cc.safe_tools or []
        )

        # trigger (xterm-watcher mode; dev-doc/20 §3.11 deprecated)
        # self.trigger: Optional[StateTrigger] = None

        # hover bubble
        self.bubble = HoverBubble(self.window, ["嗯哼~"])
        self.bubble.hide()

        # per-state timeout helper
        self._state_timer: Optional[QTimer] = None

        # Bug A+D / dev-doc/16 §3: music lock — when True, the carousel
        # pauses at the current action (typically ameath) and the pet
        # stays put until the lock is cleared (user click/drag, music
        # track ends, explicit stop, or 🎵 menu toggle off).
        self._music_lock_active: bool = False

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
            play_cb=self._on_music_timer_fire,
            interval_min=self.settings.sound.music_interval_minutes,
            on_ameath_cb=self._on_music_fire,
        )
        # Bug A / dev-doc/16 §3.4: natural-finish callback.
        self.sound.music.set_on_finished_cb(self._on_music_track_finished)
        # Bug C / dev-doc/16 §2 (content-driven rewrite dev-doc/17 §2.3):
        # cycle screen1..screen4 during CC runs, driven by xterm title content.
        self.cli_screen_rotator = CliScreenRotator(
            current_state_provider=lambda: self.sm.state,
            swap_cb=self._swap_cli_screen,
        )
        self._wrap_drag_with_voice()
        # Bug D / dev-doc/16 §3.6: pet click/drag must also unlock music.
        self._wrap_mouse_for_music_unlock()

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
        elif key.startswith("play_music:"):
            filename = key[len("play_music:"):]
            self._play_specific_music(filename)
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

        Behaviour (dev-doc/13 §3 + Bug A+D / dev-doc/16 §3):
        1. Window shows the picked GIF (continuous — no self-revert timer
           any more; the ActionCarousel takes over).
        2. Voice plays.
        3. Carousel is told to restart from this action so it keeps
           cycling the SAME picker list forever after the click.
        4. If the action is 'ameath', also lock the carousel and kick
           off a random music track — ameath ⇄ music linkage is now an
           atomic pair (Bug A: don't let 15s ticks cut the song off).
        """
        from pet.animation_player import ACTION_FILES
        if name not in ACTION_FILES:
            return
        self.window.play_action(name)
        self.sound.play_voice_for_action(name)
        # If we're not in IDLE, push IDLE first so the carousel ticks.
        if self.sm.state != PetState.IDLE:
            pass
        self.idle_rotator.trigger(name)
        # Issue 3 + Bug A+D: ameath action triggers music + lock.
        if name == "ameath" and self.sound.music.enabled:
            self._lock_music()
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
            self._transition(m)

    def _transition(self, evt: EVENT) -> None:
        """Sync helper: drive SM AND window through the same transition.

        Replaces bare `self.sm.on_event(evt)` at sites that don't go
        through `StateTrigger.tick()` (timer-driven timeouts, dialog
        events, CC re-toggle).  Without this, PetWindow._state and
        PetStateMachine._state can drift out of sync — the visible
        symptom is "carousel ticks voice cues but the GIF stays on
        the previous state" because PetWindow.set_idle_variant
        gates on self._state == IDLE
        (Bug B / dev-doc/16 §1).
        """
        old = self.window.state()
        new = self.sm.on_event(evt)
        _log.info(f"transition: {evt.name} -> state {old.value} -> {new.value}")
        if self.window.state() != new:
            self.window.set_state(new)

    def _start_cc(self):
        """Plain-pipe mode (dev-doc/20 §3): aemeath owns claude's
        stdin/stdout.  Spawns ClaudeCodeRunner (REPL), starts the
        background CCStreamReader, and shows a CCDialog for user I/O.

        Diff vs old xterm-watcher mode:
          - Spawns ClaudeCodeRunner (REPL via --input-format stream-json)
            instead of XtermSpawner.
          - Opens a CCDialog (in-app) instead of an xterm window.
          - Drives state from stream-json events via _cc_poll instead of
            title polling.

        Re-click while running toggles: kill the old runner + dialog and
        fire CC_DONE (consistent with xterm-watcher behaviour).
        """
        _log.info("[_start_cc] called")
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

        # Toggle: re-clicking kills the prior session.
        if self.cc_runner and self.cc_runner.is_running():
            _log.info("[_start_cc] stopping existing CC session")
            self._stop_cc()
            if self.cc_dialog is not None:
                self.cc_dialog.deleteLater()  # self-review #C
                self.cc_dialog = None
            self._transition(EVENT.CC_DONE)
            return

        # Plain pipe REPL mode (prompt="" so stdin stays open).
        self.cc_runner = ClaudeCodeRunner(
            safe_zone_path=Path(zone.path),
            base_url=self.settings.chat_api.base_url,
            api_key=self.settings.chat_api.api_key,
            model=self.settings.chat_api.model,
            prompt="",
        )
        try:
            self.cc_runner.start()
            _log.info("[_start_cc] CC runner started")
        except Exception as e:
            QMessageBox.critical(self.window, "CC 任务", f"启动失败: {e}")
            self.cc_runner = None
            return

        self.cc_stream = CCStreamReader(self.cc_runner)
        self.cc_stream.start()
        _log.info("[_start_cc] CC stream reader started")

        # User decision #13: send a short Chinese greeting as the first user
        # message so claude REPL starts immediately (otherwise stdin stays
        # blank and claude either hangs or sends a malformed prompt).
        self.cc_runner.write("你好，请简短介绍一下你能做什么，然后等我下一步指令。")
        _log.info("[_start_cc] greeting sent to CC")

        self.cc_dialog = CCDialog(
            runner=self.cc_runner,
            on_close=self._on_cc_dialog_closed,
            on_user_send=self._on_cc_user_send,
            parent=self.window,
        )
        self.cc_dialog.show()
        _log.info("[_start_cc] CC dialog shown")

        self._transition(EVENT.CC_START)
        self._schedule_cc_poll()

    def _schedule_cc_poll(self) -> None:
        """Start (or restart) the 200ms poll loop for stream-json events."""
        if self.cc_poll_timer is not None:
            self.cc_poll_timer.stop()
            self.cc_poll_timer = None
        self.cc_poll_timer = QTimer(self.window)
        self.cc_poll_timer.setInterval(200)
        self.cc_poll_timer.timeout.connect(self._cc_poll)
        self.cc_poll_timer.start()
        _log.info("[_schedule_cc_poll] poll timer started")

    def _cc_poll(self) -> None:
        """Drain queued events; dispatch to dialog / questions / phase / SM.

        Single-authority pattern (dev-doc/20 §3.9):
          1. Forward raw event to CCDialog.handle_event (text + status only)
          2. Detect structured questions → permission/choice modal
          3. Phase → cli_screen_rotator + dialog status bar
          4. State-machine transition (CC_DONE / CC_ERROR ends the run)
        """
        if not getattr(self, "cc_stream", None):
            return
        events = self.cc_stream.drain()
        for raw in events:
            outer_t = raw.get("type", "unknown")
            inner_t = ""
            data = raw.get("data") or {}
            if isinstance(data, dict):
                inner_t = data.get("type", "")
            _log.info(f"[_cc_poll] raw event: outer={outer_t}, inner={inner_t}")
            # 1. Dialog text append.
            if self.cc_dialog is not None:
                self.cc_dialog.handle_event(raw)

            # 2. Structured question (permission / multi-choice) — exclusive.
            q = detect_question(raw, self._safe_tool_set)
            if q is not None:
                _log.info(f"[_cc_poll] question detected: {q['kind']}")
                # dev-doc/21: drive the asking/asking pin so the pet
                # shows screen3 while the user decides.  Release on
                # answer via _on_cc_user_send (button+input in dialog).
                if q["kind"] == "choice":
                    self.cli_screen_rotator.notify_phase("asking")
                self._handle_question(q)
                continue

            # 3. Phase → screen + status bar.
            # Maintain rolling buffer first (text-scan needs cross-event view).
            fragment = _extract_text_for_phase(raw)
            if fragment:
                self._cc_text_buffer = (
                    self._cc_text_buffer + fragment)[-self._cc_text_buffer_max:]
                if inner_t in ("content_block_delta", "assistant", "result"):
                    _log.info(f"[_cc_poll] fragment (len={len(fragment)}, "
                              f"inner={inner_t}): {fragment!r}")
            # dev-doc/21 root cause fix: phase_for_text takes priority over
            # phase_for's generic "assistant→thinking" mapping.  CC emits
            # an `assistant` event to start thinking, then mid-event spits
            # out the actual `A./B.` option list as `content_block_delta`
            # events under the same `assistant` envelope — the inner-type
            # check returns 'thinking' for ALL of them and buries the
            # asking pattern.  Text-scan on the buffer is authoritative
            # because it sees the whole message.
            text_p = None
            if self._cc_text_buffer:
                text_p = phase_for_text(self._cc_text_buffer)
                if text_p:
                    _log.info(f"[_cc_poll] text-scan matched phase={text_p}, "
                              f"buffer tail={self._cc_text_buffer[-200:]!r}")
            # Inner-type phase as fallback.  Only kicks in when text-scan
            # didn't detect a list/error pattern.
            inner_p = phase_for(raw) if text_p is None else None
            phase = text_p or inner_p
            if phase:
                _log.info(f"[_cc_poll] phase={phase}")
                self.cli_screen_rotator.notify_phase(phase)
                if self.cc_dialog is not None:
                    self.cc_dialog.set_status_phase(phase)

            # 4. State-machine transition.
            data = raw.get("data") or {}
            evt = cc_event_to_pet_state(data)
            if evt in (EVENT.CC_DONE, EVENT.CC_ERROR):
                _log.info(f"[_cc_poll] ending event: {evt.name}")
                self._stop_cc()
                self._transition(evt)
                return
            elif evt is not None:
                # dev-doc/21: assistant / result / done — finalised a turn.
                # Clear the rolling buffer so the next turn starts fresh.
                if inner_t in ("result", "done", "assistant"):
                    self._cc_text_buffer = ""
                _log.info(f"[_cc_poll] transition event: {evt.name}")
                self._transition(evt)

    def _handle_question(self, q: dict) -> None:
        """Drive the appropriate modal for a question event.

        permission + auto_allow → write 'Y' directly (safe tool, no prompt).
        permission + manual → QMessageBox Y/N → write 'Y' or 'N'.
        choice → modal button dialog → write options_raw[idx].value.
                  If options are empty (malformed AskUserQuestion) →
                  degrade to a Y/N permission prompt.
        """
        if q["kind"] == "permission":
            if q.get("auto_allow"):
                self.cc_runner.write("Y\n")
                return
            if permission_dialog.ask(self.window, q["text"]):
                self.cc_runner.write("Y\n")
            else:
                self.cc_runner.write("N\n")
        elif q["kind"] == "choice":
            # dev-doc/21 simplify: CC's multi-choice is fully text-driven.
            # Pet switches to screen3 (asking) so the user knows CC is
            # waiting, but the actual reply happens in the input field
            # as free text (CC parses "yes" / "A" / "1" itself).
            _log.info(f"[_handle_question] choice → screen3 (asking); "
                      f"user replies via input: {q['text']}")
            return

    def _on_cc_user_send(self) -> None:
        """dev-doc/21: user clicked 发送 / pressed Enter in CCDialog.

        Release the CliScreenRotator's asking-pin so the default screen
        is allowed on the next `result` event.  Resets the error hold
        so a fast user reply shortens the screen4 lock.  Clears the
        rolling text buffer so old option/error text isn't re-scanned.
        """
        self.cli_screen_rotator.release_asking()
        self._cc_text_buffer = ""
        _log.info("[_on_cc_user_send] asking pin released; user replied")

    def _on_cc_dialog_closed(self) -> None:
        """User closed the CCDialog — kill the CC subprocess + free widget.

        self-review #C: explicit deleteLater() prevents dangling QDialog refs
        that would log "already destroyed" on the next _start_cc.
        """
        if self.cc_dialog is not None:
            self.cc_dialog.deleteLater()
            self.cc_dialog = None
        self._stop_cc()
        self._transition(EVENT.CC_DONE)

    def _stop_cc(self) -> None:
        """Tear down runner + stream + poll timer; idempotent."""
        if self.cc_poll_timer is not None:
            self.cc_poll_timer.stop()
            self.cc_poll_timer = None
        stream = getattr(self, "cc_stream", None)
        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass
            stream.wait(1000)
            self.cc_stream = None
        if self.cc_runner is not None:
            try:
                self.cc_runner.stop()
            except Exception:
                pass
            self.cc_runner = None

    def _cc_poll_xterm_legacy(self):  # pragma: no cover — xterm path deprecated
        """dev-doc/20 §3.11: xterm-watcher _cc_poll kept (renamed) for
        future re-activation.  No longer called from _start_cc."""
        # The original legacy body used `permission_dialog.ask` on
        # permission_ask events.  Kept here verbatim in case we ever flip
        # back to xterm-watcher mode.
        if not self.cc_runner or not getattr(self, "cc_stream", None):
            return None
        events = self.cc_stream.drain()
        for raw in events:
            data = raw.get("data") or {}
            if data.get("type") == "permission_ask":
                desc = (data.get("description") or data.get("text")
                        or data.get("command") or "执行副作用操作")
                if not permission_dialog.ask(self.window, desc):
                    _log.debug("permission denied by user")
                    return None
            ev = cc_event_to_pet_state(data)
            if ev:
                return ev
        return None

    # ---- dev-doc/20 §3.11: xterm-watcher legacy methods (deprecated).
    # Kept for future re-activation if aemeath decides to delegate CC back
    # to a terminal UI.  No longer called from _start_cc.
    # def _stop_cc_polling(self):
    #     """Stop the title-poll QTimer and detach the watcher.
    #
    #     Called when xterm dies OR CC reaches a terminal state
    #     (CC_DONE / CC_ERROR).  Without this, the 1-second poll loop
    #     keeps firing CC_DONE on every tick after the user has left CC
    #     mode; each emit fires window.set_state(IDLE) → carousel reset
    #     → idle1.gif + 嗯.wav replayed forever (Bug 5 / dev-doc/15).
    #     """
    #     if self.cc_poll_timer is not None:
    #         self.cc_poll_timer.stop()
    #         self.cc_poll_timer = None
    #     self.title_watcher = None

    # def _title_poll(self):
    #     if not self.title_watcher:
    #         return None
    #     # dev-doc/17 §2.3: current_state() also populates _last_title;
    #     # call it first so notify_phase sees the fresh title.
    #     s = self.title_watcher.current_state()
    #     title_text = self.title_watcher.current_title()
    #     if title_text:
    #         phase = phase_from_title(title_text)
    #         self.cli_screen_rotator.notify_phase(phase)
    #     if s is not None:
    #         evt = {
    #             PetState.CLI_THINKING: EVENT.CC_THINKING,
    #             PetState.CLI_CELEBRATE: EVENT.CC_DONE,
    #             PetState.CLI_ERROR: EVENT.CC_ERROR,
    #         }.get(s)
    #         # Terminal CC events: stop polling — Bug 5.
    #         if evt in (EVENT.CC_DONE, EVENT.CC_ERROR):
    #             self._stop_cc_polling()
    #         return evt
    #     # Title unreadable OR no regex match.  If the xterm process is
    #     # gone, the user closed it externally (e.g. xterm window's own
    #     # close button, or Ctrl-D out of claude).  Treat that as a
    #     # successful CC_DONE so the pet transitions back to IDLE rather
    #     # than sitting at CLI_THINKING for 60s.  See dev-doc/12 §1.
    #     # Bug 5 fix: stop polling here too, otherwise the CC_DONE
    #     # event keeps firing every second forever (xterm is dead,
    #     # is_running() keeps returning False, _title_poll keeps
    #     # returning CC_DONE).
    #     if self.xterm_spawner and not self.xterm_spawner.is_running():
    #         self._stop_cc_polling()
    #         return EVENT.CC_DONE
    #     return None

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
        self._state_timer.timeout.connect(lambda: self._transition(timeout_evt))
        self._state_timer.start(timeout_ms)

    def _on_state_changed(self, s: PetState):
        """Wrap window.set_state to also schedule per-state timeouts
        and notify the idle rotator + cli screen rotator + music timer."""
        _log.info(f"state changed to {s.value}")
        self._schedule_state_timeouts(s)
        self.idle_rotator.on_state_changed(s)
        self.cli_screen_rotator.on_state_changed(s)
        self.music_timer.on_state_changed(s)

    def _on_idle_variant_changed(self, idx: int) -> None:
        """ActionCarousel tick → window GIF swap + voice cue + music
        stop when leaving ameath (Bug 2 / dev-doc/14 §2).

        Music lock (Bug A / dev-doc/16 §3.3): when the lock is active,
        we ignore the swap entirely — the pet stays at the user-chosen
        action (typically ameath) until the lock is cleared by user
        click/drag, music-track end, or explicit toggle.

        idx maps onto ACTIONS list in idle_rotator.py.  set_idle_variant
        now resolves the full 6-action range (Bug 1 / dev-doc/14 §1).
        """
        from pet.idle_rotator import ACTIONS
        if not (0 <= idx < len(ACTIONS)):
            return
        name = ACTIONS[idx]
        _log.info(f"[_on_idle_variant_changed] idx={idx}, action={name}, state={self.window.state().value}")
        # Bug A / dev-doc/16 §3.3: lock wins over the timer.
        if self._music_lock_active:
            _log.info(f"[_on_idle_variant_changed] blocked: music_lock_active=True")
            return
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

    # ---- Bug A+D / dev-doc/16 §3: music lock + end-detection -----------

    def _lock_music(self) -> None:
        """Bug A / dev-doc/16 §3.2: pin the carousel at the current
        action and put ameath on screen.  Idempotent."""
        if self._music_lock_active:
            _log.info("[_lock_music] already locked, skipping")
            return
        self._music_lock_active = True
        self.idle_rotator.set_music_lock(True)
        self.window.play_action("ameath")
        _log.info("[_lock_music] music lock engaged")

    def _unlock_music(self, stop_player: bool = True) -> None:
        """Bug A / dev-doc/16 §3.5: release the lock and (optionally)
        stop the music player.  Idempotent.  Carousel will resume from
        the current index on its next tick."""
        if not self._music_lock_active:
            _log.info("[_unlock_music] not locked, skipping")
            return
        self._music_lock_active = False
        self.idle_rotator.set_music_lock(False)
        _log.info(f"[_unlock_music] music lock released, stop_player={stop_player}")
        if stop_player:
            # Disarm the finished callback BEFORE stop() so the
            # resulting StoppedState transition doesn't fire it
            # (dev-doc/16 §3.4 — user-initiated stops must NOT trigger
            # natural-track-end logic).
            self.sound.music.set_on_finished_cb(None)
            self.sound.music.stop()
        _log.info("music lock released")

    def _on_music_track_finished(self) -> None:
        """Bug A / dev-doc/16 §3.4: MusicPlayer.stateChanged →
        StoppedState after natural End-of-Media.  Release the lock so
        the carousel can resume."""
        if self._music_lock_active:
            _log.info("music track finished naturally — releasing lock")
            self._unlock_music(stop_player=False)

    def _on_music_timer_fire(self) -> None:
        """MusicTimer scheduled fire → lock + play (the on-ameath gif
        swap is still wired via `_on_music_fire` and `on_ameath_cb`).
        Bug A+D / dev-doc/16 §3.10."""
        if self.sound.music.enabled:
            self._lock_music()
            self.sound.play_music_now()

    def _play_specific_music(self, filename: str) -> None:
        """dev-doc/17 §2.2: play a specific track by filename.

        1. Find matching path in tracks_available().
        2. Lock (Bug A path — same as _on_music_timer_fire).
        3. Play via MusicPlayer.play_specific().
        """
        if not self.sound.music.enabled:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(
                self.window, "🎵 音乐",
                "请先在'⚙ 设置'里启用音乐。",
            )
            return
        tracks = self.sound.music.tracks_available()
        path = next((p for p in tracks if p.name == filename), None)
        if path is None:
            _log.warning(f"play_specific_music: no such track {filename!r}")
            return
        self._lock_music()
        self.sound.music.play_specific(path)

    def _wrap_mouse_for_music_unlock(self) -> None:
        """Bug D / dev-doc/16 §3.6: a left-click on the pet (press)
        and any drag release the music lock — explicit user intent.

        PyQt6 sip void contract: monkey-patched event handlers must
        return None (see aemeath-4-bug-batch memory)."""
        _orig_press = self.window.mousePressEvent
        def _on_press(ev):
            _orig_press(ev)
            if self._music_lock_active and ev.button() == Qt.MouseButton.LeftButton:
                self._unlock_music(stop_player=True)
            return None
        # Preserve PyQt6 sip void contract — always return None.
        self.window.mousePressEvent = _on_press

    def _swap_cli_screen(self, file_name: str) -> None:
        """CliScreenRotator swap callback (Bug C / dev-doc/16 §2):
        replace the window's current GIF with the named screen{1..4}.gif
        WITHOUT touching PetWindow._state.  The state stays
        CLI_THINKING / CLI_LONG_WAIT so the state-gated exit logic in
        PetWindow.set_idle_variant still works."""
        from pathlib import Path
        from PyQt6.QtGui import QMovie
        asset_root = Path(__file__).resolve().parents[2] / "assets" / "ameath" / "gifs"
        p = asset_root / file_name
        if not p.exists():
            _log.warning(f"cli screen asset missing: {p}")
            return
        _log.info(f"[_swap_cli_screen] -> {file_name}")
        self.window._swap_to_movie(QMovie(str(p)))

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


def _extract_text_for_phase(raw: dict) -> str:
    """Pull ALL possible text fragments from a raw CC event into one string.

    Used by `phase_for_text()` to detect error / option prompts in plain
    text output.  Walks assistant.message.content[] blocks and tool result
    payloads, concatenating any text/thinking/diff fields.

    NOTE: CC may emit `assistant` events with the full text, OR split
    it across many `content_block_delta` events.  This helper unions both:
    content_block_delta.delta.text is appended too.
    """
    data = raw.get("data") if raw.get("data") is not None else raw
    if not isinstance(data, dict):
        return ""
    parts: list[str] = []
    # Top-level `text` (rare but exists in result events).
    t = data.get("text")
    if isinstance(t, str):
        parts.append(t)
    # content_block_delta.delta.text — streaming text fragments.
    delta = data.get("delta") or {}
    if isinstance(delta, dict):
        dt = delta.get("text")
        if isinstance(dt, str):
            parts.append(dt)
        inner = delta.get("delta")  # nested delta (rare)
        if isinstance(inner, dict):
            idt = inner.get("text")
            if isinstance(idt, str):
                parts.append(idt)
    # assistant.message.content[]
    msg = data.get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        for blk in content:
            if not isinstance(blk, dict):
                continue
            for k in ("text", "thinking", "input", "content", "reasoning"):
                v = blk.get(k)
                if isinstance(v, str):
                    parts.append(v)
                elif isinstance(v, list):
                    for sub in v:
                        if isinstance(sub, dict):
                            sv = sub.get("text")
                            if isinstance(sv, str):
                                parts.append(sv)
    # tool_use_result.content (string OR list of blocks)
    r = data.get("content")
    if isinstance(r, str):
        parts.append(r)
    elif isinstance(r, list):
        for sub in r:
            if isinstance(sub, dict):
                sv = sub.get("text")
                if isinstance(sv, str):
                    parts.append(sv)
    # stdout_text / stderr fallback shapes
    for k in ("stdout_text", "stderr"):
        v = data.get(k)
        if isinstance(v, str):
            parts.append(v)
    return "\n".join(parts)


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
