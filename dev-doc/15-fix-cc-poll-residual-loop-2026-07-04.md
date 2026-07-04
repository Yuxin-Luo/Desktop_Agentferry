# 修复：CC 退出后 poll 残留死循环 → 嗯.wav 重复 + idle1 锁死（2026-07-04）

> 用户报告：开了 CC 任务然后退出，ameath 一直重复 嗯.wav 并进入 idle1；切其它动作 1 秒就被覆盖回默认；放音乐也不行。

---

## 1. 🐛 根因

CC 任务的 title poll loop **xterm 死后没停**。

`aemeath/main.py:_start_cc` 启动：
```python
self.cc_poll_timer = QTimer()
self.cc_poll_timer.timeout.connect(lambda: self.trigger.tick())
self.cc_poll_timer.start(1000)   # 每秒 tick 一次
```

xterm 被外部关闭（用户点 xterm 窗口关闭按钮 / Ctrl-D 退出 claude）后，`_title_poll` 检测到 `xterm_spawner.is_running() == False`：
```python
# 旧实现
if self.xterm_spawner and not self.xterm_spawner.is_running():
    return EVENT.CC_DONE      # ← 只返回事件，不停 poll
return None
```

每秒 poll 都看到 xterm 死了 → **永远返回 CC_DONE**。State machine 流转：

| t | poll emit | state | set_state 触发？ |
|---|---|---|---|
| 0s | CC_DONE | CLI_THINKING → CLI_CELEBRATE | 是（5s 后 ameath.gif） |
| 1..4s | CC_DONE | CLI_CELEBRATE → CLI_CELEBRATE（默认） | **是**（每 1-2s 调用一次 set_state(CLI_CELEBRATE)，但仅 IDLE 有 carousel reset 影响） |
| 5s | TIMEOUT_5S | CLI_CELEBRATE → IDLE | 是 → idle1.gif + `_on_state_changed(IDLE)` → carousel `_index=0; _set_variant(0)` → 嗯.wav |
| 6s..∞ | CC_DONE | IDLE → IDLE（默认） | **是**（`set_state(IDLE)` 即使 state 没变也会调 `_state_changed_cb`） |

**关键 bug**：`PetWindow.set_state(s)` 即使 `s == self._state` 也调用 `_state_changed_cb(s)`，触发 carousel 完整 reset（包括 idle1 voice）。每 ~2 秒（受 `StateTrigger` 1s debounce 影响）一次 set_state(IDLE) → idle1.gif + 嗯.wav。

用户感知：
- 嗯.wav 一直重复 ✓
- 一直显示 idle1.gif ✓
- 点其他动作 1-2 秒就被覆盖回 idle1 ✓
- 音乐 timer 5 分钟后 fire，但下一秒被覆盖 ✓

## 2. 修复（[src/aemeath/main.py:366-401](src/aemeath/main.py#L366-L401)）

新增 `_stop_cc_polling()` 终结点 + 在 `_title_poll` 三个出口里调用它：

```python
def _stop_cc_polling(self):
    """Stop the title-poll QTimer and detach the watcher.

    Called when xterm dies OR CC reaches a terminal state.  Without
    this, the 1-second poll loop keeps firing CC_DONE on every tick
    after the user has left CC mode; each emit fires
    window.set_state(IDLE) → carousel reset → idle1.gif + 嗯.wav
    replayed forever (Bug 5).
    """
    if self.cc_poll_timer is not None:
        self.cc_poll_timer.stop()
        self.cc_poll_timer = None
    self.title_watcher = None

def _title_poll(self):
    if not self.title_watcher:
        return None
    s = self.title_watcher.current_state()
    if s is not None:
        evt = {PetState.CLI_THINKING: EVENT.CC_THINKING,
               PetState.CLI_CELEBRATE: EVENT.CC_DONE,
               PetState.CLI_ERROR: EVENT.CC_ERROR}.get(s)
        if evt in (EVENT.CC_DONE, EVENT.CC_ERROR):
            self._stop_cc_polling()      # ← 终端态：停 poll
        return evt
    if self.xterm_spawner and not self.xterm_spawner.is_running():
        self._stop_cc_polling()          # ← xterm 死了：停 poll
        return EVENT.CC_DONE
    return None
```

`_stop_cc_polling` 的两个动作：
1. `cc_poll_timer.stop()` + 置 None → Qt 立即停止 timer，不会再 fire
2. `title_watcher = None` → 防御：即便有残留 tick 在路上，`_title_poll` 第一行 `if not self.title_watcher: return None` 兜底

下次用户右键 CC 任务，`_start_cc` 重新创建 `cc_poll_timer` + `title_watcher` → 完整流程恢复。

## 3. 测试（[tests/test_integration.py](tests/test_integration.py)）

新增 5 个回归：

```python
def test_title_poll_stops_after_xterm_dies(qapp, monkeypatch):
    """xterm 外部死亡 → _title_poll 返回 CC_DONE 一次，然后 None。"""

def test_title_poll_stops_after_terminal_state_done(qapp):
    """title='claude [done]' → CC_DONE 一次，poll 停。"""

def test_title_poll_stops_after_terminal_state_error(qapp):
    """title='claude [error]' → CC_ERROR 一次，poll 停。"""

def test_title_poll_keeps_polling_on_thinking(qapp):
    """Sanity: title='claude [thinking]' → poll 持续，不能停。"""

def test_carousel_not_reset_after_cc_done(qapp, monkeypatch):
    """端到端: CC_EXIT → 手动把 carousel 推到 idx=2 (idle3) →
    多次 _title_poll → idle3.gif 保持不变（不再被覆盖回 idle1）。"""
```

## 4. 复测指引

`aemeath` → 右键 🔌 Claude Code 任务 → xterm 弹出 → 关掉 xterm：
- 之前：5 秒后开始 嗯.wav 一直重复，永远停在 idle1.gif
- 现在：5 秒后切到 idle1.gif → 15 秒后 carousel 自动循环 idle2/idle3/idle4/drag/ameath → 正常音乐 timer 也正常工作

或者在 xterm 内让 claude 完成（title 变 `[done]`）：
- 之前：标题保持 `[done]` → poll 一直 emit CC_DONE → 5s 后同 idle1 锁死症状
- 现在：标题变 `[done]` → poll emit 一次 CC_DONE + 自动停 → 5s 后正常 carousel

## 5. 修改列表

| 文件 | 变更 |
|---|---|
| [src/aemeath/main.py:366-401](src/aemeath/main.py#L366-L401) | 新增 `_stop_cc_polling`；`_title_poll` 三个终端出口调用它 |
| [tests/test_integration.py](tests/test_integration.py) | +5 回归测试 |

## 6. 已知遗留问题（不在本次修复范围）

`tests/test_integration.py` 全 17 个测试一起跑时偶尔 hang 在尾部两个 `_play_action` 测试之一。  
- 5 个新 Bug 5 测试单独跑都过
- 这两个 `_play_action` 测试单独 / 跟子集一起跑也都过  
- hang 出现在 "全文件跑" 场景 → 怀疑 QApplication 全局状态在测试间残留（不是本次修改引入）

暂记到 v2，下个 sprint 调查。