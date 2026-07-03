# Agentferry MVP — 设计稿

- **日期**: 2026-07-03
- **作者**: Claude(MiniMax-M3)
- **状态**: 已批准(用户于 2026-07-03 复核)
- **作用范围**: MVP(Phase 1),3 周内可用;Phase 2 列出候选项
- **项目目录**: `/home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry/`

---

## 0. 一句话目标

Linux 桌面上一个透明漂浮桌宠"Aemeath" + 绑定的 Claude Code 终端。Aemeath 根据 Claude Code 状态切 8 个动画态(报错→偷笑,成功→欢呼);用户右键或点击桌宠可开独立小窗(可拖到桌面任何位置)与 Aemeath 陪聊,桌宠按 `CHARACTER.md` 人设回复。状态检测采用 **双轨**:B 主(直读 CC stdout JSON) + A 兜底(读终端标题栏正则匹配),双源取并集。

---

## 1. 架构全景

```
┌──────────────────────────────────────────────────────────────┐
│                      Linux X11 Desktop                       │
│                                                              │
│  ┌────────────────┐    IPC     ┌───────────────────────────┐ │
│  │ 桌宠 PyQt6      │  stdout   │ Claude Code 子进程         │ │
│  │ (Process A)    │◄────────►│ (Process B, 终端)          │ │
│  │ - 透明无边框    │ 事件(B主) │ 用途: 写代码/文件操作      │ │
│  │ - 8 态动效      │           │ (沉重 LLM,可调工具)        │ │
│  │ - 右键菜单      │  X11     │                            │ │
│  │ - 独立聊天框    │◄────────┤                            │ │
│  │ - 直调轻 LLM    │标题栏(A兜底)                       │
│  │                │  HTTP    └───────────────────────────┘ │
│  │                │◄───────► Anthropic-格式 API             │
│  │                │  (用现   │  Haiku-4.5 / 用户自接的兼容模型│ │
│  │                │   有Key) │  用途: 闲聊/问答(配人设)       │ │
│  └────────────────┘           └────────────────────────────── │
│         ▲                       ▲                            │
│         └─────── X11 窗口绑定 ───┘                            │
│                                                              │
│  配置 ~/config/agentferry/                                    │
│  ├─ safe_zones.json         (白名单)                         │
│  ├─ llm_settings.json       (双 LLM 配置)                     │
│  │   ├─ code_cli: claude (附 base_url/api_key/model)         │
│  │   └─ chat_api: claude-haiku-4.5 (附 base_url/api_key/...)│ │
│  ├─ CHARACTER.md            (人设:语气、口头禅、性格)        │
│  └─ memory/                 (Phase 2: 跨会话记忆)              │
└──────────────────────────────────────────────────────────────┘
```

**两个 LLM 通道**

| 通道 | 模型倾向 | 调用方式 | 何时用 | 安全机制 |
|---|---|---|---|---|
| **A 重(代码/文件,子进程)** | Claude Code / OpenCode | 子进程 CLI | 用户说"帮我修这个 bug" | 安全区白名单 + 风险二次确认弹窗 |
| **B 轻(陪聊)** | Haiku-4.5 / 用户自接兼容模型 | HTTP(Anthropic SDK) | 用户在桌宠对话框问"今天有什么梗吗" | 仅回答,系统提示里硬编码"不能写文件/跑命令/读用户文件" |

**为什么这个模型**
- 单进程桌宠 + 子进程 CLI = 隔离清晰(桌宠崩了不连累终端)
- 桌宠不实现 LLM 对话循环,只反应 CLI 状态 → MVP 砍到最少
- 双通道职责分离,**陪聊绝对不会动用户文件**(就算用户被 prompt 注入也不可能,因为通道 B 的系统提示硬性拒绝)

**Claude Code 状态检测 = 双轨**

| 轨 | 信号源 | 精度 | 实现 | 角色 |
|---|---|---|---|---|
| **B(主)** | 读 CC `stream-json` stdout JSON | 精确(thinking/tool_use/done/error) | `subprocess.Popen` + JSON 行解析 | 主控 |
| **A(兜底)** | 读 xterm 终端 OSC 0 标题栏 | 粗(正则匹配"thinking/done/error"关键词) | X11 `_NET_WM_NAME` 监听 + 标题正则 | 兜底——CC stdout 挂了仍能反应 |

两源取**并集**(任一源触发相应状态即生效)。主源失败 → 兜底接管;主源正常 → 兜底不输出矛盾信号。

---

## 2. 窗口与交互 UX

### 桌宠窗口(常态)

- 透明无边框、200~300px、置顶
- PyQt6 + QLabel 播 GIF
- 鼠标穿透默认开;hover/点击区自动关

### 触发方式

| 触发 | 行为 |
|---|---|
| **拖桌宠(左键)** | 平移 + X11 binding 同步拖绑定终端 |
| **滚轮** | 缩放 0.5x~2.0x |
| **左键短按** | 打开 chat 浮窗(独立浮动,非嵌入桌宠) |
| **右键** | 菜单浮出 |
| **悬停 >= 2s** | 桌宠上方只读气泡(预设语),3 秒自动消失 |

### 右键菜单

```
💬 打开对话
📁 安全区设置
🔌 Claude Code 任务     ← 唤起绑定的终端
───────────────────
🔊 静音
───────────────────
⚙ 设置
📋 查看日志            ← xdg-open 打开 ~/config/agentferry/chat_errors.log
───────────────────
⏻ 退出
```

### chat 浮窗(独立 widget)

- ~280x320,QTextBrowser(上)+ QLineEdit(下)
- ESC 关;Enter 发;箭头↑ 历史
- 桌宠态同步:对话中 `chat_active`,LLM 思考中 `waiting`,回复结束 `chat_active`,关闭后 `idle`

---

## 3. 桌宠状态机

### 8 态 + 切换表

> **双轨触发**:每个 CLI 态有两个触发源,B(直读 CC `stream-json` JSON,精确)为主源,A(读 xterm 标题栏 OSC 0,正则粗匹配"thinking/done/error")为兜底。两者取并集(任一触发即生效)。这保证即使 CC 协议微调或 stdout 解析挂了,标题栏信号仍能驱动桌宠。

```
                ┌──────────────────────────────┐
                │                              │
                ▼                              │
            ┌──────┐   hover>=2s      ┌──────────┐│
       ┌───►│ idle │───────────────►│hover_bub ││
       │    └──┬───┘                 └─────┬────┘│
       │       │ 点击/打开对话              │ 3s   │
       │       ▼                            ▼     │
       │  ┌────────────┐                         │
       │  │chat_active │◄─┐ 关闭对话框          │
       │  └──────┬─────┘  │                    │
       │         │ 用户发消息                   │
       │         ▼                              │
       │  ┌────────────┐ 回复结束 ◄──┐          │
       │  │  waiting   │─────────────┘          │
       │  └──────┬─────┘                       │
       │         │ 关闭对话框                   │
       │         ▼                              │
       │  ┌────────────┐                         │
       │  │   idle     │                         │
       │  └────────────┘                         │
       │                                         │
       │  并行触发链:                             │
       │                                         │
       │  ┌───────────┐ Claude "thinking"        │
       │  │cli_idle   │──────────┐               │
       │  └─────┬─────┘          ▼               │
       │        │ 启动 CC   ┌─────────────┐      │
       │        └──────────►│cli_thinking │      │
       │                      └──────┬──────┘      │
       │                             │ 输出结束    │
       │                             ▼           │
       │                      ┌─────────────┐   │
       │                      │cli_celebrate │───┘
       │                      └─────────────┘
       │
       └─ 长时无事件(>=60s) → idle
```

### 状态 → 资源 → 触发源(总表)

| 状态 | 视觉 | 资源 | 触发 |
|---|---|---|---|
| `idle` | 慢呼吸 / 眨眼 | `idle.gif` | 默认 + 各态 timeout 回落 |
| `hover_bubble` | 上方只读气泡 | QLabel PNG | hover >= 2s |
| `chat_active` | 眨眼 + 摆头 | `chat_idle.gif` | chat 打开 + 未等回复 |
| `waiting` | 思考(摸头、点手指) | `thinking.gif` | 用户发消息 + LLM 未回 |
| `cli_thinking` | 认真脸 + 盯着屏幕 | `cli_thinking.gif` | CC stdout `thinking` / `tool_use` / xterm 标题命中 "thinking" |
| `cli_celebrate` | 跳起欢呼(3-5s) | `celebrate.gif` | CC `result` 事件 / xterm 标题命中 "done" |
| `cli_error` | 难过捂脸(2s) | `sad.gif` | CC error 事件 / exit ≠ 0 / xterm 标题命中 "error" |
| `cli_long_wait` | 打哈欠 | `tired.gif` | CC >= 60s 无事件 |

### 3.1 双轨触发实现细节

```python
# src/pet/state_trigger.py
class StateTrigger:
    """并集触发:任一源给出信号 → 切状态。"""

    def __init__(self, primary: Callable, fallback: Callable):
        self.primary = primary      # 注入 CliRunnerEvents 监听
        self.fallback = fallback    # 注入 X11 TitleWatcher
        self.last_emit_per_state: dict[PetState, float] = {}

    def emit(self, new_state: PetState, source: str):
        # 防抖:同状态 1 秒内不重复切
        now = time.time()
        if self.last_emit_per_state.get(new_state, 0) > now - 1.0:
            return
        self.last_emit_per_state[new_state] = now
        log.debug(f"state={new_state} via {source}")
        self._on_state_changed(new_state, source)
```

**主源 B:stream-json 解析**(`src/cli/event_mapper.py`)
- 接 §4 的 CliRunner.stream_events yield 通道
- JSON 解析失败 → 退化为 `stdout_text`,**不上报**状态(让兜底接管)

**兜底源 A:xterm 标题栏监听**(`src/utils/x11_title_watch.py`)
```python
class X11TitleWatcher:
    """监听 xterm 子窗口 _NET_WM_NAME 属性变化"""

    PATTERNS = [
        (re.compile(r"thinking|\.\.\.|working", re.I), PetState.CLI_THINKING),
        (re.compile(r"\bdone\b|\bsuccess\b|\bcomplete\b", re.I), PetState.CLI_CELEBRATE),
        (re.compile(r"\berror\b|\bexception\b|\bfailed\b", re.I), PetState.CLI_ERROR),
    ]

    def poll(self) -> Optional[PetState]:
        title = self._get_x11_window_title(self.terminal_xid)
        if not title:
            return None
        for pat, state in self.PATTERNS:
            if pat.search(title):
                return state
        return None
```

- 每 2s 轮询一次(Settings 可调),用 `python-xlib` 读 `_NET_WM_NAME` / `WM_NAME`
- 兜底命中时**只读、不写**,不会修改终端
- 若用户用非 xterm 的终端,兜底静默失效 —— 主源仍工作
- CC 默认在标题栏写"thinking/done"等前缀(实测符合 Anthropic CLI 习惯);否则用户在 `CHARACTER.md` 配置正则模板

**为什么不并行也写 A 在主路径同样处理**
- 主源挂了(协议微调、stdout pipe 堵塞)兜底还活着
- 主源活的时候兜底不会输出矛盾信号(同状态防抖)
- 双失败 → 桌宠停在 idle,用户能立刻发现(桌宠不反应 ⇒ 检查)

### 资源来源(MVP)

- **直接复用 ameath GIF**,放 `assets/ameath/` 镜像
- 8 个状态共需资源:
  - **5 个核心 GIF**(`idle`, `chat_idle`, `thinking`, `cli_thinking`, `celebrate`)
  - 其余 3 态(`hover_bubble`: QLabel PNG,`cli_error`/`cli_long_wait`/`cli_long_wait` sad/tired)从 ameath 已有动作里挑最相近,**署名一并承接**
- **代码状态机重写**,不复抄 main.py。文件头注 `Based on ameath (MIT) by @_BLZ_, modified for Linux+PyQt6 on 2026-07-XX`

### 资源目录

```
assets/
├── ameath/                       ← 复用层
│   ├── gifs/
│   ├── fonts/
│   ├── sound/                    ← MVP 选 2-3 个
│   └── README.md                 ← @_BLZ_ 署名
└── LICENSES/
    └── ameath-ASSETS-CREDIT.md
```

项目根还需 `LICENSES/` 收其他参考项目 License,主 README "致谢" 章节列所有项目 + 作者 + 原 License。

---

## 4. Claude Code 集成 + 安全区

### 子进程编排

```python
# src/cli/runner.py
import subprocess, json, os

class ClaudeCodeRunner:
    def __init__(self, safe_zone, base_url, api_key, model):
        self.cwd = safe_zone
        self.proc = None

    def start(self):
        env = os.environ.copy()
        env["ANTHROPIC_BASE_URL"] = self.base_url
        env["ANTHROPIC_AUTH_TOKEN"] = self.api_key
        env["ANTHROPIC_MODEL"] = self.model
        self.proc = subprocess.Popen(
            ["claude", "--output-format", "stream-json",
             "--verbose", "--permission-mode", "default"],
            cwd=self.cwd, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1
        )

    def stream_events(self):
        for line in self.proc.stdout:
            try:
                yield self.normalize(json.loads(line))
            except json.JSONDecodeError:
                yield {"type": "stdout_text", "text": line.rstrip()}
```

要点:
- 强制 `cwd=safe_zone`
- `ANTHROPIC_*` 环境变量对接 CC Switch 风格的 base_url 路由
- `stream-json` 每行一个 JSON 事件

### 事件映射

```python
# src/cli/event_mapper.py
CC_EVENT_TO_STATE = {
    "thinking":      PetState.CLI_THINKING,
    "tool_use":      PetState.CLI_THINKING,
    "content_delta": PetState.CLI_THINKING,
    "result":        PetState.CLI_CELEBRATE,
    "error":         PetState.CLI_ERROR,
    "permission_ask": PetState.WAITING,
}
```

### 风险二次确认

CC 自带 `--permission-mode default` 已弹一次。桌宠**额外加一层**拦截:

| 操作 | 桌宠二次确认 | 备注 |
|---|---|---|
| 只读(grep/find/cat) | 否 | 无副作用 |
| 文件写/改/创建 | **是** | CLAUDE.md 硬要求 |
| 文件删/`rm` | **是** + 红字 | 不可逆 |
| 跑 shell 命令 | **是** | 副作用 |
| 安装包/改 `~/.bashrc` | **是** | 改全局 |
| Git commit/push | **是** | 与外部耦合 |

二次确认 UI(QMessageBox):

```
┌─────────────────────────────────────┐
│ ⚠ 桌宠请求确认(Claude Code)        │
├─────────────────────────────────────┤
│ Claude Code 想写文件:                │
│   /home/me/projects/foo/src/x.py    │
│ 是否允许?                            │
│                                     │
│   ☐ 记住本次会话的选择              │
│                                     │
│   [取消]  [允许]                    │
└─────────────────────────────────────┘
```

### 安全区

```json
// ~/.config/agentferry/safe_zones.json
[
  { "name": "日常项目",  "path": "/home/me/projects", "default": true },
  { "name": "实验沙箱",  "path": "/home/me/sandbox" }
]
```

- 首次启动 wizard 选区
- 子进程 `cwd=safe_zone`
- 越界 → `pathlib.Path.is_relative_to()` 检查 → 拒绝 + 桌宠拒动 + CC 取消
- **绝对不要用 `str.startswith()`**(会被 `../` 绕过)

### CLIRunner 抽象(OpenCode 预留)

```python
class CLIRunner(ABC):
    @abstractmethod
    def stream_events(self): ...
    def stop(self): ...

class ClaudeCodeRunner(CLIRunner): ...
# Phase 2:
# class OpenCodeRunner(CLIRunner): ...
```

---

## 5. 陪聊子系统

### 触发与 UX

| 触发 | 行为 |
|---|---|
| idle 状态左键短按(<200ms 不算拖) | 弹 chat 浮窗 |
| 右键菜单 "💬 打开对话" | 同上 |
| 关 chat(X / Esc) | 回 idle |
| Enter 发消息 | 发到轻通道 LLM |
| 流式回复中再发 | 入队,回复完接发(防 race) |

### ChatRunner

```python
# src/chat/runner.py
class ChatRunner:
    def __init__(self, base_url, api_key, model, character):
        self.client = anthropic.Anthropic(base_url=base_url, api_key=api_key)
        self.model = model
        self.system = character.build_system_prompt()
        self.messages = []
        # Phase 2: self.session_summary = ""

    def stream_reply(self, user_text):
        try:
            self.messages.append({"role": "user", "content": user_text})
            with self.client.messages.stream(
                model=self.model,
                max_tokens=300,
                system=self.system,
                messages=self.messages
            ) as stream:
                buf = ""
                for delta in stream.text_stream:
                    buf += delta
                    yield {"type": "delta", "text": delta}
                self.messages.append({"role": "assistant", "content": buf})
                yield {"type": "done", "text": buf}
        except anthropic.APIError as e:
            log_chat_error(e)  # → chat_errors.log
            yield {"type": "error", "text": ERROR_FALLBACK_PHRASE}

ERROR_FALLBACK_PHRASE = "抱歉我的语音交互功能现在又死掉了呢"
```

设计要点:
- `max_tokens=300`:聊天问简单问题,限上限
- 系统提示硬编码**禁止** tool_use / 文件操作 / 命令执行
- 历史窗口:滚动 20 条
- 错误一律兜底台词 + log

### CHARACTER.md

```markdown
# 桌宠人设

## 基本
- 名字: Aemeath(用户钦定)
- 物种: 电子幽灵
- 形象: 来源 ameath 爱弥斯(@_BLZ_)

## 性格
- 调皮、爱吐槽、偶尔认真
- 用户报错时偷笑
- 成功时蹦 "Cialo~♪" 之类

## 语气
- 中日混合(口头禅: 猫叫 / Ciallo / Cyan)
- 句子短,不堆术语
- 不自承"我是 AI"

## 行为约束(系统提示里硬写)
- 不读用户文件
- 不跑 shell 命令
- 不改任何设置
- 不知道的事说"唔...不太确定"
- 错误一律回复兜底语

## 例台词
| 场景 | 回复 |
|---|---|
| 招呼 | "嗯哼~找我有事喵?" |
| 报成功 | "搞定了是吧!Ciallo~♪" |
| 报错 | "诶诶诶,又炸了?" |
| 错误兜底 | "抱歉我的语音交互功能现在又死掉了呢" |
```

运行时 `character.build_system_prompt()` 转 system prompt,支持 `{user_name}` 等模板变量。

### 陪聊 LLM 配置

`~/.config/agentferry/llm_settings.json`:

```json
{
  "code_cli": {
    "provider": "claude-code",
    "base_url": "https://api.anthropic.com",
    "api_key": "sk-...",
    "model": "claude-sonnet-5"
  },
  "chat_api": {
    "base_url": "https://api.anthropic.com",
    "api_key": "sk-...",
    "model": "claude-haiku-4-5-20251001"
  }
}
```

用户用 CC Switch 的话,陪聊的 base_url/api_key/model 直接照抄过来即可。

### 错误日志

`~/config/agentferry/chat_errors.log` —— 每次失败的 `exc_type` / `exc_msg` / 请求时间戳。右键菜单 "📋 查看日志" 用 `xdg-open` 打开。

---

## 6. Phase 划分

### Phase 1 / MVP(目标:3 周内可用)

**功能范围**

| 模块 | 必做 | 不做 |
|---|---|---|
| 桌宠窗口 | 透明/穿透/拖/缩 + 8 态动效 | 物理、粒子、语音播报 |
| ameath 资源 | **5 核心 GIF**(`idle/chat_idle/thinking/cli_thinking/celebrate`,其余 3 态 sad/tired/hover_bubble 复用相近帧或新加)+ 1 字体 + 1-2 声音 | 全套 voice |
| 状态机 | 8 态齐全、稳定 | 复杂情绪叠加 |
| CC 集成 | spawn + stream-json 解析 + 二次确认 | OpenCode |
| 安全区 | wizard + 白名单 + 越界拒 | 多用户、云同步 |
| 陪聊 | chat 浮窗 + 流式回复 + CHARACTER + 兜底 + log | 跨会话记忆、UI 切模型 |
| 右键菜单 | 8 项基本 | 切换形象、插件、主题 |
| 终端绑定 | X11 `transient_for` | 嵌入式终端 |
| 打包 | `.deb` + `.AppImage` | Flatpak 仓库 |

**时间估算**

| 任务 | 估时 |
|---|---|
| 窗口基础(透明/穿透/拖/缩) | 3 天 |
| 状态机 + 5 核心 GIF(其余 3 态复用/补帧)接入 | 2 天 |
| CC CLI 子进程 + 事件解析(B 主) | 3 天 |
| 安全区 wizard + 检查 | 2 天 |
| 二次确认弹窗 | 1 天 |
| 陪聊 chat 浮窗 + LLM 调用 | 3 天 |
| CHARACTER.md + 兜底 + log | 1 天 |
| 右键菜单 + 托盘 | 1 天 |
| X11 transient_for 绑定 + 标题栏兜底监听(A) | 2 天 |
| 打包 .deb + .AppImage | 2 天 |
| **合计** | **~3 周** |

### Phase 2 候选项(Phase 1 跑通再定)

1. 嵌入式终端:外部 gnome-terminal → QTermWidget/QProcess 绑 VTE
2. OpenCode Runner 补完
3. 跨会话陪聊记忆(memory/ + 向量库摘要)
4. 养成系统(codepet 思路)
5. 多桌宠形象包 + 选择 UI
6. Flatpak 仓库分发

---

## 7. 项目工作流

### 目录约定

```
Desktop_Agentferry/
├── src/
│   ├── pet/                      ← 桌宠 UI / 状态机
│   ├── cli/                      ← Claude Code / OpenCode runner
│   ├── chat/                     ← 陪聊
│   ├── llm/                      ← LLM 客户端抽象
│   ├── config/                   ← 配置 / wizard
│   └── utils/                    ← log / X11 binding / errors
├── dev-doc/                      ← Rule 6 强制
│   ├── 1-3-*.md
│   ├── 3-design-agentferry-mvp-2026-07-03.md   ← 本文件
│   ├── 4-plan-*-YYYY-MM-DD.md
│   ├── 5-debug-*.md
│   └── references.json           ← Rule 7
├── Reference/                    ← 只读
│   ├── Code/
│   └── File/
├── assets/ameath/                ← 复用 + 署名
├── CHARACTER.md
├── LICENSE                       ← GPL-3.0
├── LICENSES/
├── README.md                     ← 含"致谢"
├── pyproject.toml
├── requirements.txt
└── justfile
```

### dev-doc 命名(action ∈ research / design / plan / debug / decision)

例:
- `1-research-state-machine-2026-07-03.md`
- `2-research-claude-code-streamjson-2026-07-03.md`
- `3-design-agentferry-mvp-2026-07-03.md`(本文件)
- `4-plan-phase1-mvp-2026-07-04.md`(writing-plans 产物)
- `5-debug-qt6-transparency-2026-07-XX.md`(Rule 6.1 触发)

### references.json(Rule 7)

```json
{
  "updated": "2026-07-03",
  "entries": [
    {
      "id": "ameath-main",
      "type": "code",
      "path": "Reference/Code/ameath/main.py",
      "url": "https://github.com/...",
      "license": "MIT + 资源署名 @_BLZ_",
      "key_points": [
        "Pillow + pystray 极简桌宠",
        "状态机:idle/walk/sleep",
        "鼠标穿透用 PyQt5 setWindowFlags(Qt.SubWindow)"
      ],
      "used_in": ["src/pet/window.py", "src/pet/state_machine.py"]
    }
  ]
}
```

### 测试与验证

- 每模块先写 `main()` 用法示例,再补 pytest
- 关键模块必须有集成测试:
  - 状态机:给定 `(state, event)` → 期望新 state(全枚举)
  - 事件映射:喂假 CC JSON 流 → 期望桌宠态序列
  - 安全区:`Path("/foo/../bar/etc")` 必拒
  - 错误兜底:Anthropic 抛错 → 返回"死掉了呢"
- **verify-before-complete**:每里程碑完成后先跑测试看绿再宣称完成

### 停止条件(Rule 8)

- 同一方法连续 5 报错 → 立即退自动模式 + `5-debug-*.md` + 等用户确认
- 报告含:方法 + N 次尝试 + 各次错处 + 根因猜想 + 下一步建议

---

## 8. 风险与缓解

| 风险 | 概率 | 影响 | 缓解 |
|---|---|---|---|
| PyQt6 在 Wayland 下鼠标穿透不稳 | 中 | 中 | 默认 X11;Wayland wlr-layer-shell 备选(Phase 2) |
| Claude Code stream-json 协议小幅变动 | 中 | 高 | 解析层容错,非 JSON 行作为 `stdout_text` 透传;事件映射单测 |
| 用户 API Key 错或限速 | 高 | 中 | 错误一律兜底 + log;预留切模型 UI |
| ameath GIF 帧过少 | 中 | 低 | 缺帧从 ameath 已有动作里挑相近,放 `assets/ameath/extra/`,署名承接 |
| 二次确认弹窗骚扰用户 | 中 | 高 | 勾选"记住本次会话选择";智能归类(连续 grep 只确认一次) |

---

## 9. 决策记录

| # | 决策 | 替代 | 理由 |
|---|---|---|---|
| 1 | Python + PyQt6 | Tauri / Electron | Konqi-Pet/ameath 范本;VTE 可嵌;Qt6 现代 |
| 2 | 双窗口(Phase 1),桌宠 + 外部终端 | 一体窗口内嵌终端(Phase 2 候选项) | 见 §6 — 风险曲线正,先 MVP 再迭代 |
| 3 | 桌宠反应源 = **双轨**:B 主(直读 CLI stdout JSON)+ A 兜底(终端标题栏正则) | 纯 A(终端 ANSI 解析) / 纯 B(主) | 用户确认要"充分保险"——主源挂掉时仍能反应;兜底走标题栏廉价实现,不写完整 ANSI 解析器 |
| 4 | 复用 ameath GIF + 署名 | 自己 AI 生成形象 | 用户授权,省 MVP 1-2 周 |
| 5 | 陪聊 LLM 走 Anthropic SDK + 用户 CC Switch 配置 | 本地 ollama / 硬编码模型 | 用户接受联网 + CC Switch 已有兼容 key |
| 6 | 风险操作 CC 自带确认 + 桌宠二次确认 | 只靠 CC 自带 | CLAUDE.md 硬要求 |
| 7 | 安全区白名单用 `pathlib.is_relative_to` | `str.startswith` | 防 `../` 绕过 |
| 8 | GPL-3.0 协议 | MIT/Apache | 与多数参考项目兼容,鼓励传染开源 |
| 9 | 桌宠名字 = **Aemeath**(双 e) | 灵梦/柚子/其他 | 用户钦定 |
| 10 | 陪聊 LLM 在 Claude API 报错/限速时走兜底台词 + 写 chat_errors.log,不暴露原始异常 | 弹窗原始错误给用户 | 用户"任何报错都要返回设定好的台词"指令 |
| 11 | 终端绑定支持 X11 `_NET_WM_NAME` 监听(标题栏正则匹配) | 仅依赖主源 B | 用户要求"充分保险";双重失败时桌宠停在 idle,用户立刻察觉 |

---

*结束。准备进入实施计划阶段(writing-plans)。*
