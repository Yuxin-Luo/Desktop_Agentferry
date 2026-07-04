# dev-doc/19 — 选曲子菜单顶层化 + CC 退回 PTY 流模式

**日期**: 2026-07-04
**承接**: dev-doc/18 (`b5c86e4`) 用户复测报回 2 个新问题
**关联 commit**: TBD

---

## 1. 背景

dev-doc/18 上线后用户实测报回：

1. **菜单布局**：🎵 选曲子菜单当前嵌套在 🎬 动作下，用户希望它成为顶层 peer（与 🎬 动作同级），方便快速访问
2. **CC 反应**：细粒度屏幕切换仍然不工作。原因（dev-doc/18 已说明）：xterm-watcher 模式只读窗口标题，**没有 stdout 流**。用户明确选择**退回 stream-json/PTY 模式**——ameath 接管 claude 的 stdin/stdout
3. **UX 警告**：用户指出 CC 交互复杂（多选、yes/no、自由文本等），单纯文本框不够

---

## 2. Task A：菜单重构（🎵 选曲提到顶层）

### 2.1 目标

`🎵 选曲` 不再嵌套在 `🎬 动作` 下，而是顶层 peer：

```
💬 打开对话
📁 安全区设置
🔌 Claude Code 任务
─────────
🔊 静音
🎬 动作  ▶  (子菜单: idle1..ameath)
🎵 选曲  ▶  (子菜单: 最多 15 首歌)
─────────
⚙ 设置
📋 查看日志
─────────
⏻ 退出
```

### 2.2 修改

- `src/pet/menu.py`：
  - 移除 `build_pet_menu` 里 `action_menu.addMenu(music_sub)` 这一节
  - 在顶层加 `m.addMenu(build_music_submenu(tracks, on_action))`
  - 保留 `setParent` 防御（dev-doc/18 已修）
- `src/pet/menu.py`：调整 import 顺序，`build_music_submenu` 在 `build_pet_menu` 之前定义（已有）
- `tests/pet/test_menu.py`：
  - 更新 `test_action_submenu_has_music_picker_entry` 改为 `test_top_level_menu_has_music_picker_entry`：🎵 选曲在顶层 actions 列表里
  - 更新 `test_music_submenu_triggers_play_music_key` 走顶层路径
  - 更新 `test_action_submenu_keeps_music_submenu_after_return` 为 `test_top_level_menu_keeps_music_submenu_after_return`
  - 已有用例 `test_menu_has_action_submenu` / `test_menu_action_submenu_emits_play_keys` 不动

### 2.3 风险

- `build_music_submenu` 现在在两处用：`build_pet_menu` 顶层。删 `action_menu` 嵌套后调用次数变 1，需要确保只调一次
- Qt 默认行为：顶层子菜单和兄弟子菜单之间应自动有间距，不需要 `addSeparator()`

---

## 3. Task B：CC 退回 PTY 流模式

### 3.1 目标

ameath 拥有 claude 的 stdin/stdout，能：
1. 读 claude 的 stream-json 事件 → 驱动屏幕（thinking/asking/error）+ 状态机
2. 写用户输入到 stdin
3. 显示 claude 输出文本（处理多选/yes-no/自由文本）
4. 阻塞式权限询问（reuse 现有 `permission_dialog`）

### 3.2 架构

**新增** `src/cli/pty_runner.py`：
```python
class PtyRunner(CLIRunner):
    """Spawn claude inside a pty.  Returns bytes (raw stream) so we can
    both strip ANSI for display AND parse stream-json events."""
    def __init__(self, cwd, base_url, api_key, model, prompt=""):
        ...
    def start(self):
        import pty, os
        master_fd, slave_fd = pty.openpty()
        self._master_fd = master_fd
        self._proc = subprocess.Popen(
            ['claude', '--output-format', 'stream-json', '--verbose',
             '--permission-mode', 'default'],
            cwd=self.cwd, env=...,
            stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
            preexec_fn=os.setsid,
        )
        os.close(slave_fd)
        self._master_fd = master_fd  # aemeath reads from this

    def stream_events(self) -> Iterator[dict]:
        """Read from master_fd, decode bytes, line-split, parse JSON."""
        # readline-like: yield {'type': 'raw', 'data': json.loads(line)}
        # OR yield {'type': 'text', 'text': '...'} for non-JSON lines

    def write(self, data: str) -> None:
        """Write user input to master_fd (stdin for claude)."""
        os.write(self._master_fd, data.encode('utf-8') + b'\n')

    def stop(self) -> None:
        # close master_fd first → claude sees EOF on stdin
        # then terminate proc
```

**关键设计**：
- 用 `pty.openpty()` 而不是简单 `subprocess.PIPE`——这样 claude 认为它在交互式 TTY 里，能渲染完整 TUI（多选、颜色等）
- `stream_events` 解析 stream-json 行（line-by-line）
- 不解析 ANSI 用于显示——只把可读文本（去 ANSI）写进对话框的 `QTextBrowser`

### 3.3 CCDialog（`src/cli/cc_dialog.py` 新文件）

参考 `src/chat/dialog_window.py` 的结构：

```python
class CCDialog(QWidget):
    def __init__(self, runner, on_event_to_pet, parent=None):
        ...
        self.text_browser = QTextBrowser(self)   # 显示 claude 输出（去 ANSI）
        self.input_line = QLineEdit(self)         # 用户输入
        self.input_line.setPlaceholderText("输入回复（Y/n / 数字选择 / 自由文本）...")
        self.input_line.returnPressed.connect(self._on_send)
        # 可选：help_label 提示 Y/n / 1/2/3 / 自由文本

    def append_output(self, text: str):
        """Append claude output (already ANSI-stripped)."""
        self.text_browser.append(text)

    def _on_send(self):
        text = self.input_line.text().strip()
        if not text:
            return
        self.input_line.clear()
        self.text_browser.append(f"> {text}")
        self.runner.write(text)
```

**ANSI 剥离**：用 `re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text)` 简单处理——足以去掉颜色/光标控制。

**多选处理**：用户在输入框里直接打 `1` 或 `2` 之类数字 → 写入 stdin → claude 处理。这是 REPL 模式的标准交互。

### 3.4 Orchestrator 改造

`src/aemeath/main.py`：

**删除**：
- `XtermSpawner` 引用（import、`self.xterm_spawner` 字段、`_start_cc` 里的 spawn 逻辑）
- `X11TitleWatcher` 引用（import、`self.title_watcher` 字段）
- `_title_poll` 方法体（保留为 no-op 或删除）
- `cli_screen_rotator` 字段（保留类但不再使用——或一起删）
- 整个 xterm spawn + kill 链路

**新增/改写**：
- `self.cc_runner = PtyRunner(cwd=zone.path, ...)`（PTY 模式，prompt="" → REPL）
- `self.cc_stream = CCStreamReader(self.cc_runner)`（保留现有的 `CCStreamReader`）
- `self.cc_dialog: Optional[CCDialog] = None`
- `_start_cc()`：弹 `CCDialog` + spawn PTY runner + start stream reader
- `_cc_poll()`：从 `self.cc_stream.drain()` 读事件：
  - 每个事件映射到 phase + state
  - 文本事件 → 写入 CCDialog
  - permission_ask → 阻塞调 `permission_dialog.ask()` → 写 "Y" 或关闭进程

**事件 → 屏幕映射**（新 `src/cli/event_mapper.py` 扩展）：

| event.type | screen | PetState |
|---|---|---|
| `thinking` | screen2 | CLI_THINKING |
| `tool_use` | screen2 | CLI_THINKING |
| `content_delta` | screen2 | CLI_THINKING |
| `permission_ask` | screen3 | CLI_THINKING |
| `result` | screen1 | CLI_CELEBRATE |
| `done` | screen1 | CLI_CELEBRATE |
| `error` | screen4 | CLI_ERROR |

新增 `event_to_phase(event_type) -> Optional[str]`：
```python
def event_to_phase(t: str) -> Optional[str]:
    if t in ("thinking", "tool_use", "content_delta"): return "thinking"
    if t == "permission_ask": return "asking"
    if t == "error": return "error"
    if t in ("result", "done"): return None  # back to default
    return None
```

### 3.5 删除/降级

- `src/cli/xterm_spawner.py`：保留文件（不删，避免破坏 import），但不再被引用
- `src/cli/event_mapper.py`：保留 `cc_event_to_pet_state` + 新增 `event_to_phase`
- `src/utils/x11_title_watch.py`：保留文件，`phase_from_title` 保留（也许未来还有用），`X11TitleWatcher` 不再被引用
- `src/pet/cli_screen_rotator.py`：保留类，但 orchestrator 不再实例化它——OR 完全删除

**决策**：保留 `cli_screen_rotator.py`（不删），但 orchestrator 不再 wire 它。屏幕选择逻辑改在 `_cc_poll` 里直接调 `self.window._swap_to_movie(QMovie(screen_path))`。

### 3.6 测试

- `tests/cli/test_pty_runner.py`（新建）：用 mock pty 验证 write / parse 路径
- `tests/cli/test_cc_dialog.py`（新建）：模拟 runner，验证 ANSI 剥离 + 输入回显
- `tests/cli/test_event_mapper.py`（扩展）：新增 `test_event_to_phase_*` 5-6 个 case
- 现有 `tests/test_cc_external_close.py` 改为 `tests/test_cc_dialog_close.py`（基于新 dialog 关闭路径）
- 现有 `tests/test_integration.py` 内的 xterm 相关测试更新为 PTY 路径

---

## 4. 用户复测脚本

```bash
git pull && pip install -e .

# Task A 验证
# 右键 ameath → 看到顶层 🎵 选曲（与 🎬 动作并列）→ 4 首歌可选

# Task B 验证
# 1. 右键 🔌 Claude Code 任务 → 弹 CCDialog + spawn PTY
# 2. CC 输出实时显示在 dialog 顶部（去 ANSI 颜色）
# 3. 在底部输入 "hello" + Enter → claude 收到 + screen2
# 4. CC 询问 "Allow?" → 弹 permission_dialog → 同意 → 写 Y 到 stdin → screen2 继续
# 5. CC 完成 → screen1 (back to idle)
# 6. CC 出错 → screen4 + CLI_ERROR
```

---

## 5. 不在本 batch

- ANSI 颜色保留（v1 只剥离）
- 完整 VT100 终端模拟（pyte / qtermwidget）
- 命令历史（↑/↓ 翻历史命令）
- 多行输入（Shift+Enter）
- `--continue` 自动续接上次会话
- 文件操作 safety zone（已有）实际生效在 CC 端
- `cli_screen_rotator.py` 的彻底删除

---

## 6. 决策记录

| 选项 | 决定 | 理由 |
|------|------|------|
| `🎵 选曲` 位置 | 顶层 peer | 用户明确要求 |
| PTY vs pipe | **PTY** | claude 在 pipe 模式下不渲染完整 TUI；PTY 让 claude 以为是真终端 |
| ANSI 处理 | 简单正则剥离 | v1 够用，颜色/光标控制不要 |
| 多选 UI | 数字输入框 | 用户打数字+Enter，最简 |
| 现有 xterm 代码 | 保留文件、不引用 | 不破坏 import；v2 评估彻底删除 |
| cli_screen_rotator | 保留、不 wire | 屏幕选择改在 orchestrator 直接调 PetWindow._swap_to_movie |