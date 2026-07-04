# 修复：自动轮播 + 真正出声 + ameath 限缩 + ameath ⇄ 音乐联动 + 设置崩溃（2026-07-04）

> 用户报告 4 个问题 + 触发 1 个崩溃：
> 1. 右键切换动作 OK，但不会自动切换。
> 2. 实际依旧无声（播放后听不到）。
> 3. 没有音乐播放功能，ameath 应联动音乐。
> 4. ameath.gif 太大占半屏。
> 5. 崩溃：右键 ⚙ 设置 → `AttributeError: type object 'AppSettings' has no attribute 'Sound'`。

---

## 1. 🐛 崩溃根因（Rule 3）

**症状**：右键 ⚙ 设置 → 立即崩溃，traceback：
```
File "src/pet/settings_dialog.py", line 45
    new_sound = AppSettings.Sound(**{...})
AttributeError: type object 'AppSettings' has no attribute 'Sound'
```

**根因**：`Sound` 是 `src/config/settings.py` 里的**模块级** dataclass：
```python
@dataclass
class Sound: ...        ← 模块级

@dataclass
class AppSettings:
    sound: Sound = field(default_factory=Sound)   ← AppSettings.sound 是 Sound 实例，不是嵌套类
```

我之前在 [src/pet/settings_dialog.py:45](src/pet/settings_dialog.py) 写成了 `AppSettings.Sound(...)`，以为 Sound 是嵌套类。修复就是直接 `from config.settings import Sound` 然后 `Sound(...)`。

**为什么测试没抓到**：settings_dialog 没用 monkeypatch 工厂；之前的测试 [test_settings_dialog.py](tests/pet/test_settings_dialog.py) 只测了 `IDLE_ROT_*_S` 常量，从未真正实例化对话框。回归测试已加。

---

## 2. 🔇 Issue 2 根因：依旧无声

之前的 dev-doc/12 §4 修了 `self._player = p`。**这够吗？**

**不够**。`QMediaPlayer.setAudioOutput(QAudioOutput())` 的 `QAudioOutput()` 是**临时表达式**，没有赋给 `self`：
```python
p.setAudioOutput(QAudioOutput())   # → 临时 Qt.AudioOutput，下一行被 GC
self._player = p                   # player 活了，但 output 已死
```

`_mk_player` 退出后 Python GC 回收 `QAudioOutput()` 的 Python 包装器，PyQt6 在某些路径下会让 Qt 也释放底层 device。结果 `QMediaPlayer` 内部还有一个空的 `audioOutput` 指针，`play()` 不出错但什么都不响。

**修复**：把 `QAudioOutput` 也作为 `self._audio_output` 存：
```python
self._audio_output = QAudioOutput()   # hold Python ref
p.setAudioOutput(self._audio_output)
self._player = p
```

`VoicePlayer` 和 `MusicPlayer` 都改。

**附加防御**：
```python
self._audio_output.setMuted(False)    # 显式不清零
self._audio_output.setVolume(self.volume_pct / 100.0)
```
多加一行 `QMediaDevices.defaultAudioOutput().description()` 日志，下次再无声时一眼看出"接到哪个 sink"（HDMI / headphone / 静音设备）。

**根因类别**：跟 dev-doc/12 §4 是同一个 GC 漏 ref 的 bug，只是一开始漏的是 QMediaPlayer，这次漏的是 QAudioOutput。

**测试**：[tests/pet/test_player_lifecycle.py](tests/pet/test_player_lifecycle.py) 已有 4 个回归测试（mock factory 路径），现新增 `test_voice_player_has_no_audio_output_when_factory_injected` 防止 fallback 路径在没有 factory 时漏掉 `self._audio_output = ...`。

---

## 3. ⏯ Issue 1：手动挑选后持续轮播

### 用户原话
> 每次抓取以后就切换一个新的动作持续进行展示

### 旧实现（dev-doc/12）
- `PetWindow.play_action(name, duration_s=8)`：swap GIF + QTimer 8s 后 revert 回 state gif
- `IdleRotator` 跑 `idle1..idle4` 循环，但只跑 4 个，从不跑 drag / ameath
- 互相独立：手动选的动作 8s 就回 IDLE 主循环

### 新实现（dev-doc/13）
**IdleRotator 升级成 6-action 轮播**：
```python
ACTIONS = ["idle1", "idle2", "idle3", "idle4", "drag", "ameath"]
COUNT = 6

class IdleRotator:
    def trigger(self, name):
        """用户挑选：跳到此 action，重启 timer，carousel 继续往后跑。"""
        if name not in ACTIONS: advance by 1
        else: self._index = ACTIONS.index(name)
        self._set_variant(self._index)
        if state == IDLE:
            self._timer.start()  # 重启 countdown
```

**`PetWindow.play_action` 不再带 QTimer**：
```python
def play_action(self, name):
    if name not in ACTION_FILES: return
    self._swap_to_movie(gif_for_action(name))   # 无 QTimer，无 revert
```
轮播的 next tick 自然推进。

**main._play_action（右键入口）**：
```python
def _play_action(self, name):
    self.window.play_action(name)
    self.sound.play_voice_for_action(name)
    self.idle_rotator.trigger(name)    # 让 carousel 接着循环
    if name == "ameath" and self.sound.music.enabled:
        self.sound.play_music_now()    # Issue 3 联动
```

**效果**：右键 idle1 → idle1 显示 15s → 自动 idle2 15s → idle3 15s → ... 一直转下去。每次点都 "kick" 一下重置 timer。

---

## 4. 🎵 Issue 3：ameath ⇄ 音乐双向联动

### 用户原话
> 进入墨镜点头动作后应该自动播放任意音乐，同样的播放音乐时Ameath也应该默认采用墨镜点头动作

### 实现
两个独立但对称的绑定点，**都在 main.py**：

**a) ameath action 触发音乐**：
```python
def _play_action(self, name):
    ...
    self.idle_rotator.trigger(name)
    if name == "ameath" and self.sound.music.enabled:
        self.sound.play_music_now()
```

**b) 音乐触发显示 ameath gif**：

需要在 `MusicTimer._on_fire` 时调一个外部 callback（不破坏模块边界）。扩 [src/pet/music_timer.py](src/pet/music_timer.py)：
```python
class MusicTimer:
    def __init__(self, ..., on_ameath_cb=None):
        self._on_ameath = on_ameath_cb
    def _on_fire(self):
        ...
        self._play()
        if self._on_ameath is not None:
            self._on_ameath()
```

main.py 注入：
```python
self.music_timer = MusicTimer(..., on_ameath_cb=self._on_music_fire)

def _on_music_fire(self):
    self.window.play_action("ameath")
    _log.info("music fired: ameath gif override")
```

音效注意：
- 用户主动播放 music via 菜单时：走 `_play_action("ameath")` → 已含音乐播放逻辑
- 音乐定时器 5 分钟兜底：走 MusicTimer._on_fire → `_on_music_fire` 同时启动播放 + 切 ameath gif

---

## 5. 📐 Issue 4：ameath.gif 限缩到与其他动作一致

### 根因
[src/pet/window.py](src/pet/window.py) 的 `_swap_to_movie` resize 到 GIF **natural frame size**：
```python
sz = self._movie.frameRect().size()
self.label.resize(sz); self.resize(sz)   # ameath=1000x1000 → 5x 大
```

ameath.gif 1000×1000，其他 idle.gif 200×200，所以 ameath 显示为半屏。

### 修复
加一个 `_clamp_size` helper + `MAX_GIF_PX=240` 上限，按最大边缩到 240，等比缩：
```python
def _clamp_size(natural, cap=MAX_GIF_PX):
    if not natural.isValid() or max(sz) <= cap: return natural
    scale = cap / max(sz)
    return QSize(int(w*scale), int(h*scale))

# in _swap_to_movie:
target = _clamp_size(self._movie.frameRect().size())
self._movie.setScaledSize(target)
self.label.resize(target); self.resize(target)
self._base_size = target   # 记录，wheel 用
```

wheelEvent 之前硬编码 `200`，必须改成相对 `_base_size`：
```python
def wheelEvent(self, ev):
    self.resize(int(self._base_size.width() * self._scale),
                int(self._base_size.height() * self._scale))
```

### 测试
- `test_clamp_size_small_gif_passes_through`：200×200 不缩
- `test_clamp_size_large_gif_scaled_down`：1000×1000 → 240×240
- `test_clamp_size_horizontally_wide_gif`：1600×400 → 按比例缩
- `test_clamp_size_empty_falls_back`：0×0 → 240×240
- `test_petwindow_clamps_ameath_size`：实际 set_state(CLI_CELEBRATE) 后 `base_size() <= 240`

---

## 6. 修改列表

| 文件 | 变更 |
|---|---|
| `src/pet/settings_dialog.py` | `from config.settings import Sound`（不再是 `AppSettings.Sound`） |
| `src/pet/sound_manager.py` | `_mk_player` 同时存 `self._audio_output`；`set_volume` 用新字段；新增 `QMediaDevices` 日志 |
| `src/pet/idle_rotator.py` | `ACTIONS = [idle1..idle4, drag, ameath]`；新增 `trigger(name)` + `current_name` |
| `src/pet/music_timer.py` | 新增 `on_ameath_cb` 参数；`_on_fire` 调它 |
| `src/pet/window.py` | 加 `MAX_GIF_PX=240` + `_clamp_size`；`_swap_to_movie` 用 clamp；存 `_base_size`；wheel 用 base；`play_action` 不带 timer |
| `src/aemeath/main.py` | `_on_idle_variant_changed` 按 ACTIONS[i] 选 voice；`_on_music_fire` 是新方法；`_play_action` 调 `trigger(name)` + ameath 触发音乐 |

---

## 7. 测试

| 新增 | 文件 |
|---|---|
| `test_clamp_size_*` 5 个、`test_petwindow_clamps_ameath_size` | `tests/pet/test_play_action.py` |
| `test_carousel_six_actions`、`test_rotator_trigger_jumps_to_named_action`、`test_rotator_trigger_unknown_advances_by_one`、`test_rotator_cycles_through_six_actions` | `tests/pet/test_idle_rotator.py` |
| `test_sound_class_is_module_level_importable` | `tests/pet/test_settings_dialog.py` |
| `test_music_timer_on_ameath_callback_fires_on_play`、`test_music_timer_on_ameath_callback_none_when_omitted` | `tests/pet/test_settings_dialog.py` |
| `test_voice_player_has_no_audio_output_when_factory_injected` | `tests/pet/test_player_lifecycle.py` |

**总计 127 个测试全过**，4.36s。

---

## 8. 留给 v2

1. **音乐播放器完整 UI**（手动选曲 / 暂停 / 滑块）— 用户今天没要求。
2. **`move.gif` 自主游走** — 范围太大（屏幕边界 + 平滑 + 空闲检测），留 v2。
3. **真正的 audio backend fallback** — 现在如果 QMediaDevices.defaultAudioOutput() 返回 null，提示 warning 但还能继续工作。可以加显式 sink picker。

---

## 9. 复测指引

`aemeath` → 等 5 分钟应该听到背景音乐 + 桌宠变 ameath.gif。
右键 🎬 选 idle1：idle1 显示 → 15s → idle2 → ... 一直转。
右键 🎬 选 ameath：ameath 显示 + music 立即响起。
旋转鼠标滚轮：所有动作等比缩放（不再 ameath 单独跳大）。
