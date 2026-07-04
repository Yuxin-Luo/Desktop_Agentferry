# Xterm-watcher 模式 (2026-07-04 架构 pivot)

## 为什么改 (用户原话)

> "有没有终端弹出我也很关心，因为我希望的是我实时与终端进行交互，
> aemeath 可以实时读取状态并做出对应的动作。"

之前 commit `8a3f0d8` 让 aemeath spawn claude 子进程、读 stdout、reflow 给 aemeath。
这是 **aemeath = runner** 的范式 —— human 完全没法在 CC 干活时实时干预。
用户要的是 **aemeath = observer, xterm = ops** 的范式（参考 makocode）。

## 改动一览

| 改动 | 文件 |
|------|------|
| 新增 XtermSpawner：`xterm -T aemeath-claude --title aemeath-claude -e claude`，cwd = safe_zone | [src/cli/xterm_spawner.py](src/cli/xterm_spawner.py) |
| `_start_cc` 改成只 spawn xterm，不读 stdout。让 X11TitleWatcher 通过 title escape 切状态 | [src/aemeath/main.py](src/aemeath/main.py) |
| 桌宠窗口随 state 变化 resize 到 GIF 真实尺寸（am eath.gif 1000×1000 修了"占半个屏幕"误判，其实是 xterm 弹出来挡住的） | [src/pet/window.py](src/pet/window.py) |
| 移除旧 `_cc_poll` / ClaudeCodeRunner / CCStreamReader 作为 CC 路径（保留 runner.py 给 IDE worker 这种后台模式，后续可能用） | code 删除 |
| 删老 permission-dialog / stream consumer 测试，换 xterm 模式 | [tests/test_integration.py](tests/test_integration.py) |
| 新增 XtermSpawner 测试：xterm / xdotool 在 PATH 检查、xdotool 轮询、xid 找不到超时、kill 子进程 | [tests/cli/test_xterm_spawner.py](tests/cli/test_xterm_spawner.py) |

## 用户操作流

1. 右键桌宠 → 🔌 Claude Code 任务
2. aemeath spawn xterm（标题 `aemeath-claude`，在 safe_zone 里启动 `claude`）
3. 桌宠切 `CLI_THINKING`，放大或换姿态
4. 人在 xterm 里跟 CC 实时对话
5. **CC 在 xterm 里改 title**（推荐：\033]0;`任务名 [thinking|done|error]\007）→ X11TitleWatcher 每 1s 读 → title regex → PetState
6. 桌宠跟随 title 切 GIF：CLI_THINKING/CLI_CELEBRATE/CLI_ERROR
7. 再右键 🔌 Claude Code 任务 → kill xterm → 切回 IDLE

## 关键设计点

### 为何 title regex 不是 stdout parse
- stdout parsing 要求 aemeath 控制 stdin/stdout 流，意味着 aemeath = runner
- title parsing 是**单向观察**，aemeath 不动 xterm 内的东西
- title 是 xterm 标准功能 (ansi escape OSC 0 / OSC 2)
- claude CLI 不会自动改 xterm title；需要用户在 shell prompt 加 PS1 escape
  或写个 shell wrapper。详见"未解决"第 1 项。

### 切 GIF 大小
- `gif_for_state` 返回的 QMovie frame 大小不一（idle=200×200，ameath.gif=1000×1000）
- PetWindow 之前固定 200×200
- 用户报告"占半个屏"其实是 xterm 弹出后视觉错觉，但顺手修了：
  `set_state()` 现在按 `QMovie.frameRect()` 重设 label/window 尺寸

### toggle 语义
- 第二次右键 🔌 Claude Code 任务会 kill 现有 xterm
- 用户既能 spawn 也能从桌宠关闭

### 没 xterm / xdotool
- 启动时 detect，缺一个就 QMessageBox.critical + 不启动
- 比 silent crash 好

## 测试

| 类别 | 个数 | 覆盖 |
|------|------|------|
| XtermSpawner | 6 | spawn 调通、PATH 缺失、轮询、找不到超时、kill |
| test_integration | 7 | cc_task 走 XtermSpawner + safe_zone，无 zone 警告，toggle 关闭，3 个 title→state 路径 |
| 既有测试 | 55 | 全部仍 pass |
| **总计** | **68 pass** | |

## 用户复测步骤

```bash
pip install -e ".[dev]"   # 重装新版
aemeath                   # 启动
```
1. 右键桌宠 → 🔁 ✅（**xterm 应弹出来**，标题 `aemeath-claude`，cwd = 桌宠工作区）
2. 桌宠切到 `CLI_THINKING`，可能屏幕"看起来"变（其实是 xterm 弹出 + GIF 自适应）
3. xterm 里跟 CC 正常对话；桌宠根据你写的 title escape 切状态
4. 再右键 🔌 → xterm 关掉，桌宠回 IDLE

## 未解决

1. **claude CLI 不会自动改 xterm title**——需要在 xterm 里跑个 shell wrapper：
   ```bash
   xterm -T aemeath-claude -e bash -c 'claude && printf "\\033]0;aemeath-claude [done]\\007"'
   ```
   或者把 `claude` 包成一个脚本：根据内部状态（exit code / 当前 command）echo
   `\033]0;...[status]\007`。这层是 shell 集成的事，不是 aemeath 的事。
   **本轮不做，等下轮。**
2. 当 `claude` 内部调用工具（Bash/Read/Edit）时，title 没有 `tool_use` 状态——只能
   `thinking/.../done/error` 三态枚举。如果想要"read 文件中""写文件中"更细致，得
   让 shell wrapper 解析 claude 的输出。现在 regex 只匹配这三个模式。
3. ameath.gif 是 1000×1000 立绘，去掉透明背景一放大就糊满屏。`CLI_CELEBRATE`
   是 CC 完成态，放这么大不合比例——后续可能要换成更小的 celebrate.gif。
4. 用户 settings.json 里那个老 API key (`sk-cp-JpQmxG1w...`) 一直没轮换——
   用户没说要，现在跑通端到端后我可以提醒一次。
