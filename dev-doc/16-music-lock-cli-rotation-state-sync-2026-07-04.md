# Bug Batch 6：ameath 死循环 + CC 单图 + 音乐锁定（2026-07-04）

> 用户报告 4 个症状，前两条优先级最高：
>
> 1. **Bug A**：播放音乐（点 🕶 ameath）后会被其他动作打断（应有"等歌曲播放完毕后才允许打断"语义）。
> 2. **Bug B**：CC 退出后一直重复 ameath，**重启才好**——>打开 claude 这个动作本身造成的影响。
> 3. **Bug C**：claude 运行时只显示 `screen1.gif`，screen2-screen4 没体现。
> 4. **Bug D**：需要一个独立的"播放音乐"开关，且播放期间强制 ameath。
>
> **A 与 D 是同一个规范**：ameath ⇄ 音乐是一对原子。音乐在，则 ameath 在；用户点击 / 拖拽 / 音乐自然结束才解开。  
> **B 是一个新 bug**（不是 dev-doc/15 残留）：症状不同（一直 ameath vs 一直 idle1），根因也完全不同。  
> **C 是改进**：CLI_THINKING/LONG_WAIT 期间轮播 screen1-4。

---

## 0. 一句话答案

| Bug | 根因（30 秒版） | 修复 |
|---|---|---|
| **B** | `PetWindow._state` 跟 `PetStateMachine._state` 是两个独立字段；三处 `sm.on_event(...)` 绕过了 `StateTrigger`，没人调 `window.set_state(...)` 来同步。TIMEOUT_5S 把 SM 拉回 IDLE 但 window 还停在 CLI_CELEBRATE（= ameath.gif）；`IdleRotator._on_tick` 看 SM==IDLE 就 push `_index`，调 `_on_idle_variant_changed(N)` → `play_voice_for_action` 放音 + `set_idle_variant(N)` 早返回 → **声音切了，画面没切** | 新增 `_transition(evt)` 助手；所有绕过 `StateTrigger` 的 `sm.on_event` 都改用它 |
| **C** | `STATE_GIFS[CLI_THINKING] = "screen1.gif"` 单图，无轮转 | 新增 `CliScreenRotator`，CLI_THINKING/LONG_WAIT 时 8s 切换 screen1→2→3→4 |
| **A+D** | 现有 `_play_action("ameath")` 触发音乐 + carousel tick 离开 ameath 时 `music.stop()`（Bug 2 修复 / dev-doc/14）→ 音乐被 carousel 打断 | 引入 `_music_lock_active` 标志：音乐启动时设置、用户点击/拖拽解开、音乐自然结束解开；锁定期间 `_on_idle_variant_changed` 跳过 swap。菜单新增 "🎵 播放音乐" toggle |

---

## 1. 🐛 Bug B 根因：Window/SM 双字段失同步（dev-doc/15 没修这种）

### 关键事实

`PetWindow` 自己有一个 `self._state`（`src/pet/window.py:37`），由 `PetWindow.set_state(s)` 写。
`PetStateMachine` 也有一个 `self._state`。
**两者独立，没有任何内部 listener 自动同步**——只能靠 `StateTrigger.tick` 在每次 transition 后调 `window.set_state` 同步。

### 哪里同步了？哪里没？

| 写 SM 的地方 | 同时写 window？ | 评价 |
|---|---|---|
| `StateTrigger.tick` (state_trigger.py:34-39) | ✅ `self.window.set_state(new_state)` | OK |
| `_schedule_state_timeouts` (main.py:439) | ❌ 只有 `sm.on_event(timeout_evt)` | **Bug B 入口 1** |
| `_on_dialog_event` (main.py:284) | ❌ 只有 `sm.on_event(m)` | **Bug B 入口 2**（也会触发） |
| `_start_cc` 重启分支 (main.py:319) | ❌ 只有 `sm.on_event(EVENT.CC_DONE)` | **Bug B 入口 3**（也可以触发） |

### Bug B 时序追踪

1. 用户开 CC → `_start_cc` → `sm.on_event(CC_START)` + `window.set_state(WAITING)` → SM=WAITING、win=WAITING（OK）。
2. xterm title 推 `[thinking]` → `_title_poll` → `StateTrigger.tick(CC_THINKING)` → `sm=CLI_THINKING; win=CLI_THINKING`（OK）。
3. claude 完成 → `[done]` → `_title_poll` → `StateTrigger.tick(CC_DONE)` → `sm=CLI_CELEBRATE; win=CLI_CELEBRATE`（OK，5s 后会 TIMEOUT_5S）。
4. **5 秒后**，`_state_timer` 单次定时器 fire → `self.sm.on_event(EVENT.TIMEOUT_5S)` → SM 走 TRANSITIONS 查 `(CLI_CELEBRATE, TIMEOUT_5S)` → IDLE。`SM=IDLE`，但 **win 还停在 CLI_CELEBRATE**（没人调 `window.set_state`）。
5. `_on_state_changed(IDLE)` 被 SM 端的事件 trigger 调用吗？—— **不会**。`PetStateMachine.on_event` 不会通知 orchestrator。orchestrator 是从 `window.set_state(s)` 那边知道的状态变化（看 `PetWindow.set_state` 末尾 `self._state_changed_cb(s)`）。

所以第 4 步之后：
- `SM.state == IDLE`，`win.state() == CLI_CELEBRATE`
- `IdleRotator._on_state_changed` 没被调用（因为 `_on_state_changed` 是 window 的 cb，win 没人推 IDLE，所以 cb 不 fire）
- 1.5 秒后 `IdleRotator._on_tick` 还没动；下一次 carousel tick 15s 后 → `_state()`（返回 SM.state）== IDLE → `_index = 1` → `_set_variant(1)` → 调 `_on_idle_variant_changed(1)`：

```python
def _on_idle_variant_changed(self, idx):
    name = ACTIONS[idx]
    self.window.set_idle_variant(idx)        # ← win._state == CLI_CELEBRATE != IDLE → 早返回
    self.sound.play_voice_for_action(name)   # ← 这一行在上面之前，**已执行**，放音了
    if name != "ameath":
        self.sound.music.stop()
```

**结果**：用户听到 idle2 的"看这里.wav" → 但画面还是 ameath.gif。

15s 后下一轮 → idle3 的"嗯 嘿嘿.wav" → 还是 ameath.gif。

**用户原话**：*"小人不会随时间变化切换动作只会发出不同声音（动作切换出问题）"*——100% 命中。

### 为什么"右键能修一次"

右击任意动作 → `_on_menu_action("play:idle1")` → `_play_action("idle1")`：

```python
self.window.play_action(name)                  # ← PetWindow.play_action 不检查 state，直接 swap
self.sound.play_voice_for_action(name)
self.idle_rotator.trigger(name)                # ← 重置 carousel _index 到指定位
if name == "ameath" and self.sound.music.enabled:
    self.sound.play_music_now()
```

`PetWindow.play_action` 不像 `set_idle_variant` 那样有 `if self._state != IDLE: return` 的护栏（[pet/window.py:119-124](src/pet/window.py#L119-L124)），所以 swap 立刻发生，画面换成了 idle1.gif。这是"右键强制执行一次能修"的根因——但 win._state 仍 = CLI_CELEBRATE，所以后续 carousel tick 还是被护栏挡住，画面再次卡死。

### 为什么重启就好

`_start_cc` 重新调 `build_app`，`PetWindow._state = IDLE`（默认值），`SM.state = IDLE`——两个字段从同一个起点开始。

### 修复（[src/aemeath/main.py](src/aemeath/main.py)）

```python
def _transition(self, evt: EVENT) -> None:
    """Sync helper: drive SM AND window through the same transition.

    Replaces bare `self.sm.on_event(evt)` calls at sites that don't go
    through StateTrigger (timer-driven timeouts, dialog events, CC
    re-toggle).  Without this, PetWindow._state can drift away from
    PetStateMachine._state — the symptom is "carousel ticks voice
    cues but the GIF stays on the previous state" because
    PetWindow.set_idle_variant gates on self._state == IDLE
    (Bug B / dev-doc/16 §1).
    """
    new = self.sm.on_event(evt)
    if self.window.state() != new:
        self.window.set_state(new)
```

替换：
- `_schedule_state_timeouts` 内 `lambda: self.sm.on_event(timeout_evt)` → `lambda: self._transition(timeout_evt)`
- `_on_dialog_event` 内 `self.sm.on_event(m)` → `self._transition(m)`
- `_start_cc` 重启分支 `self.sm.on_event(EVENT.CC_DONE)` → `self._transition(EVENT.CC_DONE)`

### 测试

`tests/test_integration.py` 加 4 个回归：

```python
def test_transition_helper_drives_window_state(qapp):
    """_transition() must call PetWindow.set_state so the fields stay
    in sync — Bug B / dev-doc/16 §1."""

def test_window_state_sync_after_cc_celebrate_timeout(qapp, monkeypatch):
    """End-to-end Bug B regression:
    CC_DONE → TIMEOUT_5S via _transition → win.state() == IDLE.
    Pre-fix: win._state stayed CLI_CELEBRATE (ameath.gif forever)."""

def test_carousel_tick_updates_gif_after_timeout(qapp, monkeypatch):
    """After state transitions to IDLE via _transition, a carousel
    tick MUST swap the GIF to idle{N}.gif — the Bug B symptom."""

def test_dialog_event_transitions_sync_window(qapp, monkeypatch):
    """_on_dialog_event("close_chat") must also update win state —
    not just SM (Bug B / dev-doc/16 §1, 入口 2)."""
```

---

## 2. 🐛 Bug C 根因：CLI_THINKING 单图，无轮转

`STATE_GIFS[PetState.CLI_THINKING] = "screen1.gif"`（[src/pet/animation_player.py:27](src/pet/animation_player.py#L27)）。

`PetWindow.set_state(CLI_THINKING)` 调 `gif_for_state(CLI_THINKING)` → 固定 screen1.gif。
只要状态停在 CLI_THINKING，画面就一直 screen1.gif——直到退出到 IDLE（route 到 idle1）或者 CLI_CELEBRATE（route 到 ameath）。

### 修复

新增 `src/pet/cli_screen_rotator.py`：

```python
class CliScreenRotator:
    """Rotate screen1..screen4.gif during CLI_THINKING / CLI_LONG_WAIT.

    Why outside PetStateMachine: pure visual rotation, identical to
    how IdleRotator owns idle-action rotation.  Mirrors the existing
    IdleRotator contract (current_state_provider, swap cb, interval
    field, stop method).

    Bug C / dev-doc/16 §2.
    """
    SCREENS = ["screen1.gif", "screen2.gif", "screen3.gif", "screen4.gif"]
    DEFAULT_INTERVAL_S = 8

    def __init__(self, current_state_provider, swap_cb, interval_s=DEFAULT_INTERVAL_S):
        ...
    def on_state_changed(self, s: PetState):
        if s in (PetState.CLI_THINKING, PetState.CLI_LONG_WAIT):
            if not self._timer.isActive():
                self._index = 0
                self.swap_cb(self.SCREENS[0])     # immediate screen1 on enter
                self._timer.start()
        else:
            self._timer.stop()
    def _on_tick(self):
        self._index = (self._index + 1) % len(self.SCREENS)
        self.swap_cb(self.SCREENS[self._index])
```

`swap_cb(file_name: str)` 是 orchestrator 注入的回调：内部 `window._swap_to_movie(QMovie(...))`，**不**改 win 状态机（state 还是 CLI_THINKING，仅 GIF 换）。看 #8（已知限制）。

### Orchestrator 接线

```python
self.cli_screen_rotator = CliScreenRotator(
    current_state_provider=lambda: self.sm.state,
    swap_cb=self._swap_cli_screen,           # 见下面
    interval_s=8,
)

def _on_state_changed(self, s: PetState):
    ...
    self.idle_rotator.on_state_changed(s)
    self.cli_screen_rotator.on_state_changed(s)   # ← 新增
    self.music_timer.on_state_changed(s)

def _swap_cli_screen(self, file_name: str):
    # Bypass state machine: directly swap GIF without touching
    # PetWindow._state (which must stay CLI_THINKING so the
    # state-gated exit logic still works).
    from pathlib import Path
    p = Path(__file__).resolve().parents[2] / "assets" / "ameath" / "gifs" / file_name
    if not p.exists():
        return
    from PyQt6.QtGui import QMovie
    self.window._swap_to_movie(QMovie(str(p)))
```

### CLI_LONG_WAIT 备注

`STATE_GIFS[CLI_LONG_WAIT] = "screen2.gif"` 目前是单图。CliScreenRotator 同时接管 LONG_WAIT：
- 进 CLI_THINKING → `_index = 0` → screen1
- 转 CLI_LONG_WAIT → 不重置 _index，timer 续跑（用户能感知"已等了段时间"）
- 退出 → `_timer.stop()`

资源映射 `STATE_GIFS[CLI_LONG_WAIT] = "screen2.gif"` 仍然有用——是 CliScreenRotator 还没接管瞬态时的 fallback（首帧之前那一瞬间）。功能上不冲突。

### 测试

`tests/pet/test_cli_screen_rotator.py`：

```python
def test_on_thinking_starts_rotation(rotator, monkeypatch)
def test_tick_advances_screen(rotator, monkeypatch)
def test_left_thinking_stops_rotation(rotator, monkeypatch)
def test_long_wait_keeps_rotation(rotator, monkeypatch)
def test_screen_swap_does_not_touch_state_machine(rotator, qapp)
```

`tests/test_integration.py` 加 1 个 end-to-end：
- `sm.on_event(CC_START)` → `window.set_state(CLI_THINKING)` → 注入 fake QTimer 让 8s 经过 → 多次 `_on_tick` → 断言 PetWindow 显示的 movie 名字依次 screen1→screen2→screen3→screen4。

### 测试装置（用户建议）

用户提到"在当前安全区目录下放一个 test state 文件夹，让 claude 依次运行其中代码就可以让 ameath 执行对应动作"。**这是 manual test helper，对单元测试没必要**——但方便用户自己复测。包含在 #8（v2 候选）：

```
My Aemeath/
└── test_states/
    ├── 01_quick_task.py        # 即时完成 → CLI_THINKING → CLI_CELEBRATE
    ├── 02_long_think.md        # 故意调用思考工具 → 至少 30s CLI_THINKING
    └── 03_intentional_error.py # 抛错 → CLI_THINKING → CLI_ERROR
```

每个文件描述足够清楚的 marker，让 claude 在内部状态变化时输出 `<<< STATE:thinking >>>` / `<<< STATE:done >>>` 这样的 xterm title tag（已经被 `X11TitleWatcher` 的 regex 捕获，参考 `src/utils/x11_title_watch.py`）。

---

## 3. 🐛 Bug A + D 根因与设计：ameath ⇄ 音乐锁定

### 现状回顾（dev-doc/14）

`_play_action("ameath")` 触发音乐：
```python
if name == "ameath" and self.sound.music.enabled:
    self.sound.play_music_now()
```

15s 后 carousel `_on_tick` → idx=0 → `_on_idle_variant_changed(0)` → `name != "ameath"` → **`self.sound.music.stop()`**（Bug 2 修复 / dev-doc/14 §2）。

**这正是 Bug A**：用户期望"音乐播放期间 carousel 不打断"，但 Bug 2 修复让 carousel 永远打断音乐。

### 用户的设计意图（结合 A+D）

- ameath = 音乐正在播放的视觉指示器
- 用户主动拍一下/拖一下小宠物 → 明确示意"停"，停止音乐 + 切回正常轮播
- 音乐自然播放结束 → 自动解锁，切回正常轮播
- 菜单提供一个专门的 "🎵 播放音乐" 项，比"去 🎬 动作里挑 ameath"更显眼

### 修复设计

#### 3.1 音乐锁定状态

`Orchestrator.__init__`：
```python
self._music_lock_active: bool = False
self._on_music_track_finished_cb: Optional[Callable[[], None]] = None
```

#### 3.2 IdleRotator 加锁感知

`src/pet/idle_rotator.py`：
```python
def set_music_lock(self, on: bool) -> None:
    """When on, _on_tick is a no-op (carousel pauses at ameath).

    Bug A / dev-doc/16 §3.2: user expects music+ameath to be an atomic
    pair; carousel auto-tick must NOT swap away until the lock is
    cleared (track end, user click, or explicit stop).
    """
    self._locked = on

def _on_tick(self) -> None:
    if self._locked:
        return
    if self._state() != PetState.IDLE:
        self._timer.stop()
        return
    ...
```

`_locked` 不影响 `_set_variant`（直接 API 如 `trigger(name)`、state 进入 IDLE 触发的 idx=0 reset）。**唯一的影响是 timer-driven tick**——也就是"15 秒后自动换"那一条路径。

#### 3.3 _on_idle_variant_changed 加锁感知（手动 override 兜底）

`_set_variant` 直接被调用的情况（state-change reset 到 idx=0）也会触发 `_on_idle_variant_changed(0)`。如果此时 music lock active，我们也不应该 swap：

```python
def _on_idle_variant_changed(self, idx: int) -> None:
    from pet.idle_rotator import ACTIONS
    if not (0 <= idx < len(ACTIONS)):
        return
    name = ACTIONS[idx]
    if self._music_lock_active:
        # Lock active: ameath + music is an atomic pair.  Don't change
        # the displayed action even if someone (timer, state change,
        # manual picker) tries to push a new idx here.  Music is
        # playing — the user shouldn't see idle1 stand up mid-song.
        return
    self.window.set_idle_variant(idx)
    self.sound.play_voice_for_action(name)
    if name != "ameath":
        self.sound.music.stop()
```

**注意**：这条守卫不替代 `IdleRotator._on_tick` 守卫。前者兜底所有路径（state-change reset、外部 trigger），后者只挡 timer-driven tick。两者都设 = 任何路径 swap 都会被拦。

#### 3.4 音乐自然结束的检测

`MusicPlayer` 加 `set_on_finished_cb(cb)`：

```python
# src/pet/sound_manager.py
class MusicPlayer:
    def __init__(self, ...):
        ...
        self._on_finished_cb: Optional[Callable[[], None]] = None
        self._connected_state = False

    def set_on_finished_cb(self, cb: Optional[Callable[[], None]]) -> None:
        self._on_finished_cb = cb

    def _ensure_state_connection(self) -> None:
        if self._connected_state:
            return
        pl = self._mk_player()
        if pl is None:
            return
        # QMediaPlayer.stateChanged gives us EndOfMedia → StoppedState
        # transitions; QAudioOutput.mediaStatusChanged gives the same
        # more verbosely.  We use stateChanged (Qt 6 idiom).
        pl.stateChanged.connect(self._on_player_state_changed)
        self._connected_state = True

    def _on_player_state_changed(self, state) -> None:
        # QMediaPlayer.PlaybackState.StoppedState after playback means
        # the track ended naturally (not user-stopped).  Distinguishing:
        # if the user explicitly stopped us, we already cleared
        # _on_finished_cb usage upstream, so calling cb again is fine
        # because the callback re-checks the lock.
        from PyQt6.QtMultimedia import QMediaPlayer
        if state == QMediaPlayer.PlaybackState.StoppedState and self._on_finished_cb is not None:
            try:
                self._on_finished_cb()
            except Exception as e:
                _log.warning(f"on_finished_cb failed: {e}")
            self._on_finished_cb = None

    def play_random_now(self) -> Optional[Path]:
        if not self.enabled or not self._tracks:
            return None
        pool = [t for t in self._tracks if t != self._last_track] or self._tracks
        chosen = random.choice(pool)
        self._last_track = chosen
        self._play(chosen)
        self._ensure_state_connection()
        return chosen

    def stop(self) -> None:
        if self._player is not None:
            self._player.stop()
            # Cleared in stop() too: user-initiated stop doesn't fire
            # the finished cb.  Caller (orchestrator) is responsible
            # for clearing the lock + unsubscribing via set_on_finished_cb(None).
```

**这里一个重要细节**：用户主动 `music.stop()` 时，`QMediaPlayer.stateChanged` 也会 fire 到 StoppedState。**怎么区分自然结束 vs 用户中断？**  
办法：orchestrator 这边在 `_unlock_music()` 里设 `_on_music_track_finished_cb = None`，callback 在 fire 时检查 `if self._on_music_track_finished_cb is None: return`（for safety + 防 user-stop 后误触发）。

更简单：让 callback 是 `set_on_finished_cb` 设置的；orchestrator 在 `stop()` 之前先调 `set_on_finished_cb(None)`，再调 `music.stop()`，状态变化 fire 时 callback 已经是 None。

#### 3.5 Orchestrator 集成

```python
# aemeath/main.py, Orchestrator.__init__
from pet.sound_manager import SoundManager
...
self.sound = SoundManager()
self.sound.music.set_on_finished_cb(self._on_music_track_finished)

def _on_music_track_finished(self):
    """MusicPlayer.stateChanged → StoppedState (after natural end) → unlock."""
    _log.info("music track finished naturally")
    if self._music_lock_active:
        self._unlock_music()

def _lock_music(self):
    self._music_lock_active = True
    self.idle_rotator.set_music_lock(True)
    # Display ameath.gif so the user sees 墨镜点头.
    self.window.play_action("ameath")

def _unlock_music(self):
    self._music_lock_active = False
    self.idle_rotator.set_music_lock(False)
    # Carousel will pick up from current idx on next _on_tick.
    # No need to force a swap here — the pet is at ameath, which is
    # the user's expected end-state for the music period.
```

#### 3.6 用户点击/拖拽解锁

模拟 `_wrap_drag_with_voice` 的模式——包 `mousePressEvent`：

```python
def _wrap_mouse_for_music_unlock(self) -> None:
    """When music is locked, a left-click or drag must unlock +
    stop music.  Bug D / dev-doc/16 §3.6: pet click/drag breaks lock.
    """
    _orig_press = self.window.mousePressEvent

    def _on_press(ev):
        _orig_press(ev)
        # Return None afterwards — sip void contract.
        if self._music_lock_active and ev.button() == Qt.MouseButton.LeftButton:
            self._unlock_music_and_stop()

    # Patch the bound method.  PyQt6 sip void contract — must return None.
    self.window.mousePressEvent = lambda ev: (
        _on_press(ev) or None
    )
```

**关键**：左键拖动时 `mousePressEvent` 先 fire，再 `mouseMoveEvent` / `mouseReleaseEvent`。`mousePressEvent` 已经能区分"用户决定拖"vs"点击"，两条都会触发解锁。

#### 3.7 `_play_action("ameath")` 加锁

把现有的：
```python
if name == "ameath" and self.sound.music.enabled:
    self.sound.play_music_now()
```
改成：
```python
if name == "ameath" and self.sound.music.enabled:
    self._lock_music()                  # ← 替代表达：lock + play + show ameath
    if not self._music_active:
        self.sound.play_music_now()
```

实际上更干净：

```python
def _play_action(self, name: str):
    from pet.animation_player import ACTION_FILES
    if name not in ACTION_FILES:
        return
    self.window.play_action(name)
    self.sound.play_voice_for_action(name)
    if self.sm.state != PetState.IDLE:
        pass  # 见 dev-doc/13 §3 原注释
    self.idle_rotator.trigger(name)
    # Issue 3 + Bug A/Bug D: ameath ⇄ music linkage, with music LOCK
    if name == "ameath" and self.sound.music.enabled:
        self._lock_music()
        # Re-attach state-changed listener to a fresh player.
        self.sound.play_music_now()
```

#### 3.8 菜单加 "🎵 播放音乐"

`pet/menu.py`：

```python
ACTION_KEYS = {
    ...,
    "toggle_music": "🎵 播放音乐",
}

def build_pet_menu(on_action, settings=None) -> QMenu:
    m = QMenu()
    # 顶项：CC 任务 / 播放音乐 / 对话 / 设置（按角色排）
    ...
    music = m.addAction(ACTION_KEYS["toggle_music"])
    music.setCheckable(True)
    music.setChecked(settings.sound.music_enabled and not settings.sound.music_locked)  # see below
    music.triggered.connect(lambda _=False, k="toggle_music": on_action(k))
    m.addSeparator()
    ...
```

`on_action("toggle_music")` → `_toggle_music()` → lock + play / unlock + stop.

#### 3.9 settings.json 加 `music_locked`

为支持 menu checked 状态重启后记住，需在 `config/settings.py` 加 `music_locked: bool` 字段。

等等：用户期望的音乐开关是不是要持久化？Bug D 说"加入这个功能"——没说持久化。但大多数用户会期望点一次音乐停下，下次打开 aemeath 不会"接着播放"。**持久化 music_locked = False on unlock** 比较稳妥。

但是 `sound.play_music_now()` 是随机的——下次启动播放哪一首跟上次无关。`music_locked` 字段保存"上次退出时锁定状态"，下次可以恢复（并 start music）？这容易让人感到困惑。

更简单的策略：**不持久化 lock 状态**。菜单 checked 看的是 orchestrator 的 `self._music_lock_active`。aemeath 启动时 lock=False（除非 _start_cc 走 hover 但目前无关）。只要 aemeath 重启，lock 一定 False。

权衡：通过 `MusicTimer` 在 idle N 分钟后还是能 fire 一首音乐——前提是 lock=False。所以 aemeath 启动 5 分钟（默认）后可能突然响音乐。**如果用户想禁用自动播放，可以右键点 🔇/🎵 取消勾选**。

也就是说:
- "🎵 播放音乐" 是显式 trigger（点击立即播放）；和"5 分钟 idle 后自动播放"是两件事
- 默认 lock=False，菜单项未勾选

这样不需要持久化。每次 aemeath 启动 lock=False。

#### 3.10 `MusicTimer._on_fire` 兼容锁定

当前 `MusicTimer._on_fire` 在 SM == IDLE 时无条件 `_play()`：

```python
def _on_fire(self) -> None:
    if self._state() != PetState.IDLE:
        return
    self._play()
    if self._on_ameath is not None:
        self._on_ameath()
```

Music fire 是 idle 5 分钟后自动播放的路径。Bug A 的语义是"音乐播放就锁"，所以这里同样要 lock。Orchestrator 端：

```python
self.music_timer = MusicTimer(
    current_state_provider=lambda: self.sm.state,
    play_cb=self._on_music_timer_fire,    # ← wrap music.play_music_now
    interval_min=self.settings.sound.music_interval_minutes,
    on_ameath_cb=self._on_music_fire,     # 仍调 window.play_action("ameath")
)

def _on_music_timer_fire(self):
    self._lock_music()
    self.sound.play_music_now()
```

这样 fire 时也会 lock。

### 3.11 编排摘要

```
[用户动作]
  ├ 右键"🎵 播放音乐"        → _toggle_music → _lock_music + play_music_now
  ├ 右键"🎬 🕶 ameath"     → _play_action("ameath") → _lock_music + play_music_now
  ├ 5 分钟 idle timer fire  → MusicTimer → _lock_music + play_music_now
  └ 鼠标点击/拖动 pet        → _unlock_music + music.stop

[解锁路径]
  ├ 用户点击/拖动 pet         → music_lock_active=False, music.stop()
  ├ 音乐自然结束              → QMediaPlayer.stateChanged → StoppedState → _on_music_track_finished → unlock
  └ 用户再次点击 🎵 toggle    → 同上
```

### 测试

`tests/pet/test_idle_rotator.py` + 1 个：
```python
def test_set_music_lock_skips_tick(rotator)
def test_unlocked_tick_resumes(rotator)
```

`tests/pet/test_sound_manager.py` + 2 个：
```python
def test_music_finished_cb_fires_on_end_of_media(fake_qmediaplayer)
def test_music_stop_does_not_fire_callback(fake_qmediaplayer)
```

`tests/test_integration.py` + 4 个：
```python
def test_play_action_ameath_locks_music_and_displays_ameath(qapp, monkeypatch)
def test_music_lock_skips_carousel_swap(qapp, monkeypatch)
def test_user_click_unlocks_music_and_stops(qapp, monkeypatch)
def test_music_finished_event_unlocks(qapp, monkeypatch, fake_player)
```

---

## 4. 不在本次修复范围 / 留给 v2

| 项 | 备注 |
|---|---|
| State machine 离开 IDLE（CHAT_ACTIVE、CLI_THINKING）时也要 `music.stop()`（dev-doc/14 §7） | 之前 v2 标的；与本次锁定系统协同需要重新设计——lock 期间是否允许 chat 打断？本次选择"lock 仅记录正交 state，state 转非 IDLE 仍然按当前 `_on_state_changed` 路径"——所以音乐会在非 IDLE 状态继续放。这条 v2 解决 |
| MusicTimer 自动 fire 与 music lock 的合并冲突 | 当前两者并存。fire 时 lock 是 OK 的 |
| Bug 5 修复残留的 `tests/test_integration.py` 全量跑 hang（dev-doc/15 §6） | 仍待查；不在本次范围内 |
| ameath.gif 体积优化（dev-doc/13 §5）| UI 美观度问题 |
| `test_states/` 手动测试夹具 | 用户提议；放 `My Aemeath/test_states/` 下一个 sprint 写。CLI 跑时由 claude 内部 print `<<< STATE:thinking >>>` 等 tag，被 X11TitleWatcher 捕获 |
| 持久化 music_locked 到 settings.json | 见 §3.9 的讨论，本次不持久化 |

---

## 5. 修改列表

| 文件 | 变更 |
|---|---|
| [src/aemeath/main.py](src/aemeath/main.py) | `_transition()` helper；替换三处直接 `sm.on_event`；`_lock_music` / `_unlock_music`；`_toggle_music` 菜单 handler；`_wrap_mouse_for_music_unlock`；`CliScreenRotator` 接线；`MusicTimer.play_cb` 改 `_on_music_timer_fire` |
| [src/pet/idle_rotator.py](src/pet/idle_rotator.py) | 新增 `set_music_lock(bool)` |
| [src/pet/cli_screen_rotator.py](src/pet/cli_screen_rotator.py) | **新文件**：CliScreenRotator |
| [src/pet/sound_manager.py](src/pet/sound_manager.py) | `MusicPlayer.set_on_finished_cb` + stateChanged hook |
| [src/pet/menu.py](src/pet/menu.py) | 新增 "🎵 播放音乐" toggle entry |
| [src/pet/window.py](src/pet/window.py) | 不变（orchestrator 端 monkey-patch 完成 wrap） |
| [src/pet/state_machine.py](src/pet/state_machine.py) | 不变 |
| [tests/pet/test_cli_screen_rotator.py](tests/pet/test_cli_screen_rotator.py) | **新文件**：5 个 CliScreenRotator 单元测试 |
| [tests/pet/test_idle_rotator.py](tests/pet/test_idle_rotator.py) | +2 lock/unlock 测试 |
| [tests/pet/test_sound_manager.py](tests/pet/test_sound_manager.py) | +2 finished_cb 测试 |
| [tests/test_integration.py](tests/test_integration.py) | +4 integration 测试（B + A+D 各 2） |
| [tests/pet/test_window_drag_and_variant.py](tests/pet/test_window_drag_and_variant.py) | 不变 |

---

## 6. 测试矩阵（粗估）

| Bug | 单元 | 集成 | 改动 |
|---|---|---|---|
| B | — | 4 个 `_transition` e2e | src/aemeath/main.py |
| C | 5 个 CliScreenRotator | 1 个 e2e | 新文件 + main.py |
| A+D | 2+2 = 4 个 | 4 个 e2e | main.py + idle_rotator + sound_manager + menu |

总计 +10 测试 in existing files，+5 测试 in new file。

---

## 7. 复测指引

```
aemeath → 右键 🔌 Claude Code → xterm 弹出 → 关掉 xterm：
  之前：CLI_CELEBRATE 后 IDLE，但 win 还停在 CLI_CELEBRATE，所以一直 ameath.gif；
         每 15s 放 idle{N}.wav，但画面不动。
  现在：CLI_CELEBRATE 后 5s IDLE，carousel 正常 idle1→idle2→idle3→idle4→drag→ameath。
```

```
aemeath → 右键 🔌 Claude Code → 等 claude 完成（title [done]）：
  之前：同上面，ameath.gif 一直显示
  现在：CLI_CELEBRATE（5s ameath.gif）→ IDLE → 正常 carousel
```

```
aemeath → 右键 🎵 播放音乐：
  ameath.gif 出现 + 音乐播放；
  一直等（music lock 工作中）：
    - 期间 carousel 不会切走；
    - 音乐自然播放完：lock 解除；carousel 正常
  也可以：
    - 鼠标点击 pet：lock 解除，音乐停，carousel 立刻 normal
    - 鼠标拖动 pet：lock 解除（同上）
```

```
aemeath → 右键 🔌 Claude Code → 等 claude 跑 60+ 秒：
  之前：screen1.gif 不变
  现在：screen1.gif→screen2→screen3→screen4 每 8s 切换
```

---

## 8. 学到的事（给 dev-doc 库）

1. **PetWindow 状态与 SM 状态必须严格同步**：双字段意味着两次写入才能保持一致。任何一处"只写 SM"或"只写 window"都是 Bug B 的种子。建议未来引入"事件驱动同步"模式：让 PetStateMachine 暴露 listener，window 自动跟着同步，而不用每个 caller 手动调两边。
2. **音乐"打断 vs 等结束"是 UX 决策**，不是技术决策。上一版 Bug 2 修复（carousel 切走停音乐）用户接受。本次 Bug A 是说"这语义要改"——同一个 API，两种使用语义。要预留类似 `set_music_lock` 这样的可变性 hook。
3. **CliScreenRotator 与 IdleRotator 是同一类抽象**（期间内轮播 GIF）。遇到视觉轮的下一个需求（idle 音乐 fire 时长 — 不算）应优先考虑抽公共基类，本次为简洁不抽，理由：两个 rotator 实例字段差异较大（IdleRotator 知道 voice 配对，CliScreenRotator 不需要）；抽基类代价高于收益。
