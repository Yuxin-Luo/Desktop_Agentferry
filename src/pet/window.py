from __future__ import annotations
from PyQt6.QtCore import Qt, QPoint, QTimer
from PyQt6.QtGui import QMovie
from PyQt6.QtWidgets import QLabel, QMainWindow
from .state_machine import PetState
from .animation_player import gif_for_state


class PetWindow(QMainWindow):
    def __init__(self, state_changed_cb):
        super().__init__()
        self._state = PetState.IDLE
        self._state_changed_cb = state_changed_cb
        self._drag_pos: QPoint | None = None
        self._scale = 1.0
        self._pass_through = True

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

    # --- state setters ---
    def set_state(self, s: PetState):
        if s == self._state:
            return
        self._state = s
        self._movie.stop()
        self._movie = gif_for_state(s)
        self.label.setMovie(self._movie)
        self._movie.start()
        # Resize label+window to the GIF's natural frame size so the pet
        # uses exactly the right box for each state's art.  If the QMovie
        # has no file bound (empty fallback), leave the current size alone.
        if self._movie.fileName() and self._movie.frameCount() > 0:
            self._movie.jumpToFrame(0)
            sz = self._movie.frameRect().size()
            if sz.isValid() and sz.width() > 0 and sz.height() > 0:
                self.label.resize(sz)
                self.resize(sz)
        self._state_changed_cb(s)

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

    def mouseMoveEvent(self, ev):
        if ev.buttons() & Qt.MouseButton.LeftButton and self._drag_pos:
            self.move(ev.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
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
