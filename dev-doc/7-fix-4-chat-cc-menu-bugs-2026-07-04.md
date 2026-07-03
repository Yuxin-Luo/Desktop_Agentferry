# 7. Bug batch — 4 UX defects in chat/CC/menu wiring

**Date**: 2026-07-04
**Type**: bug fix batch
**Author**: Claude (controller)

---

## Bug list

| # | 用户报告 | 根因 | 修复位置 |
|---|---------|------|---------|
| 1 | 右键打开对话 → 关闭 → aemeath 退出 | ChatDialog ESC 触发 `self.close()` + emit "close_chat" → on_event 进 state machine 切回 IDLE；同时 dialog close 是 Qt 顶级窗口被关。dialog 没有设置 `Qt.WA_DeleteOnClose`，新 dialog 在 show/destroy 上有副作用。 | [src/chat/dialog_window.py:46-52](../src/chat/dialog_window.py#L46-L52) + [src/aemeath/main.py:115-123](../src/aemeath/main.py#L115-L123) |
| 2 | 右键"📁 安全区设置"无反应 | `_on_menu_action` 没处理 `safe_zone` 分支，注释"deferred" | [src/aemeath/main.py:95-103](../src/aemeath/main.py#L95-L103) — 新增 `if key == "safe_zone"` → 弹简易 QMessageBox/QDialog → 重载 settings |
| 3 | 右键"🔌 Claude Code 任务"卡一下然后没反应 | `_cc_poll()` 在 QTimer tick 里同步 `for line in proc.stdout`，每 tick 最多读 1 行；Qt 主线程被这条阻塞读卡住，且 stdout banner 行被 JSON 异常吞掉，桌宠 GIF 也无法在同一帧切到 THINKING | [src/aemeath/main.py:153-168](../src/aemeath/main.py#L153-L168) + [src/cli/runner.py:48-58](../src/cli/runner.py#L48-L58) — 改用 QProcess 异步读 OR 把 stream 移到 QThread |
| 4 | 关闭 dialog → 最小化 → 再右键"💬 打开对话"不弹 | `_open_chat` 用 `is None or not isVisible()` 判断重置 —— minimize 时 isVisible() = False → 走"重建 dialog"分支；但 `self.dialog.show()` 触发老 dialog closeEvent 异步调用 → 还在被 Python 持有引用；新 dialog `.show()` 但老 dialog 还没被 GC，新 dialog 在 show 后被替换 … | [src/aemeath/main.py:105-113](../src/aemeath/main.py#L105-L113) — 改成只在 `None` 时建，其余 show/raise |

---

## Bug 1 详细分析

[src/chat/dialog_window.py:46-52](../src/chat/dialog_window.py#L46-L52) 当前：

```python
def keyPressEvent(self, ev: QKeyEvent):
    if ev.key() == Qt.Key.Key_Escape:
        self.close()
        self.on_event_to_pet("close_chat")
```

+ 用户语言："关闭对话框 aemeath 自动退出"——证明 `close()` 触发了 aemeath 退出，而不是 dialog 自己隐藏。

可能子根因：
- (a) PyQt6 默认 `QApplication.quitOnLastWindowClosed = True`；当唯一可见的顶级窗口是 dialog 且被关，app quit。但 PetWindow 一直可见，**不应该**让它 quit。除非：dialog 实际是 main 时，dialog 关后 PetWindow 不再被认为是"窗口"（WA_TransparentForMouseEvents + Tool + FramelessWindowHint）可能让 Qt 不计入 visible window set。
- (b) `close_chat` 事件 → state IDLE → `_on_state_changed` 触发 → `_schedule_state_timeouts(IDLE)` 但 IDLE 不在 `_STATE_TIMEOUTS` 所以 no-op。**这条路径不应该 quit**。

最可能：**（a）的混合**：当 dialog 关时 PyQt6 把 PetWindow 的 Tool window 视为"非活动"，Qt 6 自动 quit-on-last-window-closed 让 app 退出。

**修法**：
1. dialog 关时**不改 close 而是 hide** —— 避免 Qt last-window-closed 触发。
2. 传 `Qt.WA_DeleteOnClose` = False（默认），保留 dialog 实例供 reopen。
3. `_state_changed_cb` 在 CLOSE_CHAT 时不调度 TIMEOUT，OK。
4. **核心**：override `closeEvent` 让 dialog 关时只 hide + 发 "close_chat"。

---

## Bug 3 详细分析

```python
def _cc_poll(self):  # QTimer 500ms tick 内同步调用
    if not self.cc_runner:
        return None
    for raw in list(self.cc_runner.stream_events()) or []:
        # ... read exactly 1 line per tick (because for-in generator early-returns on yield)
        ...
```

`stream_events()` 是 generator，里面 `for line in self.proc.stdout:` 是同步阻塞读 stdin line —— **每次 .__next__() 阻塞直到一行到达**。所以 `_cc_poll` 在 500ms tick 里最多读 1 行（或者 0 行 if 没新数据）+ 阻塞整 tick 期间 Qt 主线程。

**症状**：
- "卡一下" = subprocess 启动 + 第一条 stdout 行等待 + Qt 主线程被阻塞 ~1-3s
- "没反应" = 后续的 stdout 被一行行读但 JSON parse 异常吞了，没有事件映射到 PetState 切

**修法**（最小侵入）：
- 把 subprocess 子进程的 stdout 接到 QProcess（PyQt6 原生 Qt 事件循环），在 readyReadStandardOutput 信号里迭代读。
- 或者：在 background QThread 跑独立 reader loop，把 events push 到 thread-safe queue，主线程每 500ms drain。

倾向 **QThread + queue**：变更量最小、不改 cli/runner.py 公共接口（保持兼容 streaming）。也保留 `_cc_poll` 同接口。

---

## Bug 4 详细分析

```python
def _open_chat(self):
    if self.dialog is None or not self.dialog.isVisible():
        # 重建 dialog
        self.dialog = ChatDialog(...)
        self.dialog.show()
    # ← else 分支缺失：minimized dialog 时不重建，只是 ... 没有 raise_
```

当 dialog 已构造过、minimized、再右键 → `dialog.isVisible()` 在 X11 最小化状态下为 False（PyQt 默认） → 走重建分支 → **旧 dialog 实例被 GC（self.dialog 重新赋值），但旧 dialog 仍在 Qt C 端"已 show 过"状态，新对象立刻 show 后被 closeEvent 异步结束**——竞态导致实际不显示。

**修法**：
```python
def _open_chat(self):
    if self.dialog is None:
        # 第一次：构造 + show
        ...
    else:
        # 已存在：show (un-minimize) + raise + focus
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
```

---

## 决策

按 CLAUDE.md Rule 3（找根因）：已分别定位。
按 Rule 8：每个修复 ≤30 行，独立 commit，不打补丁链。
按 Rule 6：本文档记录全部 4 个 root cause + fix plan。

**分 4 个独立 commit**（便于回滚/审查）：
1. `fix(chat): keep aemeath alive on dialog close`
2. `feat(menu): handle safe_zone setting action`
3. `fix(cli): async CC stdout reader (QThread + queue)`
4. `fix(chat): re-show existing dialog instead of recreating on re-open`
