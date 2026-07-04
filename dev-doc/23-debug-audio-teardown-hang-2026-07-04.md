# dev-doc/23 — pytest 整文件跑 hang（debug, deferred）

**日期**: 2026-07-04
**触发事件**: dev-doc/21 实施后跑 `pytest tests/test_integration.py` 整文件一次性跑会 hang（>30s 无返回）。
**严重度**: P2 — 不阻塞当前 dev-doc/21 提交，但影响日常迭代效率与 CI 可靠性。
**关联纪律**: dev-doc/22-decision-test-discipline-2026-07-04.md（2 次失败停手）

---

## 1. 症状

```bash
$ QT_QPA_PLATFORM=offscreen pytest tests/test_integration.py -q --tb=no
# ... 输出几十行 '.....' 后卡住，无 FAIL 也无 done
# 30s 超时被杀
```

具体表现：
- 整文件 pytest invocation 卡 30s+ 无返回
- 单个测试 0.4s 通过正常
- 子目录（tests/cli/, tests/config/, tests/pet/, tests/chat/, tests/utils/）整目录跑 ~30s 正常通过
- 跑 audio/QMediaPlayer 相关的测试后，下一个测试若涉及 Qt 资源清理就 hang

## 2. 已尝试的定位（不完整，**遵守 Rule 3 已停手**）

二分测试集合：

| 组合 | 结果 |
|------|------|
| 9 个非音频 music/lock 测试一起跑 | ✅ 通过 |
| 5 个 music lock 测试一起跑 | ✅ 通过 |
| 7 个 user_picks_* + lock 测试一起跑 | ✅ 通过 |
| `test_dialog_event_transitions_sync_window` + 5 个 music lock 测试 | ❌ hang |
| 单独跑 `test_dialog_event_transitions_sync_window` | ✅ 通过 |
| 单独跑任一 music lock 测试 | ✅ 通过 |

→ 死锁发生在 `test_dialog_event_transitions_sync_window` 之后的某个 music/QMediaPlayer 测试里，**与 QMediaPlayer teardown 在 Qt 主线程未释放 + 下一个测试 fixture 抢占 Qt 资源**的模式一致。

**未进一步定位**：遵守 dev-doc/22 Rule 3，二分 5 次后停手，写本 doc 标 deferred。

## 3. 根因猜想（待验证）

```python
# tests/test_integration.py 里的 music 测试模式（典型）：
def test_user_picks_non_ameath_action_stops_music(qapp, monkeypatch):
    orch = build_app(show_window=False)
    # ... 可能启动 QMediaPlayer
    # 测试结束 → orch 销毁 → QMediaPlayer stop() → ?
```

根因：每个测试 `build_app(show_window=False)` 都新建一个 `Orchestrator`，里面有 `SoundManager` → `MusicPlayer` → `QMediaPlayer`。QMediaPlayer 在子线程跑，状态变化通过 signal 回主线程。如果主线程已经在执行下一个测试的 fixture 初始化，Qt 的信号队列可能死锁。

## 4. 临时 workaround（已可用）

### 方案 A：装 `pytest-forked`（推荐，立竿见影）

```bash
pip install pytest-forked
QT_QPA_PLATFORM=offscreen pytest tests/ -q --tb=line --forked
```

每个测试独立 subprocess，**完全绕开 Qt 资源跨测试泄漏**。缺点：启动慢（每测试 0.5s+ overhead），但**能跑通**就是胜利。

### 方案 B：跑子目录而非全文件

```bash
QT_QPA_PLATFORM=offscreen pytest tests/cli/ tests/config/ tests/pet/ tests/chat/ tests/utils/ -q
# 单跑 tests/test_integration.py 单独（已确认 hang）
```

### 方案 C：CI 阶段跳过该文件

`.github/workflows/ci.yml` 或 `justfile`：
```yaml
- run: pytest tests/ --ignore=tests/test_integration.py
```

短期接受 integration tests 不进 CI；手动跑。

## 5. 中期修复（不在本批做）

### 5.1 测试 fixture 隔离

`tests/test_integration.py` 加全局 autouse fixture：

```python
@pytest.fixture(autouse=True)
def isolate_qt_resources():
    yield
    # 强制处理 Qt 事件队列，确保 QMediaPlayer signal 全部消化
    from PyQt6.QtCore import QCoreApplication
    QCoreApplication.processEvents()
    QCoreApplication.processEvents()  # 二次确保
```

### 5.2 Orchestrator teardown hook

`aemeath/main.py:Orchestrator.__del__` 或 `close()` 加：

```python
def close(self):
    if self.sound and self.sound.music:
        self.sound.music.player.stop()  # 显式停 QMediaPlayer
    # 等待 mediaPlayer 真的进 StoppedState 再返回
```

### 5.3 升级到 `pytest-qt`

`pytest-qt` 提供 `qtbot` fixture + 自动处理 Qt 事件循环 + 跨测试清理。社区标准。

## 6. 决策

| 选项 | 决定 | 理由 |
|------|------|------|
| 立即修 hang | ❌ 延后 | dev-doc/22 Rule 3：二分 5 次已到顶；不影响 dev-doc/21 提交 |
| 手写 XML skip 表 | ❌ 已拒绝 | 见 dev-doc/22 §3 |
| 装 `pytest-forked` 临时 workaround | ⏳ 待用户决定 | 不装也能 dev，只影响 CI |
| 装 `pytest-testmon` 做增量测试 | ⏳ 待用户决定 | dev-doc/22 §3.3 提议 |
| 中期修 hang（fixture/teardown） | 📋 立项 dev-doc/24 | 需要单独会话聚焦，不在本次烧 token |

## 7. 不在 dev-doc/22 之后立刻修的原因

按 dev-doc/22 Rule 1-3：
- dev-doc/21 已提交，用户在等复测
- hang 修需要进入 `pet/sound_manager.py` 或 `aemeath/main.py:Orchestrator.__del__`，**改源码需要新一轮测试验证 → 又要烧 token**
- 现在做性价比低；用户复测有 bug 再修，没 bug 就等 dev-doc/24

## 8. 复测时如果 hang 影响你

```bash
# 用 workaround A（推荐）
pip install pytest-forked
QT_QPA_PLATFORM=offscreen pytest tests/ -q --tb=line --forked

# 或方案 B（最快）
QT_QPA_PLATFORM=offscreen pytest tests/cli/ tests/config/ tests/pet/ tests/chat/ tests/utils/ -q
```

## 9. 关联

- dev-doc/22-decision-test-discipline-2026-07-04.md：触发本 doc
- dev-doc/21-handoff-dev-doc-20-2026-07-04.md：撞上 hang 的背景
- 未来 dev-doc/24-debug-audio-teardown-hang-fix-...：根因修复
- CLAUDE.md §6.1 停止条件：hang 应作为触发条件之一，但当前规则"5 报错"未覆盖 hang