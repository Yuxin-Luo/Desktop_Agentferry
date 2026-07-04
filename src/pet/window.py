from __future__ import annotations
from typing import Optional
from PyQt6.QtCore import Qt, QPoint, QTimer
from PyQt6.QtGui import QMovie
from PyQt6.QtWidgets import QLabel, QMainWindow
from .state_machine import PetState
from .animation_player import (
    gif_for_state, gif_for_idle_variant, gif_for_drag, gif_for_action,
    ACTION_FILES,
)


class PetWindow(QMainWindow):
    def __init__(self, state_changed_cb):
        super().__init__()
        self._state = PetState.IDLE
        self._state_changed_cb = state_changed_cb
        self._drag_pos: QPoint | None = None
        self._scale = 1.0
        self._pass_through = True
        # When True, the current GIF is drag.gif regardless of state.
        # Cleared on mouseRelease; drag overrides any state-driven swap.
        self._dragging_visual = False
        # Single-shot timer used by play_action() to auto-revert the
        # GIF override.  Lazily created on first play_action().
        self._play_action_timer: Optional[QTimer] = None

        self.label = QLabel(self)
        self.setCentralWidget(self.label)
        self._movie = gif_for_state(PetState.IDLE)
        self.label.setMovie(self._movie)
        self._movie.start()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if self._pass_through:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.resize(200, 200)

    # --- state + visual swappers ---
    def _swap_to_movie(self, new_movie: QMovie) -> None:
        """Stop current, swap, start new.  Apply natural-frame resize."""
        self._movie.stop()
        self._movie = new_movie
        self.label.setMovie(self._movie)
        self._movie.start()
        if self._movie.fileName() and self._movie.frameCount() > 0:
            self._movie.jumpToFrame(0)
            sz = self._movie.frameRect().size()
            if sz.isValid() and sz.width() > 0 and sz.height() > 0:
                self.label.resize(sz)
                self.resize(sz)

    def set_state(self, s: PetState):
        if s != self._state:
            self._state = s
        # Drag overlay always wins while the user is holding LMB.
        if self._dragging_visual:
            self._state_changed_cb(s)
            return
        self._swap_to_movie(gif_for_state(s))
        self._state_changed_cb(s)

    def set_idle_variant(self, idx: int) -> None:
        """IdleRotator entry point.  No-op when not actually IDLE
        (state may have changed between tick and slot)."""
        if self._state != PetState.IDLE or self._dragging_visual:
            return
        self._swap_to_movie(gif_for_idle_variant(idx))

    def set_drag_visual(self, on: bool) -> None:
        """Mouse handler entry point.  While on, every frame is drag.gif."""
        if on == self._dragging_visual:
            return
        self._dragging_visual = on
        if on:
            self._swap_to_movie(gif_for_drag())
        else:
            # Revert to whatever the current state dictates.
            self._swap_to_movie(gif_for_state(self._state))

    def play_action(self, name: str, duration_s: int = 8) -> None:
        """One-shot override: switch GIF to `name` for `duration_s`,
        then revert to the current state's GIF.

        Driven by the right-click '🎬 动作' submenu (dev-doc/12).  Does
        NOT change the underlying PetState — the revert restores
        whichever GIF set_state() would normally render for self._state.
        """
        if name not in ACTION_FILES:
            return
        self._swap_to_movie(gif_for_action(name))
        if self._play_action_timer is None:
            self._play_action_timer = QTimer()
            self._play_action_timer.setSingleShot(True)
            self._play_action_timer.timeout.connect(self._revert_play_action)
        self._play_action_timer.start(duration_s * 1000)

    def _revert_play_action(self) -> None:
        """Restore the current state's GIF after a play_action() timeout."""
        # set_state re-applies the right GIF (set_state short-circuits if
        # s == self._state, so call set_state with current; bypass via
        # _swap_to_movie + _state_changed_cb for a guaranteed replay).
        self._swap_to_movie(gif_for_state(self._state))
        self._state_changed_cb(self._state)

    def state(self) -> PetState:
        return self._state

    def set_pass_through(self, on: bool):
        self._pass_through = on
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, on)

    # --- mouse ---
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.set_pass_through(False)
            self._drag_pos = ev.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.set_drag_visual(True)

    def mouseMoveEvent(self, ev):
        if ev.buttons() & Qt.MouseButton.LeftButton and self._drag_pos:
            self.move(ev.globalPosition().toPoint() - self._drag_pos)
            # Drag visual must be on even if some other code briefly
            # re-issued set_state between press and now.
            if not self._dragging_visual:
                self.set_drag_visual(True)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
            self.set_drag_visual(False)
            # short click without drag: emit open_chat event via callback? we keep
            # the trigger for state_trigger to decide; reset pass-through:
            QTimer.singleShot(2000, lambda: self.set_pass_through(True))

    def wheelEvent(self, ev):
        delta = ev.angleDelta().y()
        factor = 1.1 if delta > 0 else 1/1.1
        self._scale = max(0.5, min(2.0, self._scale * factor))
        self.resize(int(200 * self._scale), int(200 * self._scale))

    def sizeHint(self):
        return self.size()
