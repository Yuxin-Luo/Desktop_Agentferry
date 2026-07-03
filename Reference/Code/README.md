# Agentferry / Amearth Agent — 参考代码库

> **目标**：开发一个可以在 **Linux** 上运行的智能 AI 桌宠。
> 形象参考 `ameath`；形态不追求 Galgame 大窗口，而是 **桌宠 + 下方文本框/终端** 的轻量级方案，桌宠趴在终端上做动作、表情，与用户进行交互。
>
> **使用政策（重要，请所有 agent 遵守）**：
> - ✅ **可以直接复制/修改/fork 这些参考项目的代码**。本项目计划采用 **GPL 协议** 开源，与多数参考项目兼容。
> - ✅ **可以直接使用这些开源作者提供的资源**（立绘、动画、字体、语音等）。每使用一份，**必须在最终项目里附上原作者署名与对应 License 文件**。
> - ⚠️ 资源中可能涉及第三方版权（如 `makocode` 引用了柚子社的素材）——本项目维护者会自行处理，agent 不必担心，但**绝不能删除原作者的版权声明**。

---

## 1. 项目目标（Agentferry / Amearth Agent 是什么）

一个常驻 Linux 桌面的智能 AI 桌宠，它要能做四件事：

| # | 能力 | 描述 |
|---|------|------|
| 1 | **陪伴互动** | 桌宠有自己的形象、动画状态机、鼠标跟随、随机休息。参考 `ameath`、`Konqi-Pet`。 |
| 2 | **本地文件操作** | 可读/写/整理本机文件，但 **必须限制在用户预先指定的安全区域（白名单文件夹）**。 |
| 3 | **编程辅助** | 接入 **Claude Code** / **OpenCode** 等编程 CLI 工具，让桌宠可以替用户写代码。 |
| 4 | **风险确认** | 凡是"可能产生副作用"的操作（写文件、删文件、跑命令、安装包、改配置等），**必须先弹窗询问用户意见**才执行。范本来自 `makocode` 与 `Sakura` 的权限确认面板。 |

### 1.1 关键设计约束

- **平台**：Linux（X11 / Wayland），不要求兼容 Windows / macOS。
- **形态**：轻量级 —— 桌宠叠在一个小文本框或终端上，桌宠用动作/表情回应终端里的内容。**不做** Galgame 风格的 110 张立绘 + 30 首 BGM。
- **安全**：文件操作有"安全区域"白名单，越界直接拒绝；风险操作走"用户确认"流程。**这两条是硬性要求**，任何方案都要满足。
- **LLM 接入**：参考 `makocode` 的多供应商预设切换（DeepSeek / Anthropic / OpenRouter 等），但最终选哪一家由实施时决定。
- **本地优先**：能不联网就不联网；本地能跑的小模型优先用本地。参考 `Alife` 的 token 节省思路。

### 1.2 不要做的事

- ❌ **不要**越过安全区域写文件 —— 哪怕用户"看起来想让你做"，也要二次确认。
- ❌ **不要**把 `Sakura` 整套聊天窗 / `makocode` 整套 Galgame 界面直接照搬过来（要的是 **桌宠 + 终端** 的轻量形态，不是大窗口聊天 App）。
- ❌ **不要**删除参考项目原作者的版权声明 / License / 署名 —— 即便你重写了 80% 的代码。
- ❌ **不要**声称"原创"任何源自参考项目的代码片段 —— GPL 合规要求溯源。

---

## 2. 参考代码导读

### 2.1 ⭐ Top 优先阅读（3 个核心参考）

> **后续 agent 接到本项目的任何任务，请先读完这 3 个项目的 README，再动手。**

| 项目 | 在本项目中的角色 | 先看哪里 |
|------|----------------|---------|
| **`ameath/`** | **形象与动画的范本**。状态机、鼠标跟随、随机休息、缩放/透明度、托盘菜单这一整套"桌面宠物的基本素养"都来自它。 | `README.md` → `main.py`（单文件，逻辑清晰） |
| **`makocode/`** | **Claude Code 集成 + 风险确认的范本**。它把 Claude Code CLI 包装成一个对话 Agent，对应"编程辅助"和"风险确认"两个核心需求。 | `README.md` → `electron-main.js` → `server.js` → `lib/installer.js`（看 LLM 预设和后台安装） |
| **`Sakura/`** | **主动感知 + 插件系统 + 长期记忆的范本**。比 makocode 更"通用 Agent 框架"，对应"主动互动"和"功能扩展"的需求。 | `README.md` → `app/` → `plugins/`（看插件发现机制） → `main.py`（看主动发言、屏幕观察） |

#### 2.1.1 `ameath/` 详细导读

- `main.py` — **必读**。一个文件就实现了完整桌宠：状态机、惯性移动、鼠标穿透、托盘菜单、缩放/透明度。
- `ameath.spec` / `pyproject.toml` — 看依赖（Pillow + pystray，极轻量）。
- `gifs/` `fonts/` `sound/` — 资源组织方式参考。
- `justfile` — 任务自动化。
- **本项目要学**：状态机驱动动画、鼠标穿透实现、托盘/右键菜单的极简做法。
- **本项目要改**：Windows API（屏幕缩放相关）→ Linux 的 `xdotool` / `wlrctl` 替代；打包从 Windows → Linux（AppImage / deb）。

#### 2.1.2 `makocode/` 详细导读

- `electron-main.js` — **必读**。Electron 主进程，理解"桌面壳子"如何包住一个 HTTP 后端 + Web UI。
- `server.js` — **必读**。HTTP 后端，**这是 Claude Code CLI 集成的关键**：看它如何启子进程、如何流式转发、如何管理会话和存档。
- `lib/installer.js` — **必读**。后台静默安装 Node.js / Git / Claude Code 的逻辑，首次配置向导直接抄这个范式。
- `lib/llm-presets.js` — 多 LLM 供应商的预设切换（9 家），本项目可裁剪到 2-3 家。
- `lib/settings.js` — 配置文件管理。
- `galchat.html` — **Galgame 大窗口，本项目不用**，但里面的"打字机效果 + Markdown 渲染 + 思考气泡"组件可以拆出来复用到本项目的终端下方。
- `CLAUDE.md` — 角色设定示例。如果想做角色化对话，可以参考"用 Markdown 维护人设"的思路。
- `.claude/skills/mako-lore/` — **Skill 系统的范例**。本项目如果要给桌宠加技能系统，直接看这里。
- `installer.nsh` + `bundled-tools/` — Windows 打包材料，**不参考**，只看它"打包时把环境一起塞进去"的思路。

#### 2.1.3 `Sakura/` 详细导读

- `main.py` — 27k 行的入口，需要耐心看。核心：屏幕观察（定期截图 → 视觉摘要）、主动发言、长期记忆。
- `app/` — 应用核心代码（按模块拆）。建议从 `app/agent/` 之类的子目录开始看。
- `plugins/` — **插件机制是核心**。`playwright_browser/` 是一个完整插件范例：如何声明工具、如何接 LLM、如何做权限确认。
- `docs/SAKURA_PLUGIN_SDK.md` — 插件开发文档，**必读**。
- `docs/TECHNICAL_README.md` — 架构文档。
- `AGENTS.md` — Agent 协作规约（如果多个 agent 一起改这个项目要遵守的）。
- `start_studio.bat` — 角色工作室的入口。**本项目不直接用**（本项目角色固定为 ameath 风格），但"角色包驱动对话风格"的思路可以学。
- **本项目要学**：插件发现/加载机制、屏幕观察的实现思路、长期记忆的分层设计、风险工具的确认面板 UX。
- **本项目要改/不学**：QT 聊天窗、Galgame 双角色立绘、Windows 专属路径。

### 2.2 📚 其他参考（按需查阅）

| 项目 | 一句话定位 | 看它能解决什么 |
|------|----------|---------------|
| **`OpenPet/`** | 给 AI Agent 控制的桌宠运行时。透明无边框置顶窗口 + 本地 HTTP API（`/api/event` `/api/say` 等），让外部 agent 推送事件让桌宠做反应。 | **"外部编程 agent → 桌宠"通信协议**怎么设计。它有 `openpet-cli` 和 `openpet-mcp` 两种集成路径，可以选一种当本项目的 agent↔pet 通道。Tauri 栈对 Linux 友好。 |
| **`Konqi-Pet/`** | **Linux 原生的桌面宠物**。PyQt6 + Pillow，自带完整物理（重力、爬墙、掉落、弹跳），有平铺式 flatpak 打包。 | Linux 平台适配、**X11/Wayland 兼容**、物理行为、托盘菜单。`physics.py` `dialog_system.py` `chaos_gremlin.py` 是行为多样性的灵感来源。 |
| **`codepet/`** | 开发者桌宠：把 Claude Code 的提交数/工具调用量转化为桌宠的经验值/等级/状态，宠物会随编码量"成长"。 | **养成机制**怎么设计：状态定义、经验公式、能量衰减、升级反馈。本项目"用户写代码 → 桌宠涨经验"的玩法可以直接抄公式。 |
| **`Alife/`** | C# .NET 写的"赛博生命"框架。**插件热编译热重载**（让 AI 自己改自己）、自实现函数调用（非标准，token 省 95%）、自动化记忆压缩。 | 插件系统的高级形态、token 节省策略、记忆压缩。`开发规范/` 目录里有"不要让全自动 AI 毁掉你的代码"等反思文章，**强烈建议读**。 |
| **`xpet/`** | 极简 C 实现的 X11 桌面宠物。**单文件 `xpet.c`（约 18k 行）+ 资源按状态分目录**。 | 当你想知道"桌宠最简化能做到什么程度"时看它。**资源组织方式**（`pets/<名字>/<状态>/<帧>.xpm`）是干净的范式。`toxpm.py` 图像转换工具可参考。 |

---

## 3. 按需求快速检索（"我要做 X，先看 Y"）

| 你要做的需求 | 先看哪个参考 | 关键文件 / 章节 |
|------------|------------|---------------|
| **桌宠的形象 + 动效 + 状态机** | `ameath/` | `main.py`（单文件就是范例） |
| **Linux 平台适配（X11/Wayland）** | `Konqi-Pet/` | `main.py` `physics.py` `install.sh` `flatpak/` |
| **透明无边框 + 鼠标穿透 + 置顶窗口** | `ameath/` + `OpenPet/` | `ameath/main.py`（鼠标穿透）+ `OpenPet/src-tauri/`（窗口配置） |
| **AI 对话能力** | `makocode/` + `Sakura/` | `makocode/server.js` `lib/llm-presets.js` + `Sakura/main.py` |
| **多 LLM 供应商切换** | `makocode/` | `lib/llm-presets.js` |
| **接入 Claude Code / OpenCode 写代码** | `makocode/` | `electron-main.js`（看怎么启 CLI 子进程）+ `server.js`（流式转发与会话管理） |
| **风险操作的"询问用户"流程** | `Sakura/` + `makocode/` | `Sakura/plugins/playwright_browser/`（权限确认 UX）+ `Sakura/docs/SAKURA_PLUGIN_SDK.md` |
| **安全区域 / 文件白名单** | ⚠️ **本项目自创** | 8 个参考项目都 **没有** 这个机制，需要自己设计。设计原则见 §4.3。 |
| **主动感知（主动说话、主动反应）** | `Sakura/` | `main.py` 中的"主动发言"逻辑 + `docs/TECHNICAL_README.md` |
| **长期记忆** | `Sakura/` + `Alife/` | `Sakura/app/`（分层记忆）+ `Alife/sources/`（多级 cache 式压缩） |
| **插件系统** | `Sakura/` + `Alife/` | `Sakura/plugins/` + `Sakura/docs/SAKURA_PLUGIN_SDK.md` + `Alife/sources/` |
| **Agent → 桌宠的事件推送** | `OpenPet/` | `src-tauri/`（HTTP API 设计）+ `skills/openpet-mcp/`（MCP 集成） |
| **开发者桌宠的养成/成长机制** | `codepet/` | `README.md` 里的"成长机制"章节 + `src/` |
| **打包成 Linux 可分发包** | `Konqi-Pet/` + `OpenPet/` | `Konqi-Pet/flatpak/`（flatpak 打包）+ `OpenPet/`（`.deb` `.rpm` `.AppImage`） |
| **声音 / 语音反馈** | `ameath/` + `Sakura/` + `makocode/` | `ameath/sound/` + `Sakura/docs/`（GPT-SoVITS）+ `makocode/generate-greet-voices.ps1` |
| **极简资源管理范式** | `xpet/` | `pets/<名>/<状态>/<帧>.xpm` 目录结构 |
| **AI 编程效率与代码质量反思** | `Alife/开发规范/` | `不要让全自动 AI 毁掉你的代码.md`（**必读**） |

---

## 4. 关键设计原则（给后续 agent 的硬性约束）

### 4.1 形态
- **轻量级**：桌宠 + 下方一个文本框或终端。终端里跑 Claude Code / OpenCode 的输出，桌宠看终端内容做反应。
- **不要做** Galgame 大窗口、全屏立绘、樱花粒子、场景背景。

### 4.2 角色
- 形象参考 `ameath`（爱弥斯/电子幽灵），具体立绘本项目自己做（或者用 AI 生成后归档到本项目 `assets/`，**不直接用** ameath 原版的 gif/字体/语音）。
- 性格可以参考 `makocode/CLAUDE.md` 的"用 Markdown 维护人设"做法，写到本项目的 `CHARACTER.md`。
- 日文口头禅可保留几个（`にゃるほど` `あは…` `Ciallo～`）作为彩蛋，但主体语言是 **中文**。

### 4.3 安全（最重要）
- **文件操作白名单**：用户首次启动时配置一个或多个"安全区域"目录。**任何** 读/写/删/执行操作，目标路径必须 `is_relative_to(safe_zone)`，否则直接拒绝 + 弹窗告知。
- **风险操作必须确认**：写文件、删文件、跑 shell 命令、安装包、改 `~/.bashrc` 之类 —— 一律弹"是否执行？"的对话框，用户点确定才执行。
- 范本来自 `Sakura/plugins/playwright_browser/` 的权限确认 UX。
- **不要照搬** `makocode` 的"用户配 API Key 后全自动"模式 —— 那是聊天 Agent，不是文件操作 Agent。

### 4.4 接入 Claude Code / OpenCode
- 范本是 `makocode/server.js`：用 `child_process.spawn` 启 CLI 子进程，stdout 流式回吐到前端。
- **不要** 自己再实现一个 LLM 对话循环 —— 直接调 CLI，让 CLI 自己处理 tool use / 上下文。
- **OpenCode 接入**：OpenCode 是开源的（参考其官方仓库的 CLI 协议），范式与 Claude Code 类似，子进程 + JSON 流。

### 4.5 平台选择
- **目标**：Linux 优先（X11 + Wayland）。
- **不要求**：Windows / macOS 兼容。
- Linux 桌面相关 API：`xdotool`（窗口检测） / `wlrctl`（Wayland 控制） / `pystray`（托盘） / `PyQt6` 或 GTK（窗口） / `xlib-python`（低层）。
- 参考 `Konqi-Pet/` 的平台适配写法。

### 4.6 许可与版权

**本项目计划采用 GPL 协议开源**（与多数参考项目兼容，鼓励传染性开源生态）。

#### 4.6.1 各参考项目许可证速查

| 参考项目 | 代码 License | 资源 License / 署名要求 |
|---------|------------|----------------------|
| `ameath/` | MIT | 资源由 B 站 UP 主 [@_BLZ_](https://b23.tv/LOWldqI) 提供，GIF/字体/语音使用须保留署名 |
| `makocode/` | MIT | **立绘 / BGM / 背景图来自 [柚子社 (Yuzusoft)](https://www.yuzusoft.co.jp/)《千恋＊万花》**，仅限非商业粉丝用途；本项目使用须保留柚子社署名 |
| `Sakura/` | MIT | 项目作者 © Rvosy；插件代码继承自 `shinsekai-playwright-browser` (MIT, © Chihiro) 也须保留 |
| `OpenPet/` | GPL-3.0-or-later | 与本项目兼容 |
| `Konqi-Pet/` | MIT | Konqi 形象 © KDE Contributors, **CC-BY-SA**（ShareAlike 传染性 —— 用 Konqi 立绘也必须以兼容协议开源） |
| `codepet/` | Apache 2.0 | 宠物立绘由 AI 生成，版权归生成工具条款 |
| `Alife/` | AGPL-3.0 | 传染性最强（网络使用也须开源），但与 GPL 兼容 |
| `xpet/` | GPL-3.0 | 与本项目兼容 |

#### 4.6.2 强制要求：使用即署名

凡是从上述参考项目中**复制、修改、衍生**了任何代码或资源，**最终项目里必须**：

1. **保留原作者的 License 文件**（`LICENSE` / `LICENSE.md`），按原样附在项目根目录或 `LICENSES/` 子目录。
2. **保留原作者的版权声明**，不得删除或模糊化。
3. **在 README 的"致谢 / Acknowledgements"章节**列出所有被使用的参考项目及其作者、仓库链接、原 License 名称。
4. **代码层面的署名**：在文件头注释里标注"本文件基于 [项目名] 修改"，注明原作者与原 License。这是 GPL 系列协议**明确要求**的。
5. **资源层面的署名**：立绘/动画/字体/语音的归属信息随资源走（如 `assets/ameath/gifs/README.md` 里写明"动画由 @_BLZ_ 提供, MIT"）。
6. **修改记录**：如果是显著修改（>30% 行数或核心逻辑重写），在文件头追加 `Modified by [本项目名] on [日期]`。

#### 4.6.3 不需要担心的事

- ✅ **不用**担心 GPL/AGPL 的"传染性" —— 本项目本身就是 GPL。
- ✅ **不用**担心 `makocode` 用了柚子社素材 —— 维护者会自行处理对外发布；agent 只管"别删署名"。
- ✅ **不用**担心 `Konqi-Pet` 的 CC-BY-SA ShareAlike —— 本项目 GPL 兼容。
- ⚠️ **要注意** `Alife/` 的 AGPL：如果未来本项目要做网络服务（不是纯本地桌宠），AGPL 的传染范围会延伸到服务端代码。当前阶段是纯本地，**不受影响**。

---

## 5. 后续 agent 阅读建议

1. **第一遍（10 分钟）**：读完本 README + `ameath/README.md` + `makocode/README.md` + `Sakura/README.md`。
2. **第二遍（30 分钟）**：按 §3 的检索表，挑当前任务相关的 1-2 个参考项目读源码。
3. **开工前必读**：`Alife/开发规范/不要让全自动 AI 毁掉你的代码.md` —— 提醒自己 AI 全自动化的边界。
4. **实施时**：每写一段桌宠行为/动画，先翻 `ameath/main.py` 对照；每写一段 Claude Code 集成，先翻 `makocode/server.js` 对照。
5. **遇到问题**：先在本 README 的 §3 检索表里找参考；找不到再问用户。

---

## 6. 目录结构速查

```
Reference/Code/
├── README.md           ← 你正在读的这份
├── ameath/             ⭐ 形象/动效/状态机范本（Windows 极简 PyQt 替代方案：Pillow+pystray）
├── makocode/           ⭐ Claude Code 集成 + 风险确认范本（Electron + Galgame UI）
├── Sakura/             ⭐ 主动感知 + 插件 + 长期记忆范本（Python + 角色卡驱动）
├── OpenPet/              Agent→Pet 控制 API 范本（Tauri + HTTP API + MCP）
├── Konqi-Pet/            Linux 原生桌宠范本（PyQt6 + 物理 + flatpak）
├── codepet/              开发者桌宠养成机制范本（Electron + Claude Code hooks）
├── Alife/                插件热重载 + token 节省范本（C#/.NET + AGPL）
└── xpet/                 极简 C 桌宠范本（X11 + XPM）
```

---

*最后更新：2026-07-03 · 由 Agentferry 项目维护者汇总*
