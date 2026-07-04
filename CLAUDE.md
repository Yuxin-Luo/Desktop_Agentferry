# Agentferry / Amearth Agent — CLAUDE.md

> 这是给 **所有 Claude agent**（包括我自己）的工作手册。接到本项目任何任务前，**先读本文件 + `Agent Rules.txt` + `Reference/Code/README.md` §3 检索表**。

---

## 1. 项目是什么（一句话）

**Linux 平台智能 AI 桌宠**，形象参考 ameath；形态是"桌宠 + 终端"的轻量方案（**不做** Galgame 大窗口）。核心四能力：陪伴互动 / 本地文件操作（白名单安全区）/ 接入 Claude Code & OpenCode 写代码 / 风险操作弹窗确认。开源协议：**GPL**。

详细需求与设计约束见 `Reference/Code/README.md`（已包含参考代码的逐项导读与"按需求检索"表）。

---

## 2. ⛔ 最高指令：`Agent Rules.txt` 是不可越线的

**`Agent Rules.txt` 是项目宪法。** 9 条规则逐条要遵守；任何与本文件冲突时，**以 Rules.txt 为准**。摘要：

| # | 规则 | 关键动作 |
|---|------|---------|
| 1 | 目标不清 → 停下来问 | 不假设用户知道自己想要什么 |
| 2 | 路径不是最短 → 告诉我 | 主动建议更优解 |
| 3 | 找根因，不打补丁 | 每个决策都能回答"为什么" |
| 4 | 输出说重点 | 砍掉不改变决策的信息 |
| 5 | API 限速 | RPM < 200, TPM < 10,000,000 |
| 6 | **每个开发/调研任务都要留 dev-doc** | 命名：`N-<action>-<desc>-YYYY-MM-DD.md` |
| 7 | **调研时维护参考资料索引** | XML 或 JSON 格式，存到 dev-doc/ |
| 8 | **代码全部在 `src/`**；连续 5 报错 → 退自动模式 + 写 debug 报告 + 等人工 | 见 §6 |
| 9 | 运行环境 | Ubuntu 22.04.5 LTS / X11 / i5-13600KF / 32GB / RTX 4060 |

---

## 3. 目录结构与工作流

```
Desktop_Agentferry/
├── Agent Rules.txt            ← 项目宪法，最高指令
├── CLAUDE.md                  ← 你正在读的文件
├── src/                       ← **所有代码放这里**（Rule 8）
├── dev-doc/                   ← **所有过程文档放这里**（Rule 6、7）
│   ├── 1-research-xxx-2026-07-03.md
│   ├── 2-design-xxx-2026-07-03.md
│   └── references.json        ← 调研时的参考资料索引（Rule 7）
└── Reference/
    ├── Code/                  ← 8 个开源参考项目 + README.md 索引
    │   ├── README.md          ← **必读**：项目目标 + 参考代码导读
    │   ├── ameath/            ⭐ 形象/动效/状态机
    │   ├── makocode/          ⭐ Claude Code 集成 + 风险确认
    │   ├── Sakura/            ⭐ 主动感知 + 插件 + 记忆
    │   ├── OpenPet/             Agent→Pet 控制 API
    │   ├── Konqi-Pet/           Linux 原生桌宠
    │   ├── codepet/             开发者养成机制
    │   ├── Alife/               插件热重载 + token 节省
    │   └── xpet/                极简 C 范本
    └── File/                  ← 占位（PDF/文档等）
```

**关键流转**：
- 接到任务 → 读 `Reference/Code/README.md` §3 检索 → 看对应参考项目 → 写 `dev-doc/N-research-xxx-YYYY-MM-DD.md` → 在 `src/` 写代码 → 必要时更新 `dev-doc/references.json`。
- **不要**在 `Reference/Code/` 下的任何子项目里直接改代码；它们是只读参考。要抄就抄到 `src/`。

---

## 4. 接到任务时的标准动作清单

按顺序执行，缺一不可：

1. **复读** `Agent Rules.txt` 与本文件。
2. **检索** `Reference/Code/README.md` §3（"我要做 X，先看 Y"），定位 1-2 个最相关参考。
3. **新建** `dev-doc/N-<action>-<desc>-YYYY-MM-DD.md`（`<action>` ∈ `research` / `design` / `plan` / `debug` / `decision`），记下目标、动机、备选、决策理由。
4. **如果是调研任务**：在 `dev-doc/references.json` 维护参考链接与要点（Rule 7）。
5. **如果是开发任务**：先在 `dev-doc/` 写设计稿（"为什么选 X 而不选 Y"），再动 `src/`。
6. **过程中输出**：说重点（Rule 4），砍掉客套话。
7. **完成后**：在 dev-doc 末尾追加"结论 / 决策记录 / 未解决问题"。

---

## 5. 关键技术决策（截至目前）

- **形态**：轻量级 —— 桌宠叠在终端上。**不做** Galgame 大窗口、立绘过场、BGM 切换。
- **角色**：参考 ameath（爱弥斯），具体立绘/动画/字体**自己用 AI 生成或用参考项目的资源（按 License 署名）**。
- **LLM 接入**：直接调 Claude Code / OpenCode **CLI 子进程**（范本 `makocode/server.js`），不自己实现对话循环。
- **编程语言**：未定（候选 Python 配 PyQt6 / GTK；或 Tauri + 前端）。技术选型任务需先在 dev-doc 写"为什么选 X"的设计稿。
- **安全机制（硬性）**：
  - 文件操作必须在用户预设的安全区（白名单目录）内。**任何越界一律拒绝 + 弹窗告知**。
  - 写文件、删文件、跑命令、安装包、改 `~/.bashrc` 等副作用操作 **必须**先弹"是否执行？"对话框。
- **平台**：Linux 优先（X11 + Wayland），**不**做 Windows / macOS 兼容。
- **协议**：GPL。

---

## 6. 🚨 停止条件（必须遵守）

### 6.1 连续 5 个报错（Rule 8）
当使用**当前方法**连续遇到 5 个报错时：
1. **立刻停止自动模式**。
2. 在 `dev-doc/N-debug-xxx-YYYY-MM-DD.md` 写简短 debug 报告（错误列表、当前方法是什么、为什么失败、根因猜想）。
3. **等用户手动确认**后再继续。

不要继续在同一个方法上加补丁；这正是 Rule 3 反对的。

### 6.2 目标不清（Rule 1）
当用户说"我想做 X"但 X 模糊、动机不明、有多种合理解读时：
1. **不要动手**，先用 1-2 个问题确认。
2. 把"我的理解"写下来，让用户确认/纠正。

### 6.3 决策缺"为什么"（Rule 3）
任何"我选 X 不选 Y"的决定，**必须**能在 dev-doc 或回复里说清理由。说不清 → 重新调研。

### 6.4 pytest hang ≥ 2 次（dev-doc/22 + 23）
当**同一次** `pytest` 调用或同一测试集合 hang / 失败 ≥ 2 次时：
1. **立刻停止**继续调 `-k` / `--co` / 二分定位。Rule 8 的 5 次上限对 pytest **太宽松**——每次输出都进 context，token 爆炸。
2. 写 `dev-doc/N-debug-xxx-YYYY-MM-DD.md`，记下：症状、已尝试的组合、失败边界、根因猜想。
3. 标 deferred，**转去做用户交代的事**；不要当场修。
4. workaround 见 dev-doc/23 §4（`pytest-forked` / 子目录 / CI skip）。

**背景**：dev-doc/21 实施中曾因 pre-existing audio teardown hang 烧掉大量 token。详见 dev-doc/22。

### 6.5 测试调用纪律（dev-doc/22，5 条铁律）
每次 `pytest` 之前必须答 3 个问题（见 dev-doc/22 Rule 1）：
1. 这次跑的哪一行输出会改变我的下一步？
2. 如果失败了我会做什么？
3. 能不能用更小的子集？

默认只跑刚改的源文件的测试（Rule 2）。**不维护手写 XML 跳过表**——用纪律 + 必要时 `pytest-testmon`。

---

## 7. 与用户沟通的样式

- **说中文**（除非用户切到英文）。
- **说重点**（Rule 4）—— 列表、代码块、最短路径。
- **每个建议都带理由**（Rule 3）。
- **指出更优解**（Rule 2）—— 如果用户提的方案不是最短路径，直接说"还有更短的：…"。
- **别重复用户说过的话**、别加"好的，我来帮您…"这类客套。

---

## 8. 不要做的事

- ❌ 把代码写到 `src/` 之外。
- ❌ 在 `Reference/Code/` 下任何子项目里改文件（它们是只读参考；要抄就抄到 `src/`）。
- ❌ 跳过 dev-doc 记录（Rule 6）。
- ❌ 跳过参考资料索引维护（Rule 7）。
- ❌ 越过"安全区"写文件 —— 即便用户"看起来"想让你做，也要二次确认。
- ❌ 删除或模糊化参考项目原作者的版权声明 / License / 署名。
- ❌ 自行决定技术栈（如 Python vs Tauri）而不写设计稿。
- ❌ 在同一方法上连续打 5 个补丁（→ §6.1）。

---

## 9. 自我更新

当本项目的核心约束（形态、安全策略、协议、技术栈）发生变更时，**同步更新本文件**。变更点要在 `dev-doc/` 留一份决策记录（命名 `N-decision-xxx-YYYY-MM-DD.md`）。

---

*最后更新：2026-07-04 · 加入 §6.4 pytest hang + §6.5 测试调用纪律（dev-doc/22/23）*
