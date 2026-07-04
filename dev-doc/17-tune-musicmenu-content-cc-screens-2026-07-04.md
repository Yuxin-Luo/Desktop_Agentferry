# dev-doc/17 — 范围放宽 + 选曲子菜单 + CC 内容驱动屏幕

**日期**: 2026-07-04
**承接**: dev-doc/16 (Bug A+B+C+D 修复) 之后
**作者**: aemeath agent
**关联 commit**: TBD

---

## 1. 背景

用户在 commit `11f5a19` 之后提了 4 个新诉求：

1. **Idle 切换间隔范围放宽**：现在 15–180s；用户想 5–1800s。
2. **音乐触发间隔范围放宽**：现在 1–30min；用户想 1–3000min。
3. **音乐菜单重新设计**：右键 `🎵 播放音乐` 当前是单一勾选按钮（dev-doc/16 §3.8 的 Bug D 修复），用户希望改成"🎬 动作"子菜单风格的**选曲子**菜单——扫描 `assets/ameath/sound/music/*.mp3`，每个 mp3 一个选项，**最多 15 首**（超出截断），点击后播放指定那首 + 触发音乐锁 + ameath.gif。
4. **CC 屏幕不要按时间切换，要按内容切换**：
   - `screen1.gif` — 入场默认（已实现）
   - `screen2.gif` — Claude thinking（任何"正在处理"的关键词，不一定是 `thinking`）
   - `screen3.gif` — Claude 询问用户（选择题 / 问答题 / 命令请求 / 权限询问）
   - `screen4.gif` — 检测到代码错误（`error`/`traceback`/`Exception` 等）**或** Claude 否定评估（"xx 不行"等类似说法）

附加约束：**尽量别误伤**其它已经修好的部分（Bug A+B+C+D、音乐锁、自然结束检测、xterm-watcher pivot 等）。

---

## 2. 设计

### 2.1 范围放宽（Task 1）

修改位置：
- `src/pet/settings_dialog.py`:
  - `IDLE_ROT_MIN_S = 15` → **5**
  - `IDLE_ROT_MAX_S = 180` → **1800**
  - `MUSIC_INT_MAX_MIN = 30` → **3000**（`MUSIC_INT_MIN_MIN = 1` 不变）
  - `help_label` 文案同步更新数值。
- `src/pet/idle_rotator.py`:
  - `interval_s.setter`: `max(1, int(v))` → `max(IDLE_ROT_MIN_S, min(IDLE_ROT_MAX_S, int(v)))`。
  - `__init__` 里的 `max(1, int(interval_s))` 同样改。
- `src/pet/music_timer.py`:
  - `interval_min.setter`: `max(1, int(v))` → `max(MUSIC_INT_MIN_MIN, min(MUSIC_INT_MAX_MIN, int(v)))`。
  - `__init__` 同样改。

**默认值不动**：`Sound.idle_rotation_seconds = 15`、`Sound.music_interval_minutes = 5` 保持原值（用户已确认）。`src/config/settings.py` 不需要改。

**理由**：settings.json 里已经存了 15/5，新装用户也得到这俩值；放宽范围不会改写老用户数据。如果以后想让默认更激进，单独提需求。

### 2.2 音乐子菜单（Task 2）

**菜单结构改动**：`src/pet/menu.py`

- 移除顶层 `toggle_music` 相关代码（`ACTION_KEYS["toggle_music"]` 也删除，但保留 `🔊 静音`）。
- `build_pet_menu()` 中**不**再添加顶层 `🎵 播放音乐` 按钮。
- 把"🎬 动作"子菜单扩成包含两节：
  - **节 1**：现有动作列表（`idle1..idle4`/`drag`/`ameath`），用 `addSection("动作")` 做视觉分隔（Qt 自动加分隔线）。
  - **节 2**：新子菜单"🎵 选曲"，由**新函数 `build_music_submenu()`** 构建：
    - 扫描 `assets/ameath/sound/music/*.mp3`（实际由 MusicPlayer 提供 `tracks_available()` 接口，菜单 builder 不直接读文件系统）。
    - **最多 15 首**，超出截断（取 sorted 的前 15）。
    - 每条 `🎵 <stem>.mp3`，触发 `on_action(f"play_music:{filename}")`。
    - 文件名带中文没关系——用 stem（去后缀）显示，避免菜单过宽。

**接口**：
- `MusicPlayer.tracks_available()` 已有（dev-doc/16 引入），返回 `List[Path]`，菜单 builder 用它。
- **新增** `MusicPlayer.play_specific(path: Path) -> Optional[Path]`：
  - 入参：目标 Path（已经在 `tracks_available()` 里的）。
  - 复用现有 `_play(p)` + `_ensure_state_connection()` + 重置 `_was_playing/_exhausted` 逻辑（与 `play_random_now()` 一致，**只**不随机挑选）。
  - 返回值：实际播放的 Path。
- 主流程 `src/aemeath/main.py`：
  - 在 `_on_menu_action` 增加分支 `key.startswith("play_music:")` → `_play_specific_music(filename)`。
  - 新方法 `_play_specific_music(filename)`：
    1. `path = self.sound.music.tracks_available()` 中找到匹配 `path.name == filename` 的项；找不到则 warn + return。
    2. `self._lock_music()`（与现有 Bug D 流程一致——上锁 + ameath.gif）。
    3. `self.sound.music.play_specific(path)`。
  - **删除** `_toggle_music()` 方法（已无入口）。
  - 现有 `_on_music_track_finished` / `_unlock_music` / `_on_music_timer_fire` / `_lock_music` 路径**不动**——`play_specific` 同样触发自然结束检测，自然解锁。

**理由**：
- 不再让"开关"和"选曲"耦合——用户已经决定要"选曲子"语义，不需要开关。
- 复用现有 `_lock_music` 链意味着 **Bug A+B+D 已修复的语义 100% 保留**（点歌 → 锁 → ameath.gif → 自然结束解锁）。
- 复用 `_on_finished_cb` 链意味着**自然结束检测无需任何改动**。

### 2.3 CC 内容驱动屏幕（Task 3）

**核心改动**：删掉 `CliScreenRotator` 的 8s 定时器，让屏幕切换由 xterm 标题**内容**触发。

**`src/utils/x11_title_watch.py`**：
- 新增 `phase_from_title(title: str) -> Optional[str]`：
  - 优先级（**先匹配的最强**）：`error` > `asking` > `thinking` > `None`
  - error 关键词：`\berror\b`、`traceback`、`Exception`、`失败`、`错误`、`不行`、`failed`、`✗` 等
  - asking 关键词：`\?`（结尾问号）、`\bChoose\b`、`\bAllow\?\b`、`\bDo you want\b`、`\bY/n\b`、`\bYes/No\b`、`请选择`、`是否` 等
  - thinking 关键词：`\bthinking\b`、`\bworking\b`、`\bRunning\b`、`\bReading\b`、`\bWriting\b`、`\.\.\.`（三个点）、`wait` 等
  - 都用 `re.I`（ignore case）。
  - 函数返回 `Optional[str]`，可能值：`"thinking"` / `"asking"` / `"error"` / `None`。
- 现有 `title_to_state()` 不动（与 `phase_from_title` 并存，互不依赖）。

**`src/pet/cli_screen_rotator.py`**：
- **删** `_timer` / `QTimer` / `_on_tick` / `interval_s` / `DEFAULT_INTERVAL_S` —— 不再定时。
- 类名 `CliScreenRotator` 保留（少改动），但语义改为"按 phase 切换屏幕"。
- 构造函数签名变化：
  ```python
  def __init__(self,
               current_state_provider: Callable[[], PetState],
               swap_cb: Callable[[str], None],
               screen_for_phase: Optional[Dict[str, str]] = None) -> None:
  ```
- 新字段 `_phase_to_screen = {"default": "screen1.gif", "thinking": "screen2.gif", "asking": "screen3.gif", "error": "screen4.gif"}`（可在构造时覆盖，便于测试）。
- 新方法 `notify_phase(phase: Optional[str]) -> None`：
  - 计算 `_phase_to_screen.get(phase or "default", "screen1.gif")`。
  - 若计算出的文件名 ≠ `self._current_screen`，调 `swap_cb(new_file)`。
- `on_state_changed(s)` 重写：
  - `s ∈ {CLI_THINKING, CLI_LONG_WAIT}` → `self._current_screen = "screen1.gif"` + `swap_cb("screen1.gif")`（入场显示 screen1）。
  - 其它 → 不主动切屏（让窗口回到 IDLE 的 swap 由 state machine 自己处理）。
- `current_screen` 属性保留（测试用）。
- 删 `stop()`（无 timer 可停）；保留为 no-op 以保接口兼容。

**`src/aemeath/main.py`**：
- `cli_screen_rotator` 构造去掉 `interval_s=8`。
- `_title_poll()` 修改：
  ```python
  def _title_poll(self):
      if not self.title_watcher:
          return None
      title_text = self.title_watcher.current_title()  # 新方法，见下
      s = title_to_state(title_text) if title_text else None
      if title_text:
          phase = phase_from_title(title_text)
          self.cli_screen_rotator.notify_phase(phase)
      if s is not None:
          ...
  ```
- `X11TitleWatcher` 增 `current_title()` 方法（直接返回最近一次 `_reader()` 的字符串；当前 `current_state()` 内有 `_reader()` 调用但没暴露字符串）。新增 `_last_title: Optional[str] = None` 字段，`_default_reader` 成功后写入，`current_title()` 返回它（fallback None）。
  - **更简单的实现**：在 `current_state()` 里同步把 `_last_title = title`，新增 `current_title()` 属性访问。**不会**破坏现有 `current_state` 行为。
- `_swap_cli_screen(file_name)` 不动（已经在 dev-doc/16 里工作）。

**理由**：
- 内容驱动取代时间驱动，符合用户诉求（"按 CC 输出"）。
- `phase_from_title` 与 `title_to_state` 解耦——state machine 关心"是否完成"，屏幕关心"在做什么"，是两个独立维度。
- 删除 QTimer 顺带删了所有相关测试代码（`tests/pet/test_cli_screen_rotator.py` 大量基于 `_on_tick`）—— 需要重写为基于 `notify_phase` 的测试。
- 不动 Bug A+B+D 修复路径，**唯一改动**是 CC 期间屏幕切换的触发方式。

---

## 3. 风险 & 缓解

| 风险 | 缓解 |
|------|------|
| `MusicPlayer.play_specific` 复用 `_play` 时忘记重置 `_was_playing/_exhausted`，导致自然结束 cb 不触发 | 直接抄 `play_random_now` 的重置块（5 行）。测试覆盖。 |
| `phase_from_title` 与 `title_to_state` 关键词冲突（error 同时被两边匹配） | 显式优先级（error > asking > thinking）；`title_to_state` 仍只控制 SM 状态。 |
| 删除 `CliScreenRotator.interval_s` 破坏了现有 API（如果某处还在传 `interval_s=8`） | main.py 唯一构造点同步改；测试 `test_cli_screen_rotator.py` 全量重写。 |
| 现有 11 个 dev-doc/16 的 integration 测试中引用 CliScreenRotator 旧接口 | 重写对应测试为新接口；保持 bug 覆盖语义不变。 |
| 范围改大后用户调到 1800s，要等 30 分钟才看到 idle 轮转——可能困惑 | 在 settings_dialog 的 `help_label` 里强调"修改后立即生效"（文案已存在）。 |
| 删除 `_toggle_music` 后某处还在调 | grep 全工程再删；保留 `_lock_music` / `_unlock_music` 不动。 |

---

## 4. 测试矩阵

### Task 1（范围）
- `tests/pet/test_settings_dialog.py`（**新建**）：构造 spin box，验证 `setRange(5, 1800)` / `setRange(1, 3000)`。
- 现有 `tests/pet/test_idle_rotator.py` / `tests/pet/test_music_timer.py`（**检查是否存在**）：补一个 `test_interval_s_clamps_to_range` 用例。

### Task 2（音乐子菜单）
- `tests/pet/test_menu.py`（**新建**）：
  - 音乐文件夹 ≥15 首歌时菜单 ≤15 条；>15 时截断。
  - 音乐文件夹为空时 `🎵 选曲` 子菜单整个不出现（或显示"暂无"placeholder）。
  - 触发 `play_music:xxx.mp3` 走 `on_action` 路径。
- `tests/pet/test_sound_manager.py`：
  - 新增 `test_play_specific_uses_given_path` / `test_play_specific_resets_finished_latch`。

### Task 3（CC 内容驱动）
- `tests/utils/test_x11_title_watch.py`（**新建/扩展**）：5-10 个 case 覆盖 `phase_from_title` 优先级。
- `tests/pet/test_cli_screen_rotator.py`：**重写**，以 `notify_phase` 为中心。
- `tests/test_integration.py`：相关 2-3 个 e2e（标题变化触发屏幕切换）补/改。

---

## 5. 不在本 batch

- 持久化 `_music_locked` 到 settings.json（之前 v2 决定不持久化，保持）。
- ameath.gif 体积优化。
- 全 integration 文件 pytest hang（dev-doc/15 §6 / dev-doc/16 §4 已记录）。
- 取消 `🔇 静音` / `🔊 静音` 的入口——用户没要求。

---

## 6. 决策记录

| 选项 | 决定 | 理由 |
|------|------|------|
| Idle 默认 15s 还是 5s | 保留 15s | 用户已确认。 |
| 音乐菜单结构 | 在 🎬 动作下加 "🎵 选曲" 节 | 用户已确认，无顶层 toggle。 |
| CC 屏幕切换触发 | 内容驱动（删 8s timer） | 用户明确说"按时间切换"是问题。 |
| CliScreenRotator 类名 | 保留 | 改名牵连太大，类名已属于历史。 |
| phase_from_title 优先级 | error > asking > thinking | error 信号最强（用户希望立刻反映），asking 次之（影响交互），thinking 是常态。 |
| 选曲菜单最多 15 首 | 截断 sorted 前 15 | 用户硬性要求。 |
| 音乐菜单文件显示 | stem（去后缀） | 全路径过长菜单会折行。 |