# dev-doc/21 — dev-doc/20 实施 handoff（next AI 上手包）

**日期**: 2026-07-04
**承接**: dev-doc/20 v4（已通过 2 轮 self-review + 1 轮用户 triage）
**项目状态**: 在 `b5c86e4` 之后；gitStatus 仅 modified `main.py / cli/runner.py / tests/cli/test_runner.py`，新加 `dev-doc/8-debug-cc-task-no-reaction-2026-07-04.md`
**作者上下文**: 用户普通话沟通；强约束"先问后做、makocode 能 port 就 port（MIT→GPL 兼容）、需要多次确认、不能阉割 CC"

---

## 0. 上手第一步

读 `dev-doc/20-restructure-menu-pipe-cc-multichoice-2026-07-04.md` 全本。它是完整设计 + 决策记录。**本文件只列交接关键点，不复述 doc**。

---

## 1. 项目位置与关键文件

```
项目根: /home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry
CLAUDE.md → 必须先读（项目宪法）
Agent Rules.txt → 必须先读（9 条）
pyproject.toml / setup.py → editable install (`pip install -e .`)
```

**已存在相关文件**（动之前先 ls 看一眼）：
- `src/cli/runner.py`：ClaudeCodeRunner 已有 stream-json + REPL/print 模式；只缺 `--input-format stream-json` flag 和 `write()` 方法
- `src/cli/event_mapper.py`：已有 cc_event_to_pet_state；要扩 `phase_for()` + 新增 `phase_label()`
- `src/cli/cc_stream_reader.py`：QThread + Queue，已经合理，**不动**
- `src/cli/permission_dialog.py`：`ask(parent, description) -> bool` 二元，沿用
- `src/cli/xterm_spawner.py`：保留（注释掉 main.py 引用即可，不删）
- `src/utils/x11_title_watch.py`：保留
- `src/pet/cli_screen_rotator.py`：`notify_phase(phase_name)` 接 "default"/"thinking"/"asking"/"error" — **重要约定**（不是 filename）
- `src/pet/menu.py`：music_sub 已在顶层，**只改 line 83-85 的旧注释**
- `tests/pet/test_menu.py`：第 161 行测试与代码矛盾，要改写
- `tests/cli/test_runner.py`：用 `_FakePopen` 模式扩，可作新 case 模板
- `tests/cli/test_xterm_spawner.py`：整个文件 skip
- `tests/cli/test_event_mapper.py`：已存在
- `assets/ameath/sound/music/*.mp3`：4 首已存在

---

## 2. 实施顺序（按依赖关系排好，按序执行）

```
1. src/config/settings.py         加 CcConfig dataclass + load_settings 兼容
2. tests/config/test_settings.py  若存在 → 扩 test_load_settings_with_cc / test_save_round_trip_preserves_cc
3. src/cli/runner.py              _build_cmd 加 --input-format；新增 is_running() + write() 方法
4. tests/cli/test_runner.py       扩：test_write_sends_json_user_message
5. src/cli/safe_tools.py          新建。_DEFAULT_SAFE = {Read,Glob,Grep,LS}；is_safe_tool(name, settings)
6. src/cli/question_detector.py   新建。detect_question(event, safe_tool_set: set) — 见 §3 关键 API
7. tests/cli/test_safe_tools.py   新建
8. tests/cli/test_question_detector.py  新建
9. src/cli/event_mapper.py        扩 phase_for(event) 返回相名 + 新增 phase_label(phase) + _PHASE_LABEL
10. tests/cli/test_event_mapper.py 扩 test_phase_for_returns_phase_name_not_filename 等
11. src/cli/cc_question_dialog.py 新建。QDialog + QButtonGroup；ask_choice(parent, text, options)
12. src/cli/cc_dialog.py          新建。完整 widget（QDialog + QTextBrowser + QLineEdit + QLabel status + handle_event + set_status_phase + closeEvent → return None）
13. tests/cli/test_cc_dialog.py   新建
14. src/aemeath/main.py           改造 __init__（加 _safe_tool_set）+ 改造 _start_cc（注释 xterm-watcher 旧代码；走 pipe + greeting + new CCDialog）；注释掉 from cli.xterm_spawner import / from utils.x11_title_watch import；保留字段加注释
15. src/pet/menu.py               line 83-85 旧注释改写
16. tests/pet/test_menu.py        line 161 测试改名 + 改断言到 m.actions() 顶层 + gc.collect()
17. tests/cli/test_xterm_spawner.py 顶部加 pytestmark = pytest.mark.skip(...)
18. README.md                      §6.1 加歌指引 + §6.2 SAFE_TOOLS 配置指引
19. 全 pytest 跑过
20. git add + commit（一个 commit 装本批次）
```

---

## 3. 关键 API / 签名（必一致，别瞎改）

```python
# cli/runner.py
class ClaudeCodeRunner:
    def _build_cmd(self) -> list[str]   # 现有，加 --input-format stream-json
    def write(self, text: str) -> None  # 新增；JSON {"type":"user","message":{...}} \n；except (BrokenPipeError, OSError, ValueError)
    def is_running(self) -> bool        # 新增；self.proc is not None and self.proc.poll() is None

# cli/safe_tools.py
_DEFAULT_SAFE: set[str] = {"Read", "Glob", "Grep", "LS"}
def is_safe_tool(name: str, settings: AppSettings) -> bool

# cli/question_detector.py
def detect_question(event: dict, safe_tool_set: set) -> Optional[dict]
# 返回 None | {"kind": "permission", "tool_name", "auto_allow", "text"}
#       | {"kind": "choice", "text", "options": [label], "options_raw": [{label, value}]}
# options_raw 真 dict 形态（不可改成 [str]）

# cli/event_mapper.py
_PHASE_KEYS = {"default", "thinking", "asking", "error"}
def phase_for(event: dict) -> Optional[str]   # None 或 上述 4 个相名之一；不返文件名
_PHASE_LABEL = {"default": "✓ Idle", "thinking": "🧠 Thinking…", "asking": "❓ Asking…", "error": "⚠ Error"}
def phase_label(phase: Optional[str]) -> str  # 相名 → label

# cli/cc_question_dialog.py
def ask_choice(parent, text, options: list[str]) -> Optional[int]

# cli/cc_dialog.py
class CCDialog(QDialog):
    def handle_event(self, raw: dict)        # 不调 phase_for；只写文本
    def set_status_phase(self, phase: str)   # 由 main.py 单向调
    # 内部必须处理 content_block_delta → {"type":"content_block_delta","delta":{"type":"text_delta","text":"..."}}
    # closeEvent 必须 return None（sip void contract）

# config/settings.py
@dataclass class CcConfig:
    safe_tools: List[str] = field(default_factory=list)
@dataclass class AppSettings:
    ...  # 加 cc: CcConfig = field(default_factory=CcConfig)
# load_settings 解构加 cc=CcConfig(**data.get("cc", {}))
# save_settings 用 asdict 已自动 OK
```

---

## 4. main.py `_start_cc` 关键流程（避免漏步）

```python
def _start_cc(self):
    zone = ...  # 取默认安全区
    if not zone or not Path(zone.path).exists(): warning return
    if self.cc_runner and self.cc_runner.is_running():   # 用 is_running 不用 proc 检查
        self._stop_cc()
        if self.cc_dialog:
            self.cc_dialog.deleteLater()                 # self-review #C
            self.cc_dialog = None
        self._transition(EVENT.CC_DONE)
        return
    self.cc_runner = ClaudeCodeRunner(zone.path, ..., prompt="")  # REPL
    self.cc_runner.start()
    self.cc_stream = CCStreamReader(self.cc_runner)
    self.cc_stream.start()
    self.cc_runner.write("你好，请简短介绍一下你能做什么，然后等我下一步指令。")  # 触发 REPL
    self.cc_dialog = CCDialog(runner=self.cc_runner, on_close=self._on_cc_dialog_closed, parent=self.window)
    self.cc_dialog.show()
    self._transition(EVENT.CC_START)
    self._schedule_cc_poll()

def _cc_poll(self):
    events = self.cc_stream.drain()
    for raw in events:
        data = raw.get("data") or {}
        if self.cc_dialog:
            self.cc_dialog.handle_event(raw)
        q = detect_question(raw, self._safe_tool_set)        # 传 set 不传 settings
        if q is not None:
            self._handle_question(q)
            continue
        phase = phase_for(raw)                              # 相名
        if phase:
            self.cli_screen_rotator.notify_phase(phase)
            if self.cc_dialog:
                self.cc_dialog.set_status_phase(phase)
        evt = cc_event_to_pet_state(data)
        if evt in (EVENT.CC_DONE, EVENT.CC_ERROR):
            self._stop_cc()
            self._transition(evt)
            return

def _on_cc_dialog_closed(self):
    if self.cc_dialog is not None:
        self.cc_dialog.deleteLater()
        self.cc_dialog = None
    self._stop_cc()
    self._transition(EVENT.CC_DONE)
```

Orchestrator `__init__` 加：

```python
from cli.safe_tools import _DEFAULT_SAFE
self._safe_tool_set: set = _DEFAULT_SAFE | set(self.settings.cc.safe_tools or [])
```

---

## 5. License 头部（每个被 port 的 Python 文件顶部都加）

```python
"""<本模块一句话作用>。

Adapted from makocode/server.js (MIT, (c) 2026 liebaojun)
  Original path: Reference/Code/makocode/server.js
  Original lines: <X>–<Y>
  See https://github.com/<原作者>/makocode (URL 实施时核实)

License of this file (aemeath):
  SPDX-License-Identifier: GPL-3.0-or-later
"""
```

runner.py 现已有 header，**只扩 _build_cmd + 加 write/is_running 时保留旧 header**。

MIT→GPL-3.0-or-later 兼容，**原 MIT 版权声明必须保留**。

---

## 6. 已知坑 / 必须避免的事

1. **绝不要在 phase_for 返回文件名（如 "screen2.gif"）**——cli_screen_rotator 接的是相名（"thinking"），rotator 内部做 phase→filename 映射。

2. **绝不要让 CCDialog 自己算 phase**——双调度会跟 main.py 不一致。CCDialog 只显示，main.py 单向调 `set_status_phase(phase)`。

3. **`safe_tools.py` 不要有 `_get_active_set()` / `load_safe_tools()` / module-global cache**——一律显式 `is_safe_tool(name, settings)`；detect_question 收 `safe_tool_set: set` 是 main.py 已经在 init 阶段冻结的。

4. **content_block_delta 必须处理**——claude 实时打字走这个事件：{"type":"content_block_delta","delta":{"type":"text_delta","text":"..."}}。不处理意味着 CCDialog 不会流式输出。

5. **closeEvent 必须 return None**（PyQt6 sip void contract）——参考 `pet/hover_bubble.py` 或 `aemeath/main.py:_on_window_enter` 现有模式。

6. **main.py `from cli.xterm_spawner import XtermSpawner` 等保留要注释掉，但 `xterm_spawner.py` 不删**——用户决策 #10，未来可能复用。

7. **`tests/cli/test_xterm_spawner.py` 整文件 skip**——加 `pytestmark = pytest.mark.skip(reason="...")`。

8. **runner.write() 改成 API**——`proc.stdin.write(line)` + `proc.stdin.flush()`；这是 text=True 模式。

9. **Greeting 必须发**——`_start_cc` 起 runner 后立即 `runner.write("你好，请简短介绍一下你能做什么，然后等我下一步指令。")`。否则 stdin 空白，claude 会 hang 或 prompt malformed。

10. **menu.py 注释**——line 83-85 那段旧注释说"appended as a second section of action submenu"是 dev-doc/17 残留，改成 "top-level peer of 🎬 动作 (hover 右侧展开, dev-doc/20 §2)"。

11. **菜单测试**——`tests/pet/test_menu.py` 第 161 行 `test_action_submenu_keeps_music_submenu_after_return` 改名 `test_top_level_menu_keeps_music_submenu_after_return`，断言改成"在 `m.actions()` 顶层找'选曲' + gc.collect() 后还在"。

12. **PyQt6 widget 引用清理**——xterm-spawner 字段、`cc_dialog` 等 QObject 引用，关掉时调 `deleteLater()` + `= None`。

---

## 7. 完成后用户复测脚本（写进 README 或单独）

```
# Task A
右键 ameath → 看到顶层 🎵 选曲（与 🎬 动作 同行），hover 出 4 首歌

# Task B
1. 右键 🔌 Claude Code 任务 → 弹 CCDialog + spawn plain pipe claude
2. CCDialog 看到 ameath 的开场问候（auto-injected）
3. claude 回应实时打字（content_block_delta 流式）
4. 输入 "hello" → claude 收到 stream-json 格式 → screen2
5. claude 出 'Allow Bash?' → 弹二元 Y/N → 点允许 → 写 'Y\n' 到 stdin
6. claude 出多选问题 → 弹多选按钮 → 点击选项 → 写对应 value 到 stdin
7. claude 报 'Task done' / result 事件 → screen1 + 回到 idle
8. 触发出错（写 'rm /root/x'）→ screen4 + PetState.CLI_ERROR
```

---

## 8. 风险与降级

- **大文件改造**：本批改 7 文件 + 加 5 文件。一致性问题可能在新写代码与现有 `cli_screen_rotator.py` / `state_machine.py` 接口对接处。
- **PyQt6 死锁风险**：CCDialog 是 modal 弹窗；amouth 弹它时 main loop 仍要跑（CC stream reader 是 QThread 已独立）。
- **stdio 跨平台**：plan 假设 Linux；Windows 兼容性另行考虑（项目约束本就不支持 Windows）。
- **CC CLI 真实行为**：本 doc 写法基于 makocode 验证 + Claude Code 公开 stream-json 协议。如果实跑发现某事件结构不同（例如 `message.content` 是 dict 而不是 list），问用户，不要假设。

---

## 9. 不要陷入的死胡同

- 不要扩 xterm-watcher（已废弃）
- 不要在 dev-doc/20 之外"扩展需求"——遇到需求不确定，问用户
- 不要给 CC 加 tab / autocomplete / history（§5 不在本批）
- 不要保留"总是允许"按钮（用户决策 #4，3 选项也禁止）
- 不要给 SAFE_TOOLS 加 Write/Copy/Edit（用户决策 #7，副作用一律弹窗）
- 不要 motion-mode 的 PTY（已 switch 到 plain pipe）

---

## 10. 用户沟通风格（重要）

- 中文交流（除非用户切英文）
- "说重点"，列表、代码块
- "你需要先咨询我的意见"——遇到不可逆 / 第三方选择，先问
- "我的回答也可能出错，所以可能需要多次确认"——你也要复核用户的需求，不要盲信
- 用户信任前提：每个决定都能回答"为什么"（Agent Rules Rule 3）
- 5 个连续错就停 + 写 debug 报告 + 等人工（Rule 8）

---

## 11. 兜底信息

- 项目主页参考：`Reference/Code/README.md` §3 "我要做 X，先看 Y" 检索表
- makocode 模式参考：`Reference/Code/makocode/server.js`（1292 行）+ `Reference/Code/makocode/galchat.html`（4186 行）
- ameath 角色资源：`assets/ameath/{sound,gifs}/` — MIT 资源已部署
- 用户历史：多次用 AskUserQuestion 决策、派过 implementer 子 agent（被自己叫停 1 次）、重视逐轮反馈
- 决策记录：dev-doc/17 → 18 → 19（部分废） → **20（实施中）** → 21（本文件）
- 之前的 bug memory：参考 `.superpowers` 外的 `MEMORY.md`（用户 home/）

---

**实施完成 → 跑全 pytest → git add -A + commit "implement dev-doc/20: ..." → 把复测脚本链接发给用户。**
