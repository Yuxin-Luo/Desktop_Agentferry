# 修复：声音、CC 关闭、idle 间隔可调、右键播放动作（2026-07-04）

> 用户报告 4 个问题：
> 1. 关闭 Claude Code 任务后 aemeath 无法正确回到 idle
> 2. idle 状态长时间不变，希望可以调整（15s–180s 可调）
> 3. 右键菜单需要"播放固定动作"
> 4. aemeath 完全发不出声音（无论是否开静音）

---

## 1. 🐛 Issue 1 根因：CC 关闭后卡 CLI_THINKING

### 复现
```bash
aemeath
# 右键 🔌 Claude Code 任务 → xterm 弹出
# 在 xterm 里 `Ctrl-D` 退出 claude，或直接点 xterm 窗口 X
# 期望：宠物 5 秒内回 IDLE
# 实际：宠物停在 CLI_THINKING 表情，要 60 秒超时才回 IDLE
```

### 根因（Rule 3）
`_title_poll` 的 primary 流程：
1. 用户手动关闭 xterm → xterm 进程消失 → `_NET_WM_NAME` 窗口不可读
2. `X11TitleWatcher.current_state()` → `_reader()` 抛 XError，被 `except Exception: return None` 吃掉
3. `_title_poll` → `title_to_state(None)` → 正则 `pat.search(None)` 在 `re.search(None)` 下爆 TypeError，但被外层也吃掉 → 返回 None
4. StateTrigger 收 None → 不发任何 event → state 锁在 CLI_THINKING
5. 60s 后 `EVENT.TIMEOUT_60S` 自动走 IDLE

用户体感是"卡住"。

### 修复
`_title_poll` 在 title 不可解析时**额外检查 `xterm_spawner.is_running()`**：
```python
if self.xterm_spawner and not self.xterm_spawner.is_running():
    return EVENT.CC_DONE   # 外部死亡 = 任务结束 → CELEBRATE → IDLE
```
这样 `CC_DONE` 立即触发，CLI_THINKING → CLI_CELEBRATE（5s）→ IDLE。

### 为什么不扩展到 toggle 路径
`_start_cc` 里已经有手动 kill 分支（用户右键再点一次 = 主动关闭）。
我们的补丁只覆盖**外部死亡**这条路径；不破坏现有 toggle 行为。

### 测试
- `tests/test_cc_external_close.py::test_xterm_external_close_fires_cc_done` — 注入 dead spawner + None title → 状态变 CELEBRATE
- `test_xterm_alive_no_title_match_remains_in_state` — 防误伤：xterm 活着就保持原状
- `test_no_xterm_watcher_no_spawner_returns_none` — 防御性

---

## 2. ⚙ Issue 2：idle 旋转间隔可调 + 音乐间隔可调

### 范围（用户方向 2026-07-04）
- IDLE 旋转：15s ≤ x ≤ 180s（用户明确给的下/上限）
- 音乐触发：1min ≤ x ≤ 30min
- 语音开关、音乐开关

### 设计
**新增模块** `src/pet/settings_dialog.py`：纯 QDialog builder，不依赖 Orchestrator，方便单元测试。

```python
class Sound:
    voice_enabled: bool = True
    music_enabled: bool = True
    idle_rotation_seconds: int = 15      # floor
    music_interval_minutes: int = 5
    voice_volume: int = 80
    music_volume: int = 60
```

**Live update**：Open Settings 选值后点 OK 时：
1. settings.json 写盘（持久化）
2. `idle_rotator.interval_s = new_value` 触发 QTimer 重新启动（立刻生效，不用退出进程）
3. `music_timer.interval_min = new_value` 同上
4. `sound.mute_voice(...)` / `enable_music(...)`

为此 `IdleRotator`/`MusicTimer` 暴露 `interval_s`/`interval_min` 属性 setter，setter 检查 timer.active 决定是 `setInterval` 还是 `start()` 重启。

### UI 标签（中文）
- "IDLE 动作切换间隔" ＋spinbox (15–180 s)
- "背景音乐触发间隔"＋spinbox (1–30 min)
- "开启语音" ＋checkbox
- "开启背景音乐" ＋checkbox
- 帮助文本：说明数值范围 + "立即生效，重启后保留"

### 入口
右键菜单已有"⚙ 设置"项（之前是占位 no-op），现在接通 `_open_settings_dialog`。

### 为什么不加音量调节
AskUserQuestion 选了"动作设置"那项，没勾音量。User 后面要再加。

### 测试
- `test_idle_rotator_interval_s_setter_updates_timer` — 改 interval_s 后 QTimer.interval 更新并保持 active
- `test_idle_rotator_setter_floors_to_1` — 防 0/skip 值
- `test_music_timer_interval_min_setter_updates_timer` — 同上
- `test_settings_dialog_constants_in_supported_range` — 锁定 15/180/1/30 上限

---

## 3. 🎬 Issue 3：右键菜单"播放固定动作"

### 设计
**新增 `PetWindow.play_action(name, duration_s=8)`**：
1. 把 GIF 立刻 swap 到 `gif_for_action(name)`（`animation_player. ACTION_FILES` 是 6 个映射：idle1..idle4, drag, ameath）
2. 单次 QTimer 到点调 `_revert_play_action` 恢复当前 state 的 GIF
3. 状态机**不**改 — 一会儿回 IDLE 时继续从 idle1 开始

为啥不进 SM：play_action 是视觉短态，跟 drag 一样不该膨胀 enum。duration 8s 后自动 revert 也不会出现"卡住别的状态"。

### 菜单结构（`src/pet/menu.py`）
```
💬 打开对话
📁 安全区设置
🔌 Claude Code 任务
─────────────────
🔊 静音 ☑
🎬 动作 ▸   [🅰 idle1 … 🅳 idle4  🪽 drag  🕶 ameath]
─────────────────
⚙ 设置
📋 查看日志
─────────────────
⏻ 退出
```

子菜单 key 用 `"play:<name>"` 区分（避免和已有 key 撞名），主路由 `_on_menu_action` 解前缀。

Voice 同步播放：`self.sound.play_voice_for_action(name)` 把 `VOICE_BY_ACTION` 的 wav 配对放出来（同 §4 修复后才能听到声音）。

### 测试
- `test_play_action_idle3_swaps_gif` / `ameath` / `drag` — 验证 GIF 文件名切换
- `test_play_action_revert_restores_state_gif` — 手动调 `_revert` 看是否回 IDLE 的 idle1.gif
- `test_play_action_unknown_noop` — 不存在的名字 → 不动
- `test_play_action_outside_idle_does_not_affect_state` — revert 回的是 state 的 gif（CHAT_ACTIVE → idle3），不是裸 idle1.gif

---

## 4. 🔇 Issue 4 根因：完全无声

### 复现
`aemeath` 启动后 60 秒应自动播一首音乐 + idle 每 15s 切动作时配语音 — **完全没声音**。

### 根因（Rule 3 — 单点 bug）
诊断步骤：
1. `pactl` 检查 → PulseAudio 正常
2. 直接写最小 demo `QMediaPlayer(); setAudioOutput(QAudioOutput()); setSource(local wav); play()` → **有声音** ✅
3. 走我们 `SoundManager.play_for_action("idle1")` → 调用栈：
   ```
   play_for_action → _play → _mk_player → QMediaPlayer() → p.setAudioOutput(...)
                                                          → return self._player
   ```
   **`self._player` 从未被赋值**！本地变量 `p` 在 `_mk_player` 退出时被 Python GC 掉，Qt 同时回收 C++ 对象，调用方的 `pl` 是一个**已经被 Qt delete 过的悬垂指针**。后续 `pl.stop()` / `pl.play()` 是 UB。
4. 这就是"任何路径都无声"的真正根因。**不是音频后端、不是音量、不是静音开关**。

诊断代码 `/tmp/sound_pet_repro.py` 验证：
```
play_for_action('idle1') returned: …/嗯.wav     ← 文件选择 OK
_player is None? True                          ← 但 GC 后 player 没了
```

### 修复
两行修复（`src/pet/sound_manager.py` 的 `VoicePlayer._mk_player` 与 `MusicPlayer._mk_player`）：

```python
p = QMediaPlayer()
if p is None:
    self._player = None
    return None
p.setAudioOutput(QAudioOutput())
self._player = p   # ← 关键：让 player 在 self 上活下来
```

为防御无音频后端环境（offscreen / headless / 没装 PulseAudio），加上：
```python
if pl is None:
    return  # audio backend unavailable
```

### 为什么测试要切到 player_factory 注入
`QMediaPlayer().play()` 在 `QT_QPA_PLATFORM=offscreen` 下偶尔会被 Qt FFmpeg 后端 hang 住等音频设备。生产用 `xcb` 没事。把持有/不复用 player 的测试改用 `VoicePlayer(player_factory=...)` 走 mock，根本不碰真 QtMultimedia。

### 测试
- `test_player_lifecycle.py` 4 个测试：
  - `test_voice_player_keeps_player_after_first_play` — 第一次 play 后 `vp._player is not None`（**直接测根因**）
  - `test_voice_player_reuses_same_player_each_call` — 后续 play 不重建
  - `test_music_player_keeps_player_after_first_play`
  - `test_music_player_reuses_same_player_each_call`

---

## 5. 修改列表（按文件 + 行数）

| 文件 | 变更 |
|---|---|
| `src/pet/sound_manager.py` | `_mk_player` 加 `self._player = p` 两次（VoicePlayer + MusicPlayer）；防御 `pl is None` 早返回 |
| `src/pet/idle_rotator.py` | `_interval_s` 改为私有 + `interval_s` getter/setter；setter 在 active 时 `start()` 重新计时 |
| `src/pet/music_timer.py` | 同上，`interval_min` setter |
| `src/pet/animation_player.py` | 加 `ACTION_FILES` + `gif_for_action()` |
| `src/pet/window.py` | 加 `play_action()` + `_revert_play_action()` + `_play_action_timer` 字段 |
| `src/pet/menu.py` | 加 `PLAY_ACTION_LABELS` + 🎬 动作子菜单 + 🔇 checked 状态 |
| `src/pet/settings_dialog.py`（新） | QDialog builder for 4 个 setting |
| `src/aemeath/main.py` | `_open_settings_dialog()` + `_play_action()` + `_title_poll` 加 is_running 检测 |

---

## 6. 暂未解决 / 留待

1. **音乐播放器 UI**（手动点歌 / 暂停 / 音量）— 用户今天没要求。
2. **`move.gif` 自主游走** — 留 v2。
3. **真正的全局音频后端** — 当前依赖 PulseAudio；纯 ALSA-only 环境可能没声。需要时切 PyQt6 的 QAudioDevice。
4. **测试可靠性** — `tests/pet/test_sound_manager.py` 还残留 2 个用真 QMediaPlayer 的测试。合并跑时偶尔 hang，已通过 `player_factory` 解，但 root 排障时要注意。
