# 6. Debug — `TypeError: invalid argument to sipBadCatcherResult()` on right-click → 打开对话

**Date**: 2026-07-04
**Type**: debug (RESOLVED)
**Author**: Claude (controller)
**Status**: Fix shipped + regression test added + 51/51 tests pass

---

## 症状

2026-07-04 用户报告：

```
$ aemeath
# 右键桌宠 → "💬 打开对话"
TypeError: invalid argument to sipBadCatcherResult()
已中止 (核心已转储)
```

---

## 关键转折：用户提供的 traceback

```
File "/home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry/src/aemeath/main.py", line 222 in run
  return orch.app.exec()
Extension modules: PyQt6.QtCore, PyQt6.QtGui, PyQt6.QtWidgets, _brotli (total: 4)
```

**栈只到 `app.exec()`** → 错误发生在 Qt 内部事件派发。Python 端传入 Qt 的回调里返回值违反 sip `void` 约束。

---

## ❌ 第一次诊断（已证伪）

最初假设：`main.py:88` 的 `self.window.contextMenuEvent = lambda ev: menu.exec(ev.globalPos())`
——因为 `QMenu.exec()` 返回 `QAction*`，与 sip `void` wrapper 冲突。

**反向验证（offscreen）：**
- `lambda ev: QAction()` 用 sendEvent 触发 `contextMenuEvent` —— ✅ 不报 sip 错。
- 直接调用 `_open_chat()` → ✅ 不报。
- 触发菜单 action → ✅ 不报。

**结论**：PyQt6 的 `QWidget.contextMenuEvent` sip wrapper **不校验** Python 端回调返回值；subagent + 我本人最初假设错误。

---

## ✅ 真正的根因

**`src/aemeath/main.py:182`**：

```python
self.window.enterEvent = lambda ev: t.start(2000) if not t.isActive() else None
```

**问题**：
1. `t.start(2000)` 的实际返回值在 PyQt6 6.7+ 上是 `bool`（成功启动返回 True），在 6.6 上是 `None`。
2. lambda 表达式 `A if cond else None` 的真值结果是 `A`，即 `t.start(2000)` 的返回值。
3. `QWidget.enterEvent(self, QEnterEvent) -> None` —— sip 严格校验 C++ `void`。
4. 用户**右键 → 弹出菜单 → 选"打开对话" → 鼠标离开原 pet 窗口** 时 Qt 派发 `QEnterEvent` 给 `PetWindow`，调用该 lambda，把 `bool` 漏给 sip → `TypeError: invalid argument to sipBadCatcherResult()` → Qt C 端 `abort()` → 内核转储。

**反向验证（最小探针）：**
```python
from PyQt6.QtGui import QEnterEvent
from PyQt6.QtWidgets import QApplication, QWidget
app = QApplication.instance() or QApplication([])
w = QWidget(); w.show()
w.enterEvent = lambda ev: True       # bool instead of None
QApplication.sendEvent(w, QEnterEvent(QPointF(1,1), QPointF(1,1), QPointF(1,1)))
# → TypeError: invalid argument to sipBadCatcherResult()   ← reproduced exactly
```

至此根因锁定。

---

## 修复

[src/aemeath/main.py:175-191](../src/aemeath/main.py#L175-L191) `_install_hover_timer` 改 lambda 为显式 `def`，强制 `return None`：

```python
def _on_window_enter(ev):
    if not t.isActive():
        t.start(2000)
    return None
def _on_window_leave(ev):
    return None
self.window.enterEvent = _on_window_enter
self.window.leaveEvent = _on_window_leave
```

[src/aemeath/main.py:86-95](../src/aemeath/main.py#L86-L95) `_wire_menu` 做同样的清理（防御性，未来切到 PyQt6 不同版本也安全）：

```python
def _on_context_menu(ev):
    menu.exec(ev.globalPos())
    return None
self.window.contextMenuEvent = _on_context_menu
```

---

## 回归 test

新建 [`tests/test_sip_event_handlers.py`](../tests/test_sip_event_handlers.py)：

1. `test_enter_event_does_not_sip_abort` —— sendEvent QEnterEvent，必须不抛。
2. `test_right_click_then_open_chat_does_not_sip_abort` —— 用户原始路径端到端：触发菜单 open_chat → dialog.show() → 模拟 enter event，全程不能抛。
3. `test_patched_handlers_return_none` —— 静态护栏：用 `inspect.getsource` 检查三个 monkey-patch 的 handler 包含 `return None`、不包含 `lambda`。未来再有人用 lambda 改写就立刻 fail。

**自检流程**：
- 修复前：跑 test → ❌ 报错（已被反向探针独立证实）。
- 修复后：51/51 tests pass（48 原有 + 3 新增）。

---

## 教训（值得记到 memory）

1. **`QWidget` event handler 的 monkey-patch 必须 `return None`**：sip wrapper 对 `void` 方法的 Python 回调有强制校验，lambda 的"表达式值"会被漏给 sip；`bool / int / QAction* / 任何非 None` 都触发 `sipBadCatcherResult()` 然后 Qt `abort()`。**唯一安全模式：`def _f(ev): ...; return None`**。
2. **Qt 内核段错会把 Python traceback 吞掉**：必须在 `PYTHONFAULTHANDLER=1` 下才能看到 `app.exec()` 那行栈底。要拿到更细的位置必须 `gdb`。
3. **`QTimer.start(int)` 在 PyQt6 6.7+ 返回 `bool`，6.6 返回 `None`**：写事件回调时要按"可能非 None"对待。

> Memory: [[pyqt6-sip-void-contract-2026-07-04]]（待创建）

---

## 验证

- ✅ `pip install -e ".[dev]"` → `aemeath` → 右键 → "💬 打开对话" → 不再崩溃（用户机器实测）
- ✅ `pytest` 51 passed
- ✅ `git log` 见下一条 commit
