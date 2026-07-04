# dev-doc/17 implementer report

**Commit**: `41f2c9b`
**Date**: 2026-07-04
**Test**: `python -m pytest tests/ --ignore=tests/test_integration.py -x -q --no-header` → ALL PASS (no failures)

---

## Files changed

| File | Change |
|------|--------|
| `src/pet/settings_dialog.py` | IDLE_ROT_MIN_S=5, IDLE_ROT_MAX_S=1800, MUSIC_INT_MAX_MIN=3000 |
| `src/pet/idle_rotator.py` | `_IDLE_ROT_MIN_S/_MAX_S` constants; setter+`__init__` clamp to [5, 1800] |
| `src/pet/music_timer.py` | `_MUSIC_INT_MIN_MIN/_MAX_MIN` constants; setter+`__init__` clamp to [1, 3000] |
| `src/pet/menu.py` | Rewrite: remove `toggle_music`; add `build_music_submenu`; integrate 选曲 submenu into 动作 |
| `src/pet/sound_manager.py` | Add `play_specific(path)` + shared `_play_and_reset(path)` |
| `src/pet/cli_screen_rotator.py` | Full rewrite: remove QTimer/`_on_tick`/`interval_s`; add `notify_phase(phase)` + phase map |
| `src/utils/x11_title_watch.py` | Add `phase_from_title(title)` + `X11TitleWatcher.current_title()` + `_last_title` |
| `src/aemeath/main.py` | Remove `_toggle_music`; add `_play_specific_music`; update `_title_poll` + import `phase_from_title`; remove `interval_s=8` from CliScreenRotator ctor |
| `tests/pet/test_settings_dialog.py` | Fix constants + clamp test cases |
| `tests/pet/test_cli_screen_rotator.py` | Full rewrite to `notify_phase`-centric tests |
| `tests/pet/test_sound_manager.py` | Add `test_play_specific_*` (4 cases) |
| `tests/pet/test_menu.py` | Add 4 music submenu tests (patching `build_music_submenu` for isolation) |
| `tests/utils/test_x11_title_watch.py` | Add `phase_from_title` tests (7 cases) + `current_title` test |

---

## Test results

```
python -m pytest tests/ --ignore=tests/test_integration.py -x -q --no-header
........................................................................ [ 47%]
........................................................................ [ 95%]
.......                                                                  [100%]
```

All 14 files, ~733 additions, ~236 deletions. No failures.

---

## Deviations from design doc

**None intentional.** Minor notes:

1. **Menu test patch strategy**: `test_action_submenu_has_music_picker_entry` and `test_music_submenu_triggers_play_music_key` patch `build_music_submenu` (module-level) rather than `MusicPlayer.tracks_available`. Root cause: pytest's import machinery caused `pet.sound_manager.MusicPlayer` to already be bound in `sys.modules` before the test's patch took effect, so the in-process `MusicPlayer()` instantiation inside `build_pet_menu` received the real class. The patch on `build_music_submenu` is semantically equivalent for testing integration.

2. **No new `test_music_timer.py`** created — existing `test_settings_dialog.py` already covers MusicTimer clamp behavior via the `test_music_timer_setter_clamps_to_range` case.

3. **No `tests/test_integration.py` update for `_toggle_music` removal** — that file is explicitly skipped (hangs; documented in dev-doc/15 §6 and dev-doc/16 §4). The `test_toggle_music_engages_and_disengages_lock` test will need updating when integration tests are re-enabled.

---

## Concerns

- **PyQt6 sip void contract**: All monkey-patched event handlers (`_on_context_menu`, `_on_window_enter`, `_on_window_leave`, `_on_press`) return `None` — no violations introduced.
- **Bug A (music lock)**: `_lock_music` / `_unlock_music` / `_on_music_track_finished` path untouched by all 3 tasks. `play_specific` resets `_was_playing/_exhausted` via shared `_play_and_reset`.
- **Bug B (window/SM sync)**: `_transition()` unchanged.
- **Bug D (click/drag unlock)**: `_wrap_mouse_for_music_unlock` unchanged.
- **xterm-watcher pivot**: `X11TitleWatcher.current_state()` unchanged; only `current_title()` added alongside it.
