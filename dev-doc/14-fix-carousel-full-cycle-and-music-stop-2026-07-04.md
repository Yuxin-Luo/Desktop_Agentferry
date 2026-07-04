# 修复：carousel 全 6 个动作 + 离开 ameath 停音乐（2026-07-04）

> 用户报告 4 个新症状：
> 1. 右键 🕶 ameath 后没显示 ameath.gif，但 mp3 在响。
> 2. ameath 切到其它动作后音乐应该停（现在放完才停）。
> 3. 退出 CC 任务时正常触发 ameath（OK，标记无问题）。
> 4. 修改设置后"ameath 不会自动切换动作"，只有第一次右键 idle1 正常。
>
> 结论：**Bug 1 和 Bug 4 是同一个根因**。Bug 4 不是设置坏了 carousel，而是 Bug 1 让 carousel 永远不显示 ameath.gif，用户感觉"ameath 不切换"。

---

## 1. 🐛 Bug 1 根因：`set_idle_variant` 只认 4 个 idle

**症状**：右键 🕶 ameath → 显示 `idle2.gif` 不是 `ameath.gif`。

**根因链**（dev-doc/13 §3 把 carousel 扩到 6 个动作，但 `PetWindow.set_idle_variant` 没跟上）：

```python
# IdleRotator._on_tick → _set_variant(idx)
#                                  ↓
# _on_idle_variant_changed(idx) in main.py
#   → self.window.set_idle_variant(idx)
#                                  ↓
# PetWindow.set_idle_variant(idx)        [src/pet/window.py:92]
#   → gif_for_idle_variant(idx)         [animation_player.py:70]
#     → IDLE_VARIANT_FILES[idx % 4]     ← 只有 4 个文件
```

| idx | ACTIONS[idx] | `set_idle_variant(idx)` 旧行为 | `play_action(idx)` 新行为 |
|---|---|---|---|
| 0 | idle1 | idle1.gif ✓ | idle1.gif ✓ |
| 1 | idle2 | idle2.gif ✓ | idle2.gif ✓ |
| 2 | idle3 | idle3.gif ✓ | idle3.gif ✓ |
| 3 | idle4 | idle4.gif ✓ | idle4.gif ✓ |
| **4** | **drag** | **idle1.gif** ❌ (4%4=0) | **drag.gif** ✓ |
| **5** | **ameath** | **idle2.gif** ❌ (5%4=1) | **ameath.gif** ✓ |

用户点 ameath（idx=5）→ 短暂显示 ameath.gif（`_play_action` 调了 `window.play_action("ameath")`），紧接着 `idle_rotator.trigger("ameath")` → `_set_variant(5)` → `set_idle_variant(5)` → **覆盖回 idle2.gif**。

**为什么测试没抓到**：
- `tests/pet/test_window_drag_and_variant.py` 只测了 `set_idle_variant(0..3)`，从未测过 idx 4 或 5。
- `tests/pet/test_play_action.py` 只测了 `window.play_action(name)` 路径。
- carousel 测试只断言 `set_variant_cb` 被调到 N 次，没断言窗口显示什么。

### 修复（[src/pet/window.py:92-107](src/pet/window.py#L92-L107)）

让 `set_idle_variant` 接受完整 6 个 idx：

```python
def set_idle_variant(self, idx: int) -> None:
    if self._state != PetState.IDLE or self._dragging_visual:
        return
    from .idle_rotator import ACTIONS
    if 0 <= idx < len(ACTIONS):
        self._swap_to_movie(gif_for_action(ACTIONS[idx]))   # ← 6-action 路径
    else:
        self._swap_to_movie(gif_for_idle_variant(idx))      # ← 老路径兜底
```

- **新行为**：idx 0..5 直接映射到 `ACTIONS`，通过 `gif_for_action` 走完整 6-action 表（含 drag/ameath）。
- **向后兼容**：idx > 5 走 `gif_for_idle_variant(idx)` = `IDLE_VARIANT_FILES[idx % 4]`，老的 `tests/pet/test_window_drag_and_variant.py` 测试一行没改也全过。
- **local import** 避免模块加载期循环依赖（idle_rotator 只 import state_machine + PyQt，无副作用）。

### 测试

```python
# tests/pet/test_window_drag_and_variant.py
def test_set_idle_variant_idx_4_shows_drag_gif(win): ...
def test_set_idle_variant_idx_5_shows_ameath_gif(win): ...
def test_set_idle_variant_out_of_range_falls_back_to_mod4(win):
    w.set_idle_variant(7)
    assert ... == "idle4.gif"   # 7 % 4 = 3
```

---

## 2. 🐛 Bug 2 根因：切走 ameath 不停音乐

**症状**：ameath 期间音乐响起，carousel 15s 后自动切到 idle1，**音乐继续放**到歌曲结束。

**根因**（[src/aemeath/main.py:427](src/aemeath/main.py#L427)）：`_on_idle_variant_changed` 切 GIF + 放语音，没管音乐。

ameath ⇄ 音乐是双向绑定（dev-doc/13 §4）：进入 ameath 触发音乐。但 **离开** ameath 时没有任何对称动作。

### 修复

```python
def _on_idle_variant_changed(self, idx: int) -> None:
    from pet.idle_rotator import ACTIONS
    if not (0 <= idx < len(ACTIONS)):
        return
    name = ACTIONS[idx]
    self.window.set_idle_variant(idx)
    self.sound.play_voice_for_action(name)
    # Bug 2: 离开 ameath 立刻停音乐（QMediaPlayer.stop() 幂等）
    if name != "ameath":
        self.sound.music.stop()
```

`_on_idle_variant_changed` 是 carousel 唯一出口（`_on_tick` 和 `trigger` 都走 `_set_variant` → 这里），所以这**一个**点覆盖了：
- Carousel 自动 tick 离开 ameath ✓
- 用户右键选其它动作（`_play_action` → `trigger(name)` → `_set_variant`）✓
- 不重复：ameath 自己的 tick（idx=5）→ `name == "ameath"` → 不调 stop ✓

**为什么用 `music.stop()` 而不是新增 is_playing flag**：
- `QMediaPlayer.stop()` 在没播放时是安全的 no-op
- 不增加状态字段、不增加 race condition
- 用户用 🕶 选 ameath → `_play_action` 自己调 `play_music_now()`；music.stop() 同帧不会被调到（idx==5 不满足条件）

### 测试（[tests/test_integration.py](tests/test_integration.py)）

```python
def test_carousel_tick_leaving_ameath_stops_music(qapp, monkeypatch):
    stops = []
    monkeypatch.setattr(orch.sound.music, "stop", lambda: stops.append(1))
    monkeypatch.setattr(orch.sound, "play_voice_for_action", lambda a: None)
    orch._on_idle_variant_changed(5)   # ameath: 不停
    orch._on_idle_variant_changed(0)   # idle1: 停
    assert stops == [1]

def test_carousel_tick_to_ameath_does_not_stop_music(...): ...
def test_user_picks_non_ameath_action_stops_music(...): ...
def test_user_picks_ameath_does_not_stop_music(...): ...
```

⚠️ **offscreen 模式陷阱**：必须在测试里 monkeypatch `play_voice_for_action`，否则真 QMediaPlayer 在 offscreen 下构造时会卡 FFmpeg 探测 wav metadata（同 dev-doc/13 §2 的 offscreen hang 问题）。之前的 test 套件靠 `player_factory` 注入绕开，新测试要手动 patch。

---

## 3. 🔍 Bug 4 根因（已合并到 Bug 1）

用户原话："即使修改了设置 ameath 也不会自动切换动作，只有第一次右键动作点击 idle1 时切换动作正常生效"。

**调查路径**：

1. 读 `interval_s.setter`（[src/pet/idle_rotator.py:53-58](src/pet/idle_rotator.py#L53-L58)）：
   ```python
   @interval_s.setter
   def interval_s(self, v: int) -> None:
       self._interval_s = max(1, int(v))
       self._timer.setInterval(self._interval_s * 1000)
       if self._timer.isActive():
           self._timer.start()   # 重启倒计时
   ```
   实现正确，符合 QTimer 语义。

2. 跑 `tests/pet/test_idle_rotator.py::test_idle_rotator_interval_s_setter_updates_timer`：通过 → setter OK。

3. **得出结论**：carouseltimer 一直在跑，但显示出来的 GIF 永远轮不到 ameath/drag（因为 Bug 1 让 idx 4/5 退回 idle1/2）。用户感觉"ameath 不会自动切换动作"是因为 **carousel 在循环，但 carousel 里 idx 4/5 的 GIF 被换掉了，肉眼看起来就是在 idle1~idle4 转**。

4. 验证：修完 Bug 1 后，carousel 会真的显示 drag.gif、ameath.gif，用户的感知"ameath 不切换"自然消失。

---

## 4. ✅ Issue 3（CC 任务退出触发 ameath）

STATE_GIFS 里 `CLI_CELEBRATE → ameath.gif`（dev-doc/13 §1）。CC 任务成功 → `EVENT.CC_DONE` → CLI_CELEBRATE 状态 → set_state(CLI_CELEBRATE) → ameath.gif ✓。 5s 后 `TIMEOUT_5S` → IDLE → carousel 接走。

用户报告"正常触发" → 这个路径没坏，**不做改动**。

---

## 5. 修改列表

| 文件 | 变更 |
|---|---|
| [src/pet/window.py:92-107](src/pet/window.py#L92-L107) | `set_idle_variant` 接受 0..5 完整 idx；越界兜底旧行为 |
| [src/aemeath/main.py:427-441](src/aemeath/main.py#L427-L441) | `_on_idle_variant_changed` 离开 ameath 调 `music.stop()` |
| [tests/pet/test_window_drag_and_variant.py](tests/pet/test_window_drag_and_variant.py) | +3 测试：idx 4 → drag、idx 5 → ameath、idx 7 → idle4 (mod 4) |
| [tests/test_integration.py](tests/test_integration.py) | +4 测试：tick 离开 ameath 停音乐、tick 到 ameath 不停、用户选非 ameath 停、用户选 ameath 不停 |

---

## 6. 测试结果

**134/134 通过**，4.42s。

之前：127（dev-doc/13） + 7 新增 = 134。

---

## 7. 留给 v2

- 状态机离开 IDLE（CHAT_ACTIVE / CLI_THINKING）也应该停音乐；目前用户没提，不主动加
- 音乐"已经播放完毕"vs"被强制打断"两种语义不分（都用 stop），v2 可以加 fade-out
- ameath.gif 太大了虽然 dev-doc/13 §5 限到 240px，但可以考虑换一张分辨率更小的源 GIF

---

## 8. 复测指引

`aemeath`：
- 右键 🕶 ameath → **ameath.gif 立刻显示** + mp3 响起
- 等 15s（默认 interval）→ carousel 自动切到 idle1 → **mp3 立刻停**
- 右键 idle1 → idle2 → idle3 → idle4 → **drag.gif**（扑动翅膀）→ **ameath.gif**（墨镜点头）→ 一直循环
- 右键 🕶 ameath 后立刻右键 idle2 → **mp3 立刻停**
- 调设置（5s 间隔）→ 等待 5s → 看到下一个 GIF

⚠️ **再次**：如果依然无声，看日志里的 `audio device: '...'` 行 —— PyQt6 6.11 在某些 X11 后端会 silent fail，HDMI/headphone 切换不响应时这条日志能直接定位（dev-doc/13 §2 的 `_audio_output` GC fix 仍然生效）。

---

## 9. 🧠 学到的事

**症状-根因距离可能比看起来远**：
- "音乐响 + ameath 不显示" → 用户感觉是 GIF 没切，实际是 GIF 切了又被覆盖
- "设置后 ameath 不切换" → 用户感觉是 carousel 不跑，实际是 carousel 跑了但视觉上看不出换了

Rule 3（找根因）在这里特别重要 —— 如果只改"ameath 不显示"是 5 行 patch 改成 `play_action`，但实际根因是 `set_idle_variant` 不认识 6 个动作。**改对地方 vs 改错地方，差的是 carousel 是否在视觉上真的 6-action 轮转**。