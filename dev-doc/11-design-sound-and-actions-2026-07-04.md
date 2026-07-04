# 设计：ameath 语音 + 音乐 + 动作多样性（2026-07-04）

> 目标：解决用户反馈"aemeath 没有声音且动作较为单一"。
> 把上游 sinlatansen/ameath 的 8 条语音 + 4 首背景音乐搬到我们
> 项目里，并加上 idle1~idle4 循环轮播、drag.gif 真实拖拽反馈、
> 启动后空闲自播音乐这三件小事。

---

## 1. 这次做 vs 这次不做

| 项 | 这次 | 备注 |
|---|---|---|
| 复制 12 GIFs | ❌（已在 `assets/ameath/gifs/`） | 之前 commit 已搬 |
| 复制 8 语音 .wav | ✅ | 这次新增 |
| 复制 4 音乐 .mp3 | ✅ | 这次新增 |
| MIT 协议 + `_BLZ_` 署名 | ✅ | 写进 `LICENSES/` |
| idle 4-frame 循环 | ✅ | 每 N 秒切下一个，N 在 settings.json |
| drag.gif 拖拽反馈 | ✅ | 不进 SM，保持视觉透明 |
| 启动后空闲自播音乐 | ✅ | 单首一次性，不循环 |
| `move.gif` 自主游走 | ❌ | v2（独立任务） |
| `screen3.gif` 映射 | ❌ | dev-doc/9 没指派，等第二次标 |
| 音乐播放器 UI（曲目列表） | ❌ | 用户选了"启动后自动随机一首" |

---

## 2. 设计决策（每条带理由）

### 2.1 音频库选 PyQt6 QtMultimedia 而非 numpy+sounddevice
- **上游做法**：`sounddevice.sd.OutputStream` + 自写 PCM 回调
  + numpy 数组。还得加 `soundfile` 读 mp3。
- **我们选**：`QMediaPlayer` + `QAudioOutput`（PyQt6 自带，零新增
  依赖），用 Qt 内置 FFmpeg 后端解 mp3。
- **理由**：Rule 8 要求"代码全部在 `src/`"等价地也意味着尽量不引入
  非必需第三方依赖。`pip install PyQt6` 已经包含了 `QtMultimedia`，
  `from PyQt6.QtMultimedia import QMediaPlayer` 实测可用且支持 mp3。
- **取舍**：失去对原始 PCM 的精确控制（无法在代码里"切片"或加
  滤波），但桌面宠物用例只关心"放 / 停 / 音量"，不需要控制粒度更细。

### 2.2 idle 轮播策略：固定顺序 idle1→idle2→idle3→idle4
- 用户在 AskUserQuestion 选了"4 个循环轮播（推荐）"。
- 随机选（备选 #2）的问题：连续两次随机到同一个的动作感觉很别扭。
  上游 `VoicePlayer.play_random_voice` 也是用
  `consecutive_count < 3` 这种弱防抖，不严格轮换。
- 顺序循环更确定，每 15s 一次轮换 = 4 个动作 60s 看完，节奏感
  配合 "等用户回应"的桌面宠物性格。

### 2.3 idle 轮播只在 IDLE 状态生效
- 不要在 HOVER_BUBBLE / CHAT_ACTIVE / WAITING / CLI_* 状态轮
  idle GIF —— 那些状态的语义已经被 SM 锁死。
- 用一个独立的 `IdleRotator` 持 QTimer，仅当 `current_state ==
  IDLE` 时推进 index；进入其他状态时 timer 停。

### 2.4 drag.gif 用局部 hook 而不是塞进状态机
- 拖拽是**视觉短态**（用户按住左键在动 ↔ 松开即停）。把它写进
  `PetState` 会膨胀 enum，且任何非 IDLE 状态的拖拽都得先回到 IDLE
  才有动画，让用户觉得"为什么 chat 时拖不动？"
- 正确做法：`PetWindow.mousePressEvent` 起 drag 时切到 drag.gif，
  `mouseReleaseEvent` / `mouseMoveEvent` 检测不再移动时回退。
- 这条不影响状态机的 `EVENT.TIMEOUT_*` 计时。

### 2.5 音乐"启动后空闲随机播一首"在 STATE 进入 IDLE 时设置计时
- 用一个独立 `MusicTimer`：监听 _on_state_changed(IDLE)。每次进
  IDLE 重置计时，到 `music_interval_minutes`（默认 5 min）随机
  抽一首 mp3 播一次。播完即停，不循环。
- 用户进入 dialog 或 CC 任务 → IDLE 时间被重置 → 不会在用户忙时
  突然响一段 BGM。

### 2.6 settings.json 增量字段
| key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `idle_rotation_seconds` | int | 15 | IDLE 内换 idle gif 的间隔 |
| `music_interval_minutes` | int | 5 | 进入 IDLE 后多久随机播一首 |
| `music_enabled` | bool | True | 一键关掉 BGM |
| `voice_enabled` | bool | True | 右键菜单'🔇 静音' 切这个 |
| `voice_volume` | int 0-100 | 80 | QAudioOutput.volume |

不开新配置文件，扩 `config.AppSettings` 一个嵌套 `@dataclass Sound`。

---

## 3. 模块边界

```
src/pet/sound_manager.py        ← 新建
  VoicePlayer:
    play_voice_for_action(action: str) -> None
      # 从 VOICE_BY_ACTION 随机抽一条 wav，随机避开上一条，避免重复
    stop() -> None                # 当 voice_enabled=False 或被 mute
    set_enabled(bool), set_volume(int)
  MusicPlayer:
    schedule_idle_play(minutes: int) -> None
      # 进入 IDLE 时被调，重置一次单次 QTimer
    play_random_now() -> None
      # 从 sound/music/* 随机抽一首 mp3 播一次，播完不再续
    stop() -> None
src/pet/idle_rotator.py         ← 新建
  IdleRotator(window, sm, interval_s: int):
    on_state_changed(s)  # 仅在 s == IDLE 时启动 QTimer
    tick()               # current_idle_index = (current_idle_index+1) % 4
                           # window.set_idle_variant(current_idle_index)
src/pet/window.py                ← 修改
  + set_idle_variant(i)          # IDLE 状态下的 4 frame switcher
  + set_drag_visual(on)          # drag.gif ⇄ 上一帧
  mousePress / Move / Release hook 进 set_drag_visual
src/pet/animation_player.py     ← 修改
  IDLE 改成调用 window._current_idle_variant 找文件
  或保留 GIF_PATHS[IDLE] = "idle1" 作为默认，回退安全
src/pet/state_machine.py        ← 不动
src/aemeath/main.py             ← 修改 _on_state_changed 内串联
  + 创建 SoundManager 实例并传给 window
  + 创建 IdleRotator(window, sm)
  + 创建 MusicTimer(window.sound_manager)
  + "🔇 静音" 切 voice_enabled
src/config/settings.py          ← 扩展 AppSettings 加 Sound 子 dataclass
```

---

## 4. 资源 copying 路径

- 源：`/home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry/Reference/Code/ameath/sound/{voice/*.wav,music/*.mp3}`
- 目的：`/home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry/assets/ameath/sound/{voice,music}/`
- 协议：MIT, sinlatansen 2026（`REFERENCE/Code/ameath/LICENSE` 全文复制进 `assets/ameath/LICENSES/LICENSE-MIT-ameath.txt`）
- 额外署名：`@_BLZ_`（B 站 UP 主）提供 GIF 素材 — 写在 `LICENSES/ameath-ASSETS-CREDIT.md`，跟上游 README 一致不丢。

---

## 5. 测试计划

| 测试 | 文件 | 验证 |
|---|---|---|
| `test_sound_manager_init_no_assets` | `tests/pet/test_sound_manager.py` | 给空 asset 路径，`VoicePlayer` / `MusicPlayer` 不抛 |
| `test_voice_by_action_dict_complete` | 同上 | 每个 IDLE 槽 + drag + ameath 都至少有一项 |
| `test_voice_player_no_repeat_consecutively` | 同上 | 连续 play 3 次某 action，3 次 wav 名应该不全相同 |
| `test_voice_player_mute_short_circuits` | 同上 | `set_enabled(False)` 后 play 不播（用 spy on QMediaPlayer.play） |
| `test_music_player_random_picks_one_then_stops` | 同上 | 一次 play_random_now 后 mp3 名不在 `_last` 之外重复 |
| `test_music_player_disabled_is_noop` | 同上 | `music_enabled=False` 后 schedule_idle_play 计时到也不放 |
| `test_idle_rotator_cycles_through_variants` | `tests/pet/test_idle_rotator.py` | 4 次 tick 后索引回到 0 |
| `test_idle_rotator_pauses_outside_idle` | 同上 | 离开 IDLE 时 timer 不动；回到 IDLE 重新计时 |
| `test_petwindow_drag_visual_swap` | `tests/pet/test_window.py` 新增 | mouseMoveEvent 触发后 `_movie.fileName()` == drag.gif |

---

## 6. 暂未解决 / 留待 v2

1. `move.gif` 自主游走 — 屏幕边界 + 平滑轨迹 + 空闲 60s 后触发，
   是另一个完整子任务。今天没排进。
2. `screen3.gif`（疑惑）的状态绑定 — dev-doc/9 说
   "claude 询问问题时默认动作"，但 xterm-watcher 架构（commit
   `42daabb`）下没有"claude 主动问问题"事件。可能要在
   X11TitleWatcher 加新正则，比如 `[asking]` → CLI_ASKING →
   screen3.gif。
3. Music 播放完整 UI — 用户今天选了"启动空闲自动一首"，但
   如果他想要"换一首 / 暂停 / 音量" 还得加菜单项。
