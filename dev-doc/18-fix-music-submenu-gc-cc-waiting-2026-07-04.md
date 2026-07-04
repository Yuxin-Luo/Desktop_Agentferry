# dev-doc/18 — 音乐子菜单 GC 修复 + CC waiting → screen3

**日期**: 2026-07-04
**承接**: dev-doc/17 (`41f2c9b` + `f254124`) 用户复测报回 2 个问题
**关联 commit**: TBD

---

## 1. 背景

dev-doc/17 上线后用户实测报回：

1. **没看见"选曲"子菜单**：右键 → 🎬 动作 → 只有 6 个动作 + 分隔符，没有 "🎵 选曲" 节
2. **CC 询问时 ameath 没换动作**：让 Claude ask a question，ameath 没反应

---

## 2. Bug A：音乐子菜单消失（GC 根因）

### 2.1 根因

`build_pet_menu()` 里：
```python
music_sub = build_music_submenu(tracks, on_action)
action_menu.addMenu(music_sub)   # 只传 QMenu 引用，没有 setParent
```

`addMenu(QMenu*)` **不**会自动 `setParent` 到当前 menu。Python GC 在 `build_pet_menu` 返回后**销毁** `music_sub` 这个本地变量（C++ 侧的 QMenu 被 delete），Qt 自动把对应的 QAction 从 `action_menu.actions()` 列表里移除。

复现路径：
- `_default_reader()` 测试里 `addMenu` 调用后立刻 `actions()=8` ✅
- 函数返回 + `gc.collect()` 后再查 → `actions()=7` ❌

### 2.2 修复

`src/pet/menu.py`：
```python
music_sub.setParent(action_menu)   # 显式声明 Python/C++ 双方的所有权
action_menu.addMenu(music_sub)
```

`setParent` 必须在 `addMenu` **之前**调用——这样 Qt 内部把 action 和 menu 的所有权绑死，Python GC 不会回收。

### 2.3 回归测试

`tests/pet/test_menu.py::test_action_submenu_keeps_music_submenu_after_return`：
- patch `build_music_submenu` 返回 sentinel
- 调 `build_pet_menu` → `gc.collect()`
- 断言 sentinel 还在 `action_menu.actions()` 里

---

## 3. Bug B：CC 询问 → screen3 不触发

### 3.1 根因

`src/utils/x11_title_watch.py` 的 `_THINKING_PATTERNS` 之前包含 `\bwait\b`：
```python
_THINKING_PATTERNS = re.compile(
    r"\bthinking\b|\bworking\b|\bRunning\b|\bReading\b|\bWriting\b|\.\.\.|wait",
    re.I
)
```

但 Claude Code 在等待用户输入时 title 形如：
- `claude [waiting]`
- `claude | waiting for input`
- `claude | waiting for response`

这些都被 `\bwait\b` 命中 → phase=`"thinking"` → screen2（错误，应该是 screen3）。

### 3.2 修复

把 `\bwait\b` / `\bwaiting\b` / `\bawaiting\b` 移到 `_ASKING_PATTERNS`，并补充更多 Claude 实际使用的等待模式：
```python
_ASKING_PATTERNS = re.compile(
    r"\?$|\bChoose\b|\bAllow\?\b|\bDo you want\b|\bY/n\b|"
    r"\bYes/No\b|\bwaiting\b|\bwait\b|\bawaiting\b|\bquestion\b|"
    r"请选择|是否|等待|询问|回复|请输入|需要|input",
    re.I
)
```

**保持 `title_to_state` 不变**——它仍把 "wait" 映射到 `CLI_THINKING`（state machine 视角下"等待用户输入" = 还在 thinking，只是 thinking 过程的一部分）。两个函数目的不同：
- `title_to_state` → 状态机（粗粒度：thinking / done / error）
- `phase_from_title` → 屏幕（细粒度：thinking / asking / error）

### 3.3 回归测试

`tests/utils/test_x11_title_watch.py::test_phase_from_title_waiting_is_asking`：
- `claude [waiting]` → `asking`
- `claude | waiting for input` → `asking`
- `Claude is waiting for your response` → `asking`

更新 `test_phase_from_title_thinking` 移除 `wait while processing` 这条 case（不再 valid）。

---

## 4. 用户复测脚本

```bash
git pull
pip install -e .

# Bug A 验证：右键 ameath → 🎬 动作 → 滚到底应该看到 "🎵 选曲" 节
# Bug B 验证：开 CC → 在 xterm 里执行一段会触发 permission ask 的命令
#             （如 `rm /tmp/test`），观察 xterm title 变成 `claude [waiting]`
#             时 ameath 应该切到 screen3
```

---

## 5. 不在本 batch

- 持久化 `_music_locked`（dev-doc/16 §6 推迟）
- 全 integration 文件 pytest hang（dev-doc/15 §6 已知）
- 解析 xterm 屏幕内容（更激进的方案，等 v3 评估）
- ameath.gif 体积优化

---

## 6. 决策记录

| 选项 | 决定 | 理由 |
|------|------|------|
| 修 `addMenu(QMenu*)` vs 改用 `addMenu(title)` | `setParent + addMenu(QMenu*)` | `addMenu(title)` 会创建新 menu，破坏模块化 builder |
| `\bwait\b` 改到 ASKING 还是保留 THINKING | ASKING | 用户实测"等待用户输入"=asking 体验更准确 |
| `title_to_state` 是否同步改 | **不改** | state machine 视角"wait"=还在 thinking 状态；phase 才是"等用户"含义 |