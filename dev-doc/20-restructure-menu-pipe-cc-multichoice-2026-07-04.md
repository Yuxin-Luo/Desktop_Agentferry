# dev-doc/20 — 选曲菜单已就位（仅测试与注释清理） + CC 退回 plain pipe + 多选阻断弹窗

**日期**: 2026-07-04（晚）
**承接**: dev-doc/18 (`b5c86e4`) + dev-doc/19（部分已应用）
**覆盖**: dev-doc/19 §2（已在代码里就位）+ §3（PTY 假设错误，重写）
**关联 commit**: TBD

---

## 1. 背景

dev-doc/19 上线后用户实测报回两点：

1. **菜单层级**：用户第二次强调 "把 🎵 选曲 做成与 🎬 动作 完全一样的形式——鼠标 hover 右侧展开对应子菜单"，并补充："如果不支持拓展就先固定 4 首并写 README"
2. **CC 反应**：细粒度屏幕切换不工作 → 用户选择 "退回 stream-json 模式" 让 aemeath 重掌 stdin/stdout

用户补 4 点强约束：
- 仅参考 makocode 的实现思路，**复用前要咨询**
- aemeath 需要做"实时状态→对应动作"，失败/错误走 screen4.gif
- aemeath 不能是阉割版 CC；包括 `claude` CLI 的各种指令都要能用
- 我之前改菜单几次改不对——用户怀疑我幻觉严重；要"先想好再动手"、"不确定就随时问"

修订自查后，**dev-doc/19 设计的 PTY 路径基于错误假设**：makocode/server.js line 936–979 用的是 `stdio: ["pipe","pipe","pipe"]` 加 `--input-format stream-json`，PTY 在我们的场景下没有收益（多选 UI 必须由 aemeath 自己渲染，PTY 的 TUI 渲染优势就用不上）。dev-doc/19 §3 整体废弃。

---

## 2. Task A：菜单实测收敛（仅清理）

### 2.1 现状核对

- `src/pet/menu.py` line 78–96：`music_sub` **已经在顶层**（`m.addMenu(music_sub)`）——只缺 line 83–85 那段误导性旧注释要修
- `tests/pet/test_menu.py` line 84 `test_top_level_menu_has_music_picker_entry` ✓ 与代码一致
- `tests/pet/test_menu.py` line 161 `test_action_submenu_keeps_music_submenu_after_return` ✗ 该测试要求音乐在 action_menu 内部，与代码矛盾
- `MusicPlayer.tracks_available()` 自动扫 `assets/ameath/sound/music/*.mp3`，当前 4 首（那颗星梦见的春日 / 碎花 / 远航星的告别 / 纸飞机）已能扫到 —— **拓展性已具备**：用户把 mp3 丢进 `assets/ameath/sound/music/` 后菜单自动多一项

### 2.2 改动范围

最小改动三处：

1. `src/pet/menu.py` line 83–85 注释：从 dev-doc/17 §2.2 旧文案"appended as a second section of the action submenu" 改为 "top-level peer of 🎬 动作（hover 右侧展开，dev-doc/20 §2）"
2. `tests/pet/test_menu.py` line 161 测试改名 `test_top_level_menu_keeps_music_submenu_after_return`，断言改成在 `m.actions()` 顶层寻找 选曲，并通过 `gc.collect()` 验证不消失
3. README 加一节"如何加歌"（见 §6.1）

**不动的部分**：
- `music_sub.setParent(m); m.addMenu(music_sub)` 保留（dev-doc/18 的 GC 防御仍然有效）
- `_MAX_MUSIC_ITEMS = 15` 保留（dev-doc/17 §2.2 硬限）

---

## 3. Task B：CC 退回 plain pipe + 多选阻断弹窗

### 3.1 目标

ameath 拥有 claude 的 stdin/stdout，能：
- 读 claude 的 stream-json 事件 → 驱动屏幕（screen1/2/3/4）+ 状态机
- 写用户输入/选项到 stdin（用 makocode 的 JSON 格式）
- 展示 claude 文本输出（ANSI 简单剥离）
- **阻断式权限询问**：二元 Y/N（permission，§3.7）+ n 选项按钮模态（choice，§3.8）

`xterm-watcher` 模式：保留 `xterm_spawner.py` 不删，但**主路径改为 pipe 模式**。不引入 PTY。

### 3.2 复用 makocode 的 4 个模式（直接 port + License）

> **用户批复 2026-07-04 晚**：所有参考代码能复用就复用，直接 port / 抄都可以，只需要遵循对应开源协议留下 License header。

| makocode 模式 | 来源 (server.js) | 在 aemeath 里的端口 | 复用方式 |
|-----|------|------|------|
| ① stream-json stdin 协议 | line 936 `--input-format stream-json` | `runner.py:_build_cmd()` 加 flag | 字符串对齐 |
| ② stdin JSON 消息格式 | line 1052 `JSON.stringify({type:"user", message:{role:"user", content:"Y"}})` | `ClaudeCodeRunner.write(text: str)` 新方法 | 直接 port JSON 形状 |
| ③ `detectQuestion()` | line 1169–1197 JS 函数 | 新增 `cli/question_detector.py`（Python 版） | **逐行 port**：函数结构、判断分支、返回值形状（含 `optionsRaw` 真做 dict 形态 `[{label, value}, ...]`，§3.4） 全部对应 |
| ④ SAFE_TOOLS 白名单 | line 1178 `SAFE_TOOLS.has(msg.message.name)` | 新增 `cli/safe_tools.py` | 默认值**严格 4 项**：`{Read, Glob, Grep, LS}`。任何涉及删除/写入/复制等副作用操作都默认走用户确认（即使将来加白名单也不进这里） |

附加复用（来自 makocode/galchat.html，MIT，liebaojun）：

| 模式 | 来源 (galchat.html) | 在 aemeath 里的端口 |
|------|------|------|
| ⑤ 多选弹窗 `.q-option-btn` | HTML/CSS class + JS handler | `cli/cc_question_dialog.py` 的 `CCQuestionDialog`，按钮大小/颜色/blur 风格与原页一致 |
| ⑥ 居中模态 question-overlay | CSS `#question-overlay` | 同上 |
| ⑦ claude 检测 question 的 DOM 逻辑 | galchat.html JS detect | `cli/question_detector.py` 已涵盖 |

附加复用（来自 Reference/Code/ameath/，MIT，sinlatansen）：

| 模式 | 来源 | 用途 |
|------|------|------|
| ⑧ 角色设定 / 状态机映射 | `dev-doc/9-Ameath-Respursed-Introduction.txt` + ameath/ 内的 voice / GIF 配对 | 沿用 dev-doc/17 §1 的 screen1–4 映射语义 |

License / attribution 写法见 §9。**所有 port 的代码顶部都加 License header**，标明原作者 + 原项目路径 + 本项目 SPDX。

### 3.3 runner.py 改动

```python
class ClaudeCodeRunner:
    def _build_cmd(self) -> list[str]:
        cmd = [self.BIN,
               "--output-format", "stream-json",
               "--input-format", "stream-json",   # 新增
               "--verbose",
               "--permission-mode", "default"]
        if self.mode == "print":
            cmd += ["--print", self.prompt]
        return cmd

    # 新增
    def write(self, text: str) -> None:
        """Send a user message via stdin in stream-json format (makocode pattern)."""
        if not self.proc or self.proc.stdin is None:
            return
        msg = {"type": "user",
               "message": {"role": "user", "content": text}}
        line = json.dumps(msg, ensure_ascii=False) + "\n"
        try:
            self.proc.stdin.write(line)
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError, ValueError) as e:
            # OSError covers any platform-specific stdin-closed errors;
            # BrokenPipeError is its subclass but kept for explicit clarity.
            _log.warning(f"write() after stdin closed: {e}")

    def is_running(self) -> bool:
        """self-review #A: toggling in _start_cc needs this predicate.
        Returns True iff the subprocess is alive (None poll = still running)."""
        return (self.proc is not None
                and self.proc.poll() is None)
```

`ClaudeCodeRunner.start()` 不动。`stdin=subprocess.PIPE` + `text=True` 仍正确，只添 `_build_cmd` 的一 flag 与 `write()` 方法与 `is_running()`。

### 3.4 question_detector.py 新文件

makocode 的 `detectQuestion` 用 JS 写，移植为 Python。**options_raw 真做 dict 形态**（按用户决定 #9）：

```python
"""Extract multi-choice / permission questions from claude stream-json events.

Adapted from makocode/server.js detectQuestion (server.js line 1169-1197).

Returns:
    None — event is not a question
    {"kind": "permission", "tool_name": str, "auto_allow": bool, "text": str}
    {"kind": "choice", "text": str,
     "options": [str],               # 仅供显示用的 label 列表
     "options_raw": [{label, value}]  # 真 dict 形态，跟随 makocode}

options_raw 与 options 的区别：options 给 UI 显示（label），
options_raw 给 stdin 写（value）。AskUserQuestion 通常两者都不一样
（label 是中文，value 是英文枚举）。
"""
from __future__ import annotations
from typing import Optional, Dict, Any, List

# No settings/safe_tools import: detect_question takes pure safe_tool_set
# (self-review #B) so this module has zero coupling to AppSettings.


def detect_question(event: dict, safe_tool_set: set) -> Optional[Dict[str, Any]]:
    """self-review #B: 用 safe_tool_set（不是 settings）避免 dataclass 循环。

    safe_tool_set = _DEFAULT_SAFE | user_extra，传 set 是为了性能 + 测试易控。
    """
    data = event.get("data") or {}
    if data.get("type") == "assistant":
        msg = data.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, list):
            return None
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name = block.get("name", "")
            input_dict = block.get("input") or {}
            if name in safe_tool_set:
                return {"kind": "permission", "tool_name": name,
                        "auto_allow": True,
                        "text": f"工具 {name}（自动允许）"}
            raw_opts = _extract_options_raw(input_dict)
            if raw_opts:
                return {
                    "kind": "choice",
                    "text": input_dict.get("question", f"请选择使用 {name} 的方式"),
                    "options": [o["label"] for o in raw_opts],
                    "options_raw": raw_opts,
                }
            # 默认 permission Y/N（用户决策 #4：不提供 "总是允许"）
            return {"kind": "permission", "tool_name": name,
                    "auto_allow": False,
                    "text": f"是否允许 Claude 使用 {name}?"}
    return None


def _extract_options_raw(inp: dict) -> List[Dict[str, str]]:
    """从 AskUserQuestion / 选择类 tool 的 input 里取 options，
    真做 {label, value} dict 形态（保留 makocode server.js optionsRaw 形状）。

    空列表 = 没有结构化选项 → fallback 到 permission Y/N。
    """
    raw = inp.get("options") or inp.get("choices")
    if not isinstance(raw, list):
        return []
    out = []
    for o in raw:
        if isinstance(o, dict):
            label = str(o.get("label") or o.get("text") or o.get("title") or "")
            value = str(o.get("value") or o.get("label") or label)
            if label or value:
                out.append({"label": label or value, "value": value or label})
        else:
            s = str(o)
            out.append({"label": s, "value": s})
    return out
```

**options_raw 形态示例**（makocode 真做，从 `block.input.options` 来的原样）：

```python
[
  {"label": "允许 (yes)",        "value": "yes"},
  {"label": "总是允许 (yes always)", "value": "yes-always"},
  {"label": "拒绝 (no)",          "value": "no"},
]
```

### 3.5 safe_tools.py 新文件 + settings.py 加 CcConfig

**settings.py 改动**（`src/config/settings.py` 增字段）：

```python
@dataclass
class CcConfig:
    """CC sub-config — see dev-doc/20 §3.5 + makocode SAFE_TOOLS."""
    safe_tools: List[str] = field(default_factory=list)
    # 注：只有只读类工具建议放这里。任何删除/写入/复制的工具
    # 都不应进 safe_tools（一致政策："任何涉及副作用的操作都要用户确认"）。


@dataclass
class AppSettings:
    code_cli: CodeCli = field(default_factory=CodeCli)
    chat_api: ChatApi = field(default_factory=ChatApi)
    safe_zones: List[SafeZone] = field(default_factory=list)
    sound: Sound = field(default_factory=Sound)
    cc: CcConfig = field(default_factory=CcConfig)   # 新增
```

`load_settings` (line 59-) 需要在解构里加一项：
```python
return AppSettings(
    ...,
    cc=CcConfig(**data.get("cc", {})),
)
```

`save_settings` 用 `asdict(app)` 已自动序列化新字段，不需要改。

**safe_tools.py 重写**（统一显式参，删 indirection）：

```python
"""SAFE_TOOLS 白名单（参考 makocode/server.js line 1178）。

用户决策（2026-07-04 晚）：
  - 默认白名单**严格 4 项**：`{Read, Glob, Grep, LS}`
  - 任何涉及 删除 / 写入 / 复制 等副作用的工具都不进白名单，
    一律弹窗让用户确认（即使将来加更多工具也不破例）。
  - 用户可在 settings.json 的 `cc.safe_tools` 追加（只追加、不替换默认）。

License header 见 §9.2 模板（Adapted from makocode/server.js）。
"""
from __future__ import annotations
from typing import Set
from config.settings import AppSettings


_DEFAULT_SAFE: Set[str] = {"Read", "Glob", "Grep", "LS"}


def is_safe_tool(name: str, settings: AppSettings) -> bool:
    """显式传 settings：避免 module-global state 让测试串扰。

    返回 True 表示 claude 调用此工具时不需要弹窗（自动 'Y'）。
    返回 False 表示弹二元 confirm。
    """
    extra = set(settings.cc.safe_tools or [])
    return name in (_DEFAULT_SAFE | extra)
```

调用方（main.py）在 `__init__` 阶段缓存一份 `self._safe_tool_set`：
```python
from cli.safe_tools import _DEFAULT_SAFE
self._safe_tool_set = _DEFAULT_SAFE | set(self.settings.cc.safe_tools or [])
```
然后 main.py `_cc_poll` 调 `detect_question(raw, self._safe_tool_set)` 直接传冻结的 set（§3.4 + §3.9 一致）。缓存只读，配置变更时（本期不实现 reload）不重建。

### 3.6 event_mapper.py 扩展

新增 `phase_for(event)` 函数决定 **相名**（不返回文件名——cli_screen_rotator 内部做 phase→filename 映射，见 §3.6 末）：

```python
_PHASE_KEYS = {"default", "thinking", "asking", "error"}


def phase_for(event: dict) -> Optional[str]:
    """dev-doc/20 §3.6: 返回相名（"default"|"thinking"|"asking"|"error"）或 None。

    关键约定：返回值是 cli_screen_rotator.DEFAULT_PHASE_MAP 的 key，
    不是 screen1..4.gif 这种文件名——rotator 自己映射。

    驱动规则：
      default（默认/完成）: result, done
      thinking（thinking）: thinking, tool_use, content_delta
      asking（asking）: permission_ask
      error（error）: error, tool_use_result.is_error=true, exit code != 0
    """
    data = event.get("data") or event
    t = data.get("type")
    if t in ("thinking", "tool_use", "content_delta"):
        return "thinking"
    if t == "permission_ask":
        return "asking"
    if t in ("result", "done"):
        return "default"
    if t == "error":
        return "error"
    # 细粒度：从 tool_use_result 取错误
    if t == "tool_use_result":
        result = data.get("content") or {}
        if isinstance(result, dict) and result.get("is_error"):
            return "error"
        if isinstance(result, dict) and result.get("exit_code", 0) != 0:
            return "error"
    # 退出码非 0（runner.stream_events 的 exit 事件）
    if t == "exit" and data.get("code", 0) != 0:
        return "error"
    return None


_PHASE_LABEL = {
    "default":  "✓ Idle",
    "thinking": "🧠 Thinking…",
    "asking":   "❓ Asking…",
    "error":    "⚠ Error",
}


def phase_label(phase: Optional[str]) -> str:
    """dev-doc/20 §3.6 + §3.10: 相名 → 显示用 label。

    CCDialog 用这个函数显示状态条；与 cli_screen_rotator 共用同一组
    相名 key，避免屏幕/状态条走两套语义。
    """
    return _PHASE_LABEL.get(phase or "default", phase or "default")
```

screen4 / error 触发"简单判断"汇总：
1. `event.type == "error"`
2. `event.type == "tool_use_result"` 且 `content.is_error=true` 或 `exit_code != 0`
3. `event.type == "exit"` 且 `code != 0`

满足任一即返回 `"error"`。其他 fallback 保留 None（即不变屏）。

> 与现有 `cli_screen_rotator.DEFAULT_PHASE_MAP` 的 key 一一对齐（"default"/"thinking"/"asking"/"error"）。

### 3.7 permission_dialog.py — 不动

用户批复（2026-07-04 晚）：**不提供 "总是允许" 选项**。每次副作用操作都要重新确认。这样安全策略更保守，不需要写进程外持久化。

**沿用现有 `ask(parent, description) -> bool`** 二元签名：`True` → `runner.write("Y\n")`，`False` → `runner.write("N\n")`。

> makocode 原始有 3 选项，但 aemeath 用户明确说"每次确认"。记入决策表。

### 3.8 cc_question_dialog.py 新文件

多选问题弹窗（makocode 的 `#question-overlay` 等价物）：

```python
"""Multi-choice overlay dialog for Claude's AskUserQuestion.

Layout: 居中模态，背面 modal blur。每个 option 一个按钮，点击即返回 index。
"""
from __future__ import annotations
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QLabel,
                             QPushButton, QButtonGroup, QWidget)
from PyQt6.QtCore import Qt


class CCQuestionDialog(QDialog):
    def __init__(self, parent: QWidget, text: str, options: list[str]):
        super().__init__(parent)
        self.setWindowTitle("Claude 需要选择")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        layout = QVBoxLayout(self)
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        layout.addWidget(lbl)
        self._choice: Optional[int] = None
        self._group = QButtonGroup(self)
        for i, opt in enumerate(options):
            b = QPushButton(opt)
            b.setMinimumHeight(40)
            b.clicked.connect(lambda _=False, idx=i: self._choose(idx))
            self._group.addButton(b)
            layout.addWidget(b)

    def _choose(self, idx: int):
        self._choice = idx
        self.accept()


def ask_choice(parent: QWidget, text: str, options: list[str]) -> Optional[int]:
    """Block-modal multi-choice. Returns chosen index, or None if dismissed."""
    dlg = CCQuestionDialog(parent, text, options)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return dlg._choice
    return None
```

### 3.9 main.py 改造（plain pipe 模式）

**`Orchestrator.__init__` 增加字段**（self-review #B 衍生）：

```python
def __init__(self, ...):
    # ... (其他 init)
    # dev-doc/20 §3.5 + self-review #B：把白名单冻结为 set，
    # 避免 detect_question 每次访问 settings.cc.safe_tools。
    from cli.safe_tools import _DEFAULT_SAFE
    self._safe_tool_set: Set[str] = _DEFAULT_SAFE | set(
        self.settings.cc.safe_tools or []
    )
```

**`_start_cc` 重写**（plain pipe 模式）：

```python
def _start_cc(self):
    """pipe 模式（dev-doc/20 §3）：ameath 拥有 claude 的 stdin/stdout，通过
    CCDialog 与用户做完整 CLI 交互。

    与 dev-doc/18 `_start_cc`（xterm-watcher）的差别：
    - spawn ClaudeCodeRunner 而不是 XtermSpawner
    - 启动 CCDialog（见 §3.10）作为用户交互窗口
    - 起 CCStreamReader（已存在）
    - 替换 _title_poll 为 _cc_poll
    """
    from PyQt6.QtWidgets import QMessageBox

    zone = next((z for z in self.settings.safe_zones if z.default), None) or (
        self.settings.safe_zones[0] if self.settings.safe_zones else None
    )
    if not zone:
        QMessageBox.warning(self.window, "CC 任务", "未配置安全区。")
        return
    if not Path(zone.path).exists():
        QMessageBox.warning(self.window, "CC 任务", f"安全区路径不存在: {zone.path}")
        return

    # Toggle: 关掉旧 runner + 关掉旧 dialog
    if self.cc_runner and self.cc_runner.is_running():
        self._stop_cc()
        if self.cc_dialog:
            self.cc_dialog.close()
            self.cc_dialog = None
        self._transition(EVENT.CC_DONE)
        return

    # pipe 模式：REPL（stdin 保持打开），prompt 空字符串
    self.cc_runner = ClaudeCodeRunner(
        safe_zone_path=Path(zone.path),
        base_url=self.settings.chat_api.base_url,
        api_key=self.settings.chat_api.api_key,
        model=self.settings.chat_api.model,
        prompt="",  # REPL 模式
    )
    try:
        self.cc_runner.start()
    except Exception as e:
        QMessageBox.critical(self.window, "CC 任务", f"启动失败: {e}")
        self.cc_runner = None
        return

    self.cc_stream = CCStreamReader(self.cc_runner)
    self.cc_stream.start()

    # 立即写一段开场问候作为首个 user 消息触发 claude REPL（用户决策 #13）。
    # 之前做法：stdin 完全不写，claude 收到空白行时会 hang 或 prompt malformed；
    # 现在写一段简短中文问候，claude 即开始回话，对话不会断在冷启动。
    self.cc_runner.write("你好，请简短介绍一下你能做什么，然后等我下一步指令。")

    # CCDialog（§3.10）— 新建弹窗
    self.cc_dialog = CCDialog(
        runner=self.cc_runner,
        on_close=self._on_cc_dialog_closed,
        parent=self.window,
    )
    self.cc_dialog.show()

    self._transition(EVENT.CC_START)
    self._schedule_cc_poll()


def _schedule_cc_poll(self):
    if self.cc_poll_timer:
        self.cc_poll_timer.stop()
    self.cc_poll_timer = QTimer()
    self.cc_poll_timer.timeout.connect(self._cc_poll)
    self.cc_poll_timer.start(200)  # 比 xterm-watcher 的 1000ms 更密


def _cc_poll(self):
    """dev-doc/20 §3.9：每 200ms 一次，从 CCStreamReader 抽事件。

    处理流（单一权威——CCDialog 不重复调 phase_for，见 §3.10）：
      1. text 事件 → 写入 CCDialog.handle_event（仅写文本/状态条，
         不调 phase_for）
      2. detectQuestion → permission 弹 ask() / choice 弹 ask_choice()
      3. phase_for → notify_phase（驱动 cli_screen_rotator）
      4. cc_event_to_pet_state → 状态机
    """
    if not getattr(self, "cc_stream", None):
        return
    events = self.cc_stream.drain()
    for raw in events:
        data = raw.get("data") or {}
        # 1. 文本/结果事件 → 写入 CCDialog
        if self.cc_dialog:
            self.cc_dialog.handle_event(raw)
        # 2. 多选 / 权限弹窗（独占一轮：continue 跳过 3/4 处理）
        q = detect_question(raw, self._safe_tool_set)
        if q is not None:
            self._handle_question(q)
            continue
        # 3. phase → 屏幕（用相名 key，§3.6）
        phase = phase_for(raw)
        if phase:
            self.cli_screen_rotator.notify_phase(phase)
            if self.cc_dialog:
                self.cc_dialog.set_status_phase(phase)
        # 4. state 转移
        evt = cc_event_to_pet_state(data)
        if evt in (EVENT.CC_DONE, EVENT.CC_ERROR):
            self._stop_cc()
            self._transition(evt)
            return
        elif evt:
            self._transition(evt)


def _handle_question(self, q: dict):
    from cli.permission_dialog import ask
    from cli.cc_question_dialog import ask_choice
    if q["kind"] == "permission":
        if q.get("auto_allow"):
            self.cc_runner.write("Y\n")
            return
        # 二元 Y/N（用户决定不提供 "总是允许"，决策 #4）
        if ask(self.window, q["text"]):
            self.cc_runner.write("Y\n")
        else:
            self.cc_runner.write("N\n")
    elif q["kind"] == "choice":
        idx = ask_choice(self.window, q["text"], q["options"])
        if idx is not None and 0 <= idx < len(q.get("options_raw") or []):
            # 写 options_raw[idx]["value"] 而非 label
            self.cc_runner.write(q["options_raw"][idx]["value"])
        elif idx is not None and 0 <= idx < len(q["options"]):
            # fallback：没有 raw 时写 label
            self.cc_runner.write(q["options"][idx])


def _on_cc_dialog_closed(self):
    """User closed the CCDialog window — kill CC subprocess + free widget.
    self-review #C: 不显式 deleteLater() 会留下 dangling QDialog，
    下次 _start_cc 再创建新 CCDialog 时 PyQt6 会 log "already destroyed".
    """
    if self.cc_dialog is not None:
        self.cc_dialog.deleteLater()
        self.cc_dialog = None
    self._stop_cc()
    self._transition(EVENT.CC_DONE)
```

### 3.10 CCDialog（本批做）

**位置**：新文件 `src/cli/cc_dialog.py`。仿照 `src/chat/dialog_window.py` 的结构，但语义是 CC 子进程而非 Anthropic API。

```python
"""Streaming dialog for Claude Code subprocess (dev-doc/20 §3.10).

Structure:
    ┌─ CCDialog ────────────────────────────┐
    │ 状态: 🧠 Thinking…    ← phase_label() 输出  │
    ├──────────────────────────────────────┤
    │ (滚动文本：Claude 输出，已去 ANSI)      │
    │ > user input ...                      │
    │ claude: thinking...                   │
    │ claude: ▌                             │
    ├──────────────────────────────────────┤
    │ 自由输入框 [_________________] [发送]    │
    └──────────────────────────────────────┘

  - 上半部：QTextBrowser 滚动显示
  - 下半部：QLineEdit + 发送按钮（Enter 也发送）
  - 顶部：状态标签（用 phase_label(phase) 输出，相名 key，§3.10 设计点）
  - 多选/权限弹窗在 CCDialog 之上一层模态（§3.7/§3.8）

Public API:
    dialog = CCDialog(runner, on_close, parent=None)
    dialog.show() / raise_() / activateWindow()  ← main.py 调
    dialog.handle_event(raw_event: dict)        ← _cc_poll 调（仅写文本）
    dialog.set_status_phase(phase)              ← _cc_poll 调（仅更新状态条）
                                                  本批不在 handle_event 内部
                                                  调 phase_for（决策 #8）。

License header 见 §9.2 模板（Adapted from makocode/galchat.html）。
"""
from __future__ import annotations
import re
from typing import Callable, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                             QTextBrowser, QLineEdit, QPushButton, QLabel)

from .runner import ClaudeCodeRunner
from .event_mapper import phase_label

_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub('', text)


class CCDialog(QDialog):
    def __init__(self, runner: ClaudeCodeRunner,
                 on_close: Optional[Callable[[], None]] = None,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Claude Code 任务")
        self.resize(720, 520)
        self._runner = runner
        self._on_close = on_close

        v = QVBoxLayout(self)
        # 顶部：状态。key 是相名（"default"/"thinking"/"asking"/"error"）。
        # 与 cli_screen_rotator.DEFAULT_PHASE_MAP 共用同一组 key。
        self._status_label = QLabel(f"状态: {phase_label('default')}")
        v.addWidget(self._status_label)
        # 中部：滚动历史
        self._text = QTextBrowser()
        self._text.setOpenExternalLinks(False)
        v.addWidget(self._text, stretch=1)
        # 底部：输入
        h = QHBoxLayout()
        self._input = QLineEdit()
        self._input.setPlaceholderText("输入指令或回复…（Enter 发送）")
        self._input.returnPressed.connect(self._on_send)
        send_btn = QPushButton("发送")
        send_btn.clicked.connect(self._on_send)
        h.addWidget(self._input, stretch=1)
        h.addWidget(send_btn)
        v.addLayout(h)

    def _on_send(self):
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._append_user(text)
        self._runner.write(text)

    def _append_user(self, text: str):
        self._text.append(f'<span style="color:#888">&gt; {text}</span>')

    def _append_assistant(self, text: str):
        cleaned = _strip_ansi(text).replace('<', '&lt;').replace('>', '&gt;')
        self._text.append(f'<pre style="color:#ddd">{cleaned}</pre>')

    def handle_event(self, raw: dict):
        """dev-doc/20 §3.9: 由 _cc_poll 每 200ms 调用一次。

        本批只负责把文本写到 QTextBrowser；phase 推送走
        set_status_phase(phase)，不在内部计算 phase_for。

        self-review #E: 必须处理 content_block_delta——claude 实际文本流用
          {"type":"content_block_delta","delta":{"type":"text_delta","text":"..."}}
        不处理意味着用户在 CCDialog 看不到实时打字，只看到完整 result 段。
        """
        data = raw.get("data") or {}
        t = data.get("type")
        # 文本 → 滚动区
        if t in ("assistant", "content_delta", "result"):
            text = data.get("text") or data.get("message") or ""
            if isinstance(text, str):
                self._append_assistant(text)
            elif isinstance(text, list):
                for block in text:
                    if isinstance(block, dict) and block.get("type") == "text":
                        self._append_assistant(block.get("text", ""))
        if t == "content_block_delta":
            # 流式 delta，每字符 / 每段都能推送
            delta = data.get("delta") or {}
            if delta.get("type") == "text_delta":
                self._append_assistant(delta.get("text", ""))
        if t == "stdout_text":
            self._append_assistant(raw.get("text", ""))
        if t == "stderr":
            self._append_assistant(f'<i style="color:#f88">[stderr] {raw.get("text","")}</i>')
        if t == "exit":
            code = raw.get("code", 0)
            self._append_assistant(f'<i style="color:#888">[exit {code}]</i>')

    def set_status_phase(self, phase: str) -> None:
        """dev-doc/20 §3.10: 由 main.py _cc_poll 调用，传入相名 key
        ("default"|"thinking"|"asking"|"error")。状态条更新为
        phase_label(phase)。
        """
        self._status_label.setText(f"状态: {phase_label(phase)}")

    def closeEvent(self, ev):
        # PyQt6 sip void contract: 重写 QDialog.closeEvent 时无需 return，
        # Python 隐式返回 None（无返回值）。PyQt6 会按 void 接受。
        if self._on_close:
            self._on_close()
        super().closeEvent(ev)
        # 显式 return None 标记；不要 return super().closeEvent(ev)
        # 因为某些 sip 版本会在返回值非 None 时报 sipBadCatcherResult。
        return None
```

**与 chat/dialog_window.py 的差异**：
- 数据源：claude CLI 子进程 vs Anthropic API
- 输入语义：用户文本 → stdin JSON 消息（CLI runner.write）vs Anthropic `messages.create()`
- 头部状态条：纯显示 ameath 当前屏相位，不显示 chat API 的 stream 用量
- phase 计算：`main.py._cc_poll` 单一权威（双调度会引发一致性问题），CCDialog 只显示
- 多选/权限弹窗：复用 `permission_dialog.ask` + `cc_question_dialog.ask_choice`

### 3.11 现有 xterm-watcher 代码去留

**用户决策 #10：保留 xterm-watcher 代码，注释掉 main.py 里的引用即可，不删除**。

具体处理：
- `src/cli/xterm_spawner.py`：**保留**（文件不动）
- `src/utils/x11_title_watch.py`：**保留**（`phase_from_title`、`title_to_state` 不删）
- `src/aemeath/main.py` 改造 `_start_cc` 时：
  - 顶部 `from cli.xterm_spawner import XtermSpawner` 与 `from utils.x11_title_watch import X11TitleWatcher, phase_from_title` → **注释掉**（不是删）
  - `self.xterm_spawner`、`self.title_watcher` 字段定义保留但加注释 `"""deprecated (dev-doc/20 §3.11); kept for future use"""` 即可
  - `_start_cc` 内 xterm spawn 与 `_title_poll` 的代码整段注释掉，前面加：
    ```python
    # dev-doc/20 §3.11: xterm-watcher mode deprecated; kept here for
    # future re-activation if aemeath decides to delegate CC to terminal.
    # Uncomment + flip `_start_cc` entry to call this branch.
    ```
- `tests/cli/test_xterm_spawner.py`：**保留**，顶部加注释 + 用 `pytest.mark.skip(reason="...")` 跳过所有用例（用户决策 #12）。

### 3.12 测试

格式：**扩 = 已有文件 + 新增 case；新 = 新建文件。**

| 文件 | 类型 | 新增 case |
|------|------|---------|
| `tests/cli/test_runner.py` | **扩** | `test_write_sends_json_user_message`：stdin 收到 `{type:user, message:{role:user, content:...}}` |
| `tests/cli/test_question_detector.py` | **新** | `test_detect_permission_with_safe_tool` / `test_detect_choice_options_raw_is_dict_list` / `test_no_question_for_result_event` —— 全部传 `safe_tool_set` 参数（不用 settings）|
| `tests/cli/test_safe_tools.py` | **新** | `test_is_safe_tool_default_reads` / `test_is_safe_tool_extra_from_settings` / `test_is_safe_tool_write_is_false`（即使将来误配 settings 也不应允许副作用工具，#7 政策） |
| `tests/cli/test_event_mapper.py`（已存在） | **扩** | `test_phase_for_returns_phase_name_not_filename` / `test_phase_for_error_on_tool_result_is_error` / `test_phase_for_error_on_nonzero_exit` / `test_phase_label_*` |
| `tests/cli/test_permission_dialog.py` | 不变 | 已有 |
| `tests/cli/test_cc_stream_reader.py` | **扩** | `test_drain_after_completion_sends_exit_event` |
| `tests/cli/test_cc_dialog.py` | **新** | `test_handle_event_text_appends_to_browser` / `test_set_status_phase_with_phase_label` / `test_ansi_stripped` / `test_closeEvent_returns_None_sip_void_contract` |
| `tests/config/test_settings.py`（若存在） | **扩** | `test_load_settings_with_cc_section` / `test_save_round_trip_preserves_cc` |
| `tests/cli/test_xterm_spawner.py` | **保留 + skip** | 顶部加 `pytestmark = pytest.mark.skip(reason="dev-doc/20 §3.11: xterm-watcher mode deprecated; tests skipped for future re-activation")` |

跑 `pytest -q tests/` 全绿才提交。被 skip 的 xterm test 不算失败。

---

## 4. 用户复测脚本

```bash
git pull && pip install -e .

# Task A
# 右键 ameath → 看到顶层 🎵 选曲（与 🎬 动作 同行），hover 出 4 首歌

# Task B
# 1. 右键 🔌 Claude Code 任务 → 弹 CCDialog（最小实现版是 QTextBrowser dialog） + spawn plain pipe claude
# 2. 输入 "hello" → claude 收到（stream-json 格式）→ screen2 (thinking)
# 3. claude 出 'Allow Bash?' → 弹二元 Y/N 模态；点允许 → 写 'Y\n' 到 stdin
# 4. claude 出多选问题 → 弹多选按钮；点击选项 → 把选项文本写 stdin
# 5. claude 报 'Task done' / `result` 事件 → screen1 + 回到 idle
# 6. 触发出错（写 'rm /root/x'）→ screen4 + PetState.CLI_ERROR
```

---

## 5. 不在本 batch

- ANSI 颜色保留（v1 只剥离）
- CCDialog 自动补全 / 命令历史 (↑/↓)
- CCDialog 多 tab（多 session）
- `--continue` / 多 session 续接
- 安全区在 CC 内的目录限制生效（runner 已有 cwd=safe_zone，bash 类工具仍可越过——下批做 path 二次检查）
- 删除 `xterm_spawner.py`（保留不删 import 解决）

---

## 6. README 更新

### 6.1 如何加歌

在 `assets/ameath/sound/music/` 目录放入 `.mp3` 文件。右键 aemeath → 🎵 选曲 自动列出（最多 15 首，文件名 stem 当标题）。

### 6.2 如何配置 SAFE_TOOLS

`~/.config/agentferry/settings.json`：

```json
{
  ...
  "cc": {
    "safe_tools": ["Read"]
  }
}
```

> "safe_tools" 是默认白名单的**追加项**（不是替换）。默认白名单已包含 `Read / Glob / Grep / LS`。
>
> 政策：**删除 / 写入 / 复制 等任何副作用工具都不进白名单**，每次都需要用户在弹窗里点 Y/N。这是用户决策 #7 强约束。

---

## 7. 决策记录

| 选项 | 决定 | 理由 |
|------|------|------|
| PTY vs plain pipe | **plain pipe** | makocode line 976-979 用 pipe 验证可行；PTY 在我们的"自己渲染多选"场景下没收益 |
| 选曲位置 | 顶层 peer（与 动作 同级） | 用户两次明确指示 |
| 选曲扫描 | 沿用 `MusicPlayer.tracks_available()`（扫 `assets/ameath/sound/music/*.mp3`） | 拓展性已经具备；用户丢 mp3 文件就自动多一项 |
| **SAFE_TOOLS 默认值** | **`{Read, Glob, Grep, LS}`**（严格 4 项） | 用户决策 #7：只读类自动允许；**任何涉及删除/写入/复制的操作都默认要求用户确认** |
| **CcConfig dataclass** | 在 `AppSettings` 加 `cc: CcConfig`，含 `safe_tools: List[str]` | 解决 self-review #2：`settings.cc` AttributeError |
| **is_safe_tool 签名** | 提供 `is_safe_tool(name, settings)` 仍可用，但 **detect_question 实际接 (event, safe_tool_set)**；main.py `__init__` 冻结 `self._safe_tool_set` = `_DEFAULT_SAFE \| extra`，热路径不走 settings | 用户决策 #3/#14 + self-review #B |
| Permission 弹窗 | **二元 Y/N**（沿用现有 `ask()`） | 用户明确决定不提供 "总是允许"——更保守；不需要持久化 |
| 多选 UI | 模态按钮（点击而非键盘输入） | makocode `q-option-btn` 模式；用户说"普通文本框不够" |
| options_raw 形态 | **`[{label, value}, ...]` 真 dict 形态** | 用户决策 #9：保留 makocode 原状；label 显示 / value 入参 |
| **phase_for 返回** | `Optional[str]` 取相名 `"default"\|"thinking"\|"asking"\|"error"`，**不返文件名** | self-review #1：现有 `cli_screen_rotator.DEFAULT_PHASE_MAP` 的 key；rotator 内部做 phase→filename 映射 |
| **CCDialog phase 计算** | **不在内部调** `phase_for`；只暴露 `set_status_phase(phase)` 由 main.py 单一权威调 | self-review #8：避免双调度一致性问题 |
| **phase_label 函数** | 单一入口：相名 → 显示 label，CCDialog 与 cli_screen_rotator 共用 | self-review #8 派生 |
| CC 输出展示 | **本批做完整 CCDialog**（带历史 + 输入 + 状态条） | 用户批准推升至本批；不再用临时 QTextBrowser |
| CC 全功能保留 | REPL 模式（stdin 保持打开）；支持所有 claude CLI 子命令 | 用户强约束；`--input-format stream-json` 兼容 stdin JSON 消息 |
| **REPL 启动** | `_start_cc` 立即 `runner.write("简短中文问候")` 触发 REPL | 用户决策 #13：避免 stdin 空白 → claude hang |
| **复用 vs 自己写** | **直接 port / 抄** Reference/Code/makocode/{server.js, galchat.html} | 用户批复 2026-07-04 晚："所有参考代码能复用就复用，直接 copy 都可以" |
| License 处置 | MIT 项目：保留原作者 + 项目路径 header，spdx 标 GPL-3.0-or-later | 用户强约束："留下对应 License" |
| dev-doc/19 处置 | 整体废弃；以 dev-doc/20 覆盖 | PTY 假设错误；继续维护两份文档反而混乱 |
| **现有 xterm-watcher 代码** | **保留，main.py 引用注释掉**（不删），附 `dev-doc/20 §3.11` 注释；xterm test `pytest.mark.skip` 整文件 | 用户决策 #10/#12：未来可能复用 |
| **Settings 字段命名** | `settings.cc.safe_tools`（CcConfig 嵌入 AppSettings） | self-review #2 解决 |
| `ask_once_per_session` 配置 | **不实现，不文档化**（phantom feature） | 用户决策 #6：当前简单二元 Y/N 足够 |

---

## 9. License Policy（本项目 = GPL-3.0-or-later）

### 9.1 现状

| 参考项目 | License | 作者 | 主要复用文件 |
|---------|---------|------|-------------|
| makocode | **MIT** (c) 2026 liebaojun | liebaojun | `server.js`, `galchat.html` |
| ameath | **MIT** (c) 2026 sinlatansen | sinlatansen | 角色 / 状态机语义 |
| Sakura / Konqi-Pet / OpenPet / codepet / Alife / xpet | 各自 LICENSE（详见 `Reference/Code/<项目>/LICENSE`） | 各自作者 | 本批不动 |

### 9.2 复用代码 License header 模板

每个被 port 的 Python 文件**顶部**，按下列模板加 header：

```python
"""<模块一句话作用>。

Adapted from makocode/server.js (MIT, (c) 2026 liebaojun)
  Original path: Reference/Code/makocode/server.js
  Original lines: <X>–<Y>  →  See https://github.com/<原作者>/makocode

License of this file (aemeath):
  SPDX-License-Identifier: GPL-3.0-or-later
  See LICENSE in repository root.
"""
from __future__ import annotations
...
```

**MIT → GPL-3.0-or-later 是允许的**（MIT 是 permissive，可以被收进 GPL 项目，只要原 MIT 的版权声明保留）。

### 9.3 复用映射表（本批）

| 新文件 | 来源 | 端口行号 | 复用比例 |
|--------|------|---------|---------|
| `src/cli/runner.py`（扩 `_build_cmd` + `write()`） | `makocode/server.js` line 936, 998-1003, 1052 | ~30 行 port | 100% 复用对应行 |
| `src/cli/question_detector.py` | `makocode/server.js` line 1169-1197 `detectQuestion` | ~50 行 port | 100% 复用 |
| `src/cli/safe_tools.py` | `makocode/server.js` `SAFE_TOOLS` line 1178 | ~30 行 | 100%（默认白名单 + settings 扩展） |
| `src/cli/cc_question_dialog.py` | `makocode/galchat.html` `#question-overlay` + `.q-option-btn` | ~80 行 port | 结构 + 样式对应 |
| `src/cli/cc_dialog.py` | `makocode/galchat.html`（主面板布局）+ `chat/dialog_window.py` 已有结构 | ~150 行 | 布局参考；具体事件分发自写 |

### 9.4 仓库根 LICENSE

仓库根应有一个 `LICENSE` 文件含 GPL-3.0-or-later 全文，本批不写——沿用现状（如果没有，下批加上）。

### 9.5 aemeath/ 角色资源

`assets/ameath/sound/{voice,music}/*.wav|mp3` + GIF 沿用 ameath/ MIT 资源；CREATORS / README 中已标注。

---

## 10. 与之前决策的关系

- dev-doc/17 §2.2（菜单结构 + 音乐子菜单）+ dev-doc/18（GC + waiting→asking）：保留，本批仅做小补丁
- dev-doc/19：覆盖，保留历史
- 4 个 makocode 模式：**完整 port**（含 License header）+ 2 个 galchat.html 模式（多选/弹窗）+ 1 个 ameath/ 状态语义
- 现有 runner.py 已大体正确（stream-json + REPL/print 模式）；本批补 `_build_cmd` 的 input-format 和 `write()` 方法
- 现有 cc_stream_reader.py 已合理（QThread + Queue），无需改
- 现有 event_mapper.py 扩 `phase_for()`，不动 `cc_event_to_pet_state`
- 现有 cli_screen_rotator.py 不动，main.py 改 notify_phase 的触发点
- 现有 permission_dialog.py 沿用 `ask()` 二元签名（用户批准）；不提供 3 选项弹窗
- 新增 `cc_question_dialog.py`（多选按钮模态） + `question_detector.py`（detectQuestion 移植） + `safe_tools.py`（白名单配置）
- 新增 `cli/cc_dialog.py`（CCDialog widget，仿 `chat/dialog_window.py` 布局 + galchat.html 样式）

---

## 8. 与之前决策的关系

(见 §10，本节合并)
