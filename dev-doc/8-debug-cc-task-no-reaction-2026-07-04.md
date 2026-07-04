# CC 任务右键无反应 — 根因 + 修复 (2026-07-04)

## 现象
用户 2026-07-04 反馈：右键 "🔌 Claude Code 任务" 没反应。
前一轮已修过的"卡一下然后没反应"实际上没修干净 — 桌宠切到 CLI_THINKING
就再也不动了，因为 runner 启动后没有任何任务下发。

## 根因（三层叠加）

### 1. CLI runner 没任务就 hang
`src/cli/runner.py:40` 启动命令：
```
claude --output-format stream-json --verbose --permission-mode default
```
没有 `--print "<task>"`，也没有 stdin 输入。claude CLI（v2.1.199）启动后
会发 `system/init` event，然后**等用户在 stdin 里输入**。runner.stream_events()
读完 init event 就阻塞在 `for line in proc.stdout`（line 没来 → hang）。

桌宠拿到 init event 切到 CLI_THINKING，之后没有更多事件 → "卡住"。

### 2. `_start_cc` 没有 try/except
`subprocess.Popen` 失败（PATH 缺 claude 二进制）会抛 FileNotFoundError，
没有任何错误回显给用户。`os.execvp` 也类似。

### 3. menu.py 有"设置"按钮但 main.py 没分支
`src/pet/menu.py:8` 有 `settings` action key，但 `_on_menu_action` 没分支。
用户已确认此项暂不修，留 TODO。

## 修复

### 改动 1：runner 支持 prompt 启动（核心）
`ClaudeCodeRunner.__init__` 增加可选 `prompt: str = ""` 参数；
`start()` 时若有 prompt 用 `--print "<prompt>"`（非交互模式，跑完就退）；
若无则保留原 REPL 行为（后续 phase）。

`stream_events()` 增加 stderr 读取：当 stdout 关闭后把 stderr 内容 yield 成
`{"type": "stderr", "text": "..."}` event，方便错误上浮。

### 改动 2：`_start_cc` 先弹 QInputDialog 拿 prompt
打开一个简单的多行输入框（"请输入要 CC 完成的任务"），用户确认后启动 CC。
取消则不发任务，桌宠回到 IDLE。

### 改动 3：`_start_cc` 加 try/except + UI 错误回显
任何异常用 `QMessageBox.warning` 弹给用户，并把异常写日志 + chat_errors.log。

## 测试
1. 新增 `test_cc_start_with_prompt_uses_print_mode`：构造 runner 时检查
   cmdline 包含 `--print` 和 prompt。
2. 新增 `test_cc_start_empty_prompt_uses_repl_mode`：空 prompt 时不包含 `--print`。
3. 新增 `test_cc_prompt_dialog_cancelled_returns_idle`：模拟用户取消弹窗，
   断言 cc_runner 仍为 None。

## 不修
- `settings` 菜单按钮（用户确认等第二版）
- xterm XID watcher（TODO 占位，需要 xdotool 联动，本次不动）

## 未解决
- 用户反馈 API key 还在 settings.json 里 **同一个** 老 key（暴露了一次）。
  提醒用户轮换，未等用户确认。