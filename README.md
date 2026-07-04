# Aemeath

> Linux 平台智能 AI 桌宠 —— 透明漂浮、爱弥斯形象；随 Claude Code 状态自动切 8 个动画态；右键开独立小窗聊天。GPL 开源。

详细设计见 [`dev-doc/3-design-agentferry-mvp-2026-07-03.md`](dev-doc/3-design-agentferry-mvp-2026-07-03.md)。
形象人设见 [`CHARACTER.md`](CHARACTER.md)。开发约束见 [`CLAUDE.md`](CLAUDE.md) + [`Agent Rules.txt`](Agent Rules.txt)。

---

## 目录

- [1. 系统要求](#1-系统要求)
- [2. 快速开始](#2-快速开始-5-步)
- [3. 配置文件](#3-配置文件)
- [4. 跑桌宠](#4-跑桌宠)
- [5. 跑测试](#5-跑测试)
- [6. 常用 just 任务](#6-常用-just-任务)
- [7. 打包发布](#7-打包发布)
- [8. 目录结构](#8-目录结构)
- [9. 参考项目致谢](#9-参考项目致谢)
- [10. License](#10-license)
- [11. 排错](#11-排错)
- [12. 路线图](#12-路线图)

---

## 1. 系统要求

| 项目 | 版本 / 说明 |
|------|------------|
| OS | Ubuntu 22.04 LTS（其他 Debian 系发行版类似） |
| 桌面 | **X11** 优先（Wayland 实验性，未必能完整支持） |
| Python | **3.11+** |
| Claude Code CLI | **必装**（用于编程会话，apt 不带） —— [安装入口](https://docs.claude.com/en/docs/claude-code) |
| OpenCode CLI | 可选（替代 Claude Code） —— [安装入口](https://opencode.ai) |
| 显存 | ≥ 4 GB 建议 |

### 1.1 系统包（PyQt6 xcb 后端必装）

```bash
sudo apt update
sudo apt install -y \
    libxcb-cursor0 libxcb-cursor-dev \
    libxcb-icccm4 libxcb-icccm4-dev \
    libxcb-keysyms1 libxcb-keysyms1-dev \
    libxcb-image0 libxcb-image0-dev \
    libxcb-randr0 libxcb-randr0-dev \
    libxcb-render-util0 libxcb-render-util0-dev \
    libxcb-shape0 libxcb-shape0-dev \
    libxcb-xfixes0 libxcb-xfixes0-dev \
    libxcb-xkb1 libxcb-xkb-dev
```

**这是必需步骤**。`pip install` 解决不了 —— `libxcb-cursor0` 是 Qt 6.5+ xcb 平台插件的硬依赖，缺少时会出现：

```
qt.qpa.plugin: From 6.5.0, xcb-cursor0 or libxcb-cursor0 is needed to load the Qt xcb platform plugin.
qt.qpa.plugin: Could not load the Qt platform plugin "xcb" in "" even though it was found.
已中止 (核心已转储)
```

无桌面环境（SSH / 服务器）请看 [§11.3](#113-headless无桌面模式)。

### 1.2 `just` 命令运行器（可选）

本项目用 [just](https://github.com/casey/just) 简化命令。**没有它也能跑** —— 直接执行 `justfile` 里的等价命令即可（见 [§6](#6-常用-just-任务)对照表）。

```bash
# 方法 A：cargo（推荐，会装到 ~/.cargo/bin）
cargo install just

# 方法 B：apt（Ubuntu 24.04+ 系统包）
sudo apt install just

# 验证
just --version
```

---

## 2. 快速开始（5 步）

```bash
# ① 装系统包（见 §1.1）
sudo apt install -y libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-image0 libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xfixes0 libxcb-xkb1

# ② 装 Claude Code CLI（见 https://docs.claude.com/en/docs/claude-code）

# ③ 克隆 + 装 Python 包（开发者模式，会建 .pth 文件指向 src/）
git clone <repo-url> Desktop_Agentferry && cd Desktop_Agentferry
pip install -e ".[dev]"

# ④ 准备配置（首次）
cp safe_zones.example.json ~/config/agentferry/safe_zones.json
# 编辑文件，填入你的项目目录白名单和 API key

# ⑤ 跑起来
just run            # 或：python -m aemeath.main
```

如使用 OpenCode 替代 Claude Code，请把 [§4.2](#42-选择-llm-后端) 切到 `opencode`。

---

## 3. 配置文件

Aemeath 在首次运行读 `~/.config/agentferry/` 下文件：

| 文件 | 必填 | 作用 |
|------|------|------|
| `safe_zones.json` | ✅ | 白名单目录 + LLM 配置（见 [`safe_zones.example.json`](safe_zones.example.json)） |
| `CHARACTER.md` | ✅ | 桌宠人设（语气、口头禅、性格）—— 已内置于 [`CHARACTER.md`](CHARACTER.md) |

最小 `safe_zones.json` 示例：

```json
{
  "code_cli": {
    "base_url": "https://api.anthropic.com",
    "api_key": "sk-ant-...（你的 Anthropic key）",
    "model": "claude-sonnet-5"
  },
  "chat_api": {
    "base_url": "https://api.anthropic.com",
    "api_key": "sk-ant-...（同上）",
    "model": "claude-haiku-4-5-20251001"
  },
  "safe_zones": [
    {"name": "projects", "path": "/home/<你>/projects", "default": true}
  ]
}
```

> 安全约束：Aemeath **只能**读写 `safe_zones[].path` 内的文件。越界一律拒绝 + 写文件/删文件/跑命令一律弹窗确认（§11 排错也提到）。

---

## 4. 跑桌宠

### 4.1 启动

```bash
just run                                              # 等价于：python -m aemeath.main
# 或直接用 entry point：
aemeath
```

启动后你会看到：
- 桌面右上角（或你之前拖到的位置）透明无边框的桌宠
- 待机 `idle1~idle4.gif` 随机循环
- 右键 → 开聊天小窗 / 隐藏 / 设置 / 退出

### 4.2 选择 LLM 后端

默认用 Claude Code CLI。如需用 OpenCode：

```bash
# 在 ~/.config/agentferry/safe_zones.json 加
# "code_cli": { "backend": "opencode", ... }
```

### 4.3 与 Claude Code 联动

Aemeath 通过双轨信号检测 Claude Code 状态：
- **B 主**：直读 CC 子进程 stdout JSON
- **A 兜底**：读终端窗口标题正则（X11 `XSelectInput`）

双源取并集后送入 8 态状态机 → 桌宠切 GIF。你看到的：
- CC 开始思考 → `thinking.gif`（打滚思考）
- CC 写文件 → `screen*.gif`（盯屏幕）
- CC 报错 → `ameath.gif`（偷笑）
- CC 完成 → `celebrate.gif`（欢呼）

---

## 5. 跑测试

```bash
just test                                              # 默认包含 GUI 测试（要 X11 / Wayland）
just test-qt                                           # 用 offscreen 跑（服务器/CI 友好）
```

等价命令：

```bash
pytest                                                 # 普通
QT_QPA_PLATFORM=offscreen pytest                       # headless
```

测试覆盖：
- `tests/test_smoke.py` —— 最小烟囱测试
- `tests/test_integration.py` —— 端到端（PyQt6 + 状态机 + 假 CC runner）
- `tests/pet/` —— 8 态状态机 + 触发逻辑
- `tests/cli/` —— Claude Code 子进程封装、事件映射、权限弹窗
- `tests/chat/` —— 独立聊天小窗
- `tests/utils/` —— 配置、日志、安全区

---

## 6. 常用 just 任务

| just | 等价命令 | 用途 |
|------|---------|------|
| `just install` | `pip install -e ".[dev]"` | 开发装包 |
| `just run` | `python -m aemeath.main` | 跑桌宠 |
| `just test` | `pytest` | 跑测试（带 GUI） |
| `just test-qt` | `QT_QPA_PLATFORM=offscreen pytest` | 跑测试（headless） |
| `just fmt` | `python -m isort src tests` | 格式化 import |
| `just lint` | `python -m flake8 src tests` | Lint |

---

## 7. 打包发布

```bash
bash packaging/build.sh                                # 在 dist/ 下出 .whl + tar.gz
pip install dist/aemeath-0.1.0-*.whl                   # 用户侧装
```

Phase 2 会加 PyInstaller 单文件可执行（见 [`dev-doc/3-design-agentferry-mvp-2026-07-03.md`](dev-doc/3-design-agentferry-mvp-2026-07-03.md)）。

---

## 8. 目录结构

```
Desktop_Agentferry/
├── Agent Rules.txt            ← 项目宪法（最高指令）
├── CLAUDE.md                  ← Claude agent 手册
├── README.md                  ← 你正在读的文件
├── pyproject.toml             ← 打包 + entry point
├── justfile                   ← 任务流（替代 make/Makefile）
├── requirements.txt           ← pip 依赖清单（镜像 pyproject.toml）
├── Aemeath.desktop            ← XDG 桌面条目
├── LICENSE                    ← GPL-3.0-or-later
├── LICENSES/                  ← 参考项目许可证全文
│   └── ameath-ASSETS-CREDIT.md
├── assets/                    ← 图片、动画等静态资源
│   └── ameath/                ← ⭐ 从 ameath 项目借的 MIT 资产（见 §9）
│       ├── README.md
│       └── gifs/              ← 桌宠动画源（10 个 GIF）
├── src/                       ← **所有 Python 代码（Rule 8）**
│   ├── aemeath/               ← 入口包（含 __init__ shim + main.py）
│   ├── pet/                   ← 桌宠层（PyQt6 窗口 + 8 态状态机 + 触发）
│   ├── chat/                  ← 独立聊天小窗 + 直调轻 LLM
│   ├── cli/                   ← Claude Code / OpenCode CLI 子进程封装
│   ├── llm/                   ← Anthropic 兼容 API 客户端
│   ├── config/                ← 配置加载 + 安全区解析
│   └── utils/                 ← 日志、其他工具
├── tests/                     ← 单元 + 集成测试（pytest）
├── dev-doc/                   ← 开发文档（设计、调研、决策记录）
├── Reference/                 ← 只读参考项目（§9）
│   ├── Code/                  ← 8 个开源参考项目
│   └── File/                  ← 占位（PDF/文档等）
├── packaging/
│   └── build.sh               ← 打包脚本（setuptools + wheel）
└── safe_zones.example.json    ← 配置文件样例
```

---

## 9. 参考项目致谢

Aemeath 不是从零造的车轮 —— 站在以下项目肩膀上（按本项目借鉴程度排序）：

| 项目 | 借鉴 | License | 文件位置 |
|------|------|---------|---------|
| **ameath**（@_BLZ_） | 桌宠形象 + GIF 动画 | MIT | [`assets/ameath/`](assets/ameath/) |
| **makocode** | Claude Code 子进程集成模式 + 风险操作确认 | MIT | `Reference/Code/makocode/` |
| **Sakura** | 主动感知 + 插件 + 记忆 | MIT | `Reference/Code/Sakura/` |
| **OpenPet** | Agent → Pet 控制 API | GPL-3.0 | `Reference/Code/OpenPet/` |
| **Konqi-Pet** | Linux 原生桌宠范本 | MIT | `Reference/Code/Konqi-Pet/` |
| **codepet** | 开发者养成机制 | Apache-2.0 | `Reference/Code/codepet/` |
| **Alife** | 插件热重载 + token 节省 | AGPL-3.0 | `Reference/Code/Alife/` |
| **xpet** | 极简 C 范本 | GPL-3.0 | `Reference/Code/xpet/` |

每个项目在 `LICENSES/` 下都有完整许可证文本 + 必要的署名说明。
本项目自产代码部分协议为 **GPL-3.0-or-later**；借来的资产和参考代码各自保持原有协议不变。

---

## 10. License

- **自产代码**：[GPL-3.0-or-later](LICENSE)
- **资产**：MIT（借自 ameath 项目，详见 [`assets/ameath/README.md`](assets/ameath/README.md) + [`LICENSES/ameath-ASSETS-CREDIT.md`](LICENSES/ameath-ASSETS-CREDIT.md)）
- **参考项目**：见 §9，每项原有协议

---

## 11. 排错

### 11.1 `aemeath` 命令报 `No module named 'src'`

**原因**：手动 `pip install` 没走 `[project.scripts]`，或装到了不同 venv。

**修法**：见 [`dev-doc/5-docs-xcb-and-readme-2026-07-04.md`](dev-doc/5-docs-xcb-and-readme-2026-07-04.md) 或重装：

```bash
pip uninstall aemeath -y
pip install -e ".[dev]"
which aemeath                                         # 应指向当前 venv
aemeath --help
```

### 11.2 启动崩溃 `qt.qpa.plugin: Could not load the Qt platform plugin "xcb"`

**原因**：缺 `libxcb-cursor0` 等系统包（PyQt6 6.5+ 硬要求）。

**修法**：见 [§1.1](#11-系统包pyqt6-xcb-后端必装) 装齐系统包。

### 11.3 headless（无桌面）模式

SSH / 服务器 / 无 X11 环境用 offscreen 后端：

```bash
QT_QPA_PLATFORM=offscreen aemeath
# 或
QT_QPA_PLATFORM=offscreen just run
```

仅适合跑测试或开发调试；桌宠动画和窗口拖动看不到。

### 11.4 测试需要 `QApplication`

测试默认要 PyQt6。`tests/test_smoke.py` 之外的所有测试要么用 `pytest-qt` 自动处理，要么 `qt_api = "pyqt6"` 已写在 `pyproject.toml`。如还报 "no Qt platform"：

```bash
just test-qt                                          # 自动加 offscreen
```

### 11.5 桌宠不响应 Claude Code

按顺序排查：

1. CC 是否真的在跑：`ps aux | grep claude`
2. 终端窗口标题是否被 CC 改写（xshell/gnome-terminal 默认会）
3. `~/.config/agentferry/safe_zones.json` 的 `code_cli.backend` 是否填对
4. 看日志：默认 `~/.local/share/aemeath/aemeath.log`

### 11.6 写文件被拒

Aemeath 严格按白名单操作。常见原因：
- 目标路径不在 `safe_zones[].path` 之下
- 用了 `~` / `$VAR` 但解析失败 → 用绝对路径
- 想操作 `/tmp/` 或 `/etc/` —— 这些不在白名单里就**永远**不会执行

---

## 12. 常用配置

### 12.1 如何加歌（dev-doc/20 §6.1）

把 `.mp3` 文件放进 `assets/ameath/sound/music/` 目录即可。右键 aemeath →
🎵 选曲（hover 右侧展开子菜单）会自动列出（最多 15 首，文件名 stem 当标题）。

```bash
# 例：加一首《雨夜》
cp ~/Music/雨夜.mp3 assets/ameath/sound/music/

# 重启 aemeath 让 MusicPlayer 重新扫盘
aemeath
```

**子菜单结构**：
- 🎬 动作（hover → 展开固定动作选项：idle1/idle2/idle3/idle4/drag/ameath）
- 🎵 选曲（hover → 展开动态扫描的音乐文件）

子菜单按文件名升序排序；超出 15 首的部分会被截断（dev-doc/17 §2.2 硬限）。

### 12.2 配置 CC `safe_tools`（dev-doc/20 §6.2）

默认白名单严格 4 项：`{Read, Glob, Grep, LS}`。这 4 项调用时**自动允许**，不弹权限窗。

如果想额外自动允许某些只读工具（例如 `WebSearch`、`WebFetch`），编辑
`~/.config/agentferry/settings.json`：

```json
{
  ...
  "cc": {
    "safe_tools": ["WebSearch", "WebFetch"]
  }
}
```

> `safe_tools` 是默认白名单的**追加项**（不是替换）。默认白名单始终生效。

**强约束（dev-doc/20 §3.5 + user decision #7）**：任何涉及**删除 / 写入 / 复制** 等副作用的工具（`Write`、`Edit`、`Copy`、`Delete`、`Bash`、`MultiEdit`、`NotebookEdit`、`Shell`）一律**不会**进白名单，每次都弹权限窗让用户确认。这是 aemeath 的安全政策，没有"总是允许"开关。

---

## 13. 路线图

| 阶段 | 内容 | 状态 |
|------|------|------|
| **Phase 1（MVP）** | 透明桌宠 + 8 态动效 + 双轨状态检测 + 安全区 + 权限弹窗 + 独立聊天小窗 | ✅ 完成 |
| **Phase 2** | PyInstaller 单文件包 + 跨会话记忆 + 插件热重载 + 主动感知 | 📋 候选项 |
| **Phase 3** | Wayland 支持 + 多语言 + 主题 | 📋 候选项 |

详细规划见 [`dev-doc/3-design-agentferry-mvp-2026-07-03.md`](dev-doc/3-design-agentferry-mvp-2026-07-03.md)。
