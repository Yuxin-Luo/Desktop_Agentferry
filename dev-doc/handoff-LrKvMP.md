# Handoff — Aemeath Phase 1 MVP Implementation

## TL;DR (next agent: read this first)

You are picking up **Aemeath (Linux AI 桌宠)** from a finished design+planning session. The user is `ruo`; project root is `/home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry/`. `src/` and `dev-doc/` are both empty (only what was created in this session is in them now). The next step is to **execute the 12-task implementation plan using subagent-driven-development** (one fresh subagent per task with two-stage review).

**Two committed-by-end-of-session artifacts already exist:**
- [dev-doc/3-design-agentferry-mvp-2026-07-03.md](dev-doc/3-design-agentferry-mvp-2026-07-03.md) — design doc, **approved by user**, status `已批准`
- [dev-doc/4-plan-agentferry-mvp-2026-07-03.md](dev-doc/4-plan-agentferry-mvp-2026-07-03.md) — 12-task implementation plan, **executable as-is**

**User explicitly chose subagent-driven execution** (over inline). Use the `superpowers:subagent-driven-development` skill when you start.

---

## Non-negotiable decisions (from the user, in this session)

These were approved during design review. **Do not re-litigate them.** Implement them.

| # | Decision | Where it lives in the plan |
|---|---|---|
| 1 | Tech stack = **Python 3.11 + PyQt6** | Task 1 `pyproject.toml`; replaces Tauri/Electron |
| 2 | Pet name = **"Aemeath"** (note double-e spelling) | Task 3 `Character.from_markdown` default; Task 11 / 12 wiring |
| 3 | Layout = dual window (Phase 1); **phase 2 = embed terminal** | Not in MVP plan; deferred |
| 4 | Pet reaction source = **dual-track** — primary B (CC `stream-json` stdout) + fallback A (xterm `_NET_WM_NAME` regex) | Task 7 (A watcher) + Task 8 (B runner + mapper) + Task 9 (StateTrigger OR with debounce) + Task 12 (orchestrator wiring) |
| 5 | **Reuse ameath GIF assets directly** (keep @_BLZ_ attribution) — do **not** AI-generate new sprites in MVP | Task 5 Step 1 (`cp Reference/Code/ameath/gifs/*`); license notes in `assets/ameath/README.md` + `LICENSES/ameath-ASSETS-CREDIT.md` |
| 6 | Chat LLM = Anthropic SDK + user's CC-Switch-style base_url/api_key/model config (user accepts online-only + ERROR_FALLBACK_PHRASE on any error, with `chat_errors.log`) | Task 2 config; Task 11 ChatRunner + dialog + history + errors |
| 7 | **No** observing user-typed terminal commands (only Claude Code state) — fallback A only kicks in when B is dead | Task 7 patterns; Task 12 orchestrator wiring |
| 8 | Risk operations: CC `--permission-mode default` first; then **secondary** confirmation dialog in our pet UI | Task 10 `permission_dialog.py` |
| 9 | Safe zones use `pathlib.Path.is_relative_to()` (NOT `str.startswith()` — defeats `../` traversal) | Task 10 `safe_zone.py` |
| 10 | License = GPL-3.0; every derived file gets attribution header | Task 1 LICENSE; Global Constraints in plan |

---

## Project structure (will be created by Task 1)

```
/home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry/
├── CLAUDE.md                          ← project rules, MUST RE-READ at start of every session
├── Agent Rules.txt                    ← highest priority after this handoff
├── Reference/Code/                    ← READ-ONLY references; never edit
│   ├── README.md                      ← project overview + §3 lookup table
│   ├── ameath/                        ← **your primary model** (single-file PyQt5 pet, MIT, @_BLZ_ assets)
│   ├── makocode/                      ← Claude Code CLI integration pattern (electron-main.js + server.js)
│   ├── Sakura/                        ← plugin SDK + risk confirmation UX
│   ├── OpenPet/                       ← Tauri pet control pattern (different stack, reference only)
│   ├── Konqi-Pet/                     ← Linux-native PyQt6 pet (you'll borrow most from here)
│   ├── codepet/                       ← dev-growth mechanic (Phase 2)
│   ├── Alife/                         ← plugin hot-reload pattern (Phase 2)
│   └── xpet/                          ← minimal C reference (skip)
├── src/  ← all code goes here (Rule 8)
│   ├── pet/   cli/   chat/   llm/   config/   utils/
├── tests/  ← mirroring src/
├── assets/ameath/  ← gif/font/sound + LICENSE notes
├── dev-doc/  ← this session's output (design + plan live here)
└── packaging/, Aemeath.desktop  ← Task 12
```

---

## Skills to use in the next session (in order)

1. `superpowers:using-superpowers` — mandatory opening of every session
2. **RE-READ `CLAUDE.md` + `Agent Rules.txt`** before anything else
3. `superpowers:subagent-driven-development` — **REQUIRED** for executing the 12-task plan; spawn one fresh subagent per task with two-stage review
4. `superpowers:verification-before-completion` — before claiming a task done
5. `superpowers:tdd` — every task in the plan is TDD (write test → run failing → implement → run passing → commit)
6. `superpowers:systematic-debugging` — if a task hits **5 consecutive failures** on the same approach, **stop auto-mode**, write `dev-doc/N-debug-*.md`, escalate to user (Rule 8)

---

## Plan + design recap (just enough to start Task 1)

The plan has 12 tasks. Each is a self-contained PR-sized chunk with full code, tests, and commit commands. Excerpted task list:

| # | Task | Estimated effort |
|---|---|---|
| 1 | Project skeleton (`pyproject.toml`, package layout, `pytest`, qt offscreen fixture, `LICENSE`, `README.md`) | 1-2 hr |
| 2 | Config + safe-zone wizard | 2-3 hr |
| 3 | Character system (`CHARACTER.md` parser → system prompt) | 1 hr |
| 4 | Pet state machine (8-state enum + total transition table) | 1-2 hr |
| 5 | PetWindow + animation_player (transparent / drag / scale / mouse pass-through) | 3 hr |
| 6 | Right-click menu + hover bubble | 1-2 hr |
| 7 | X11 title bar watcher (fallback track A) | 2 hr |
| 8 | ClaudeCodeRunner + event mapper (primary track B) | 3-4 hr |
| 9 | StateTrigger OR (dual-track union with debounce) | 1-2 hr |
| 10 | safe_zone enforcement + permission dialog | 2 hr |
| 11 | Chat dialog + ChatRunner (Anthropic SDK) + history + ERROR_FALLBACK_PHRASE | 3-4 hr |
| 12 | Main orchestrator + X11 binding + integration smoke + packaging | 4-6 hr |

**Phasing recommendation:** if context/tokens are tight, ship Task 1 → Task 5 first, then iterate. Each task ends with `git commit`, so rollback is granular.

---

## Open questions / loose ends surfaced in this session

These are real and should be flagged to the user during execution if they become blocking:

1. **Per-state timeout driver**: state machine has `TIMEOUT_5S/2S/60S` transitions, but **no plan-level wiring for QTimer to emit them**. Plan §4 of Task 12 leaves this to orchestrator. If Task 12 doesn't naturally get a timer loop in orchestrator, you may need a small follow-up:
   - Add `Orchestrator._state_timeout_watch` that on each `set_state` schedules `QTimer.singleShot(timeout_ms, lambda: sm.on_event(TIMEOUT_X))`
   - OR extend `StateTrigger` (Task 9) with timeout awareness
   - Pick the smaller one at execution time; default per the plan = orchestrator-level helper.
2. **xterm XID resolution** (Task 12 `_start_cc`): placeholder `xterm_xid=0`. Real resolution needs `subprocess.Popen` with stdout to a pipe + tracking child pid → window ID via `_NET_CLIENT_LIST` of root window. If user spawns Claude Code via right-click menu, you can grab the XID via `xdotool search --pid $pid` after spawn. This may need a Task 12 sub-step.
3. **Wiring between dialog and state machine**: Task 12 wires `ChatDialog.on_event_to_pet` to state machine events (`OPEN_CHAT`, `SEND_MSG`, etc.) — verify the `EVENT` enum in Task 4 contains all events the dialog emits (you may need to add `TIMEOUT_*` if dialog needs them).
4. **ameath GIF inventory**: Task 5 Step 1 says `cp Reference/Code/ameath/gifs/* assets/ameath/gifs/`. **Check the actual filenames** in `Reference/Code/ameath/gifs/` first; the constant `GIF_PATHS` in `animation_player.py` has names like `idle.gif`, `think.gif`, `celebrate.gif`, `sad.gif`, `tired.gif`. If upstream uses different names, adjust. If upstream is missing some (e.g. `tired.gif`), the spec says "graceful fallback: return empty QMovie" — pet will render blank during that state but won't crash.

---

## Things to NOT do (from project rules)

- ❌ Do **not** write code outside `src/` (Rule 8)
- ❌ Do **not** edit anything in `Reference/Code/*` (read-only reference; copy/paste into `src/` instead)
- ❌ Do **not** skip the dev-doc discipline — every new research/design/debug session gets a numbered file (Rule 6) and `references.json` updates (Rule 7)
- ❌ Do **not** add dependencies outside what's in plan's `pyproject.toml` without a plan amendment
- ❌ Do **not** delete or strip the @_BLZ_ attribution from ameath assets
- ❌ Do **not** use `str.startswith()` for path safety checks (Rule 3 / Global Constraint)
- ❌ Do **not** enter auto-mode past 5 same-method errors — escalate to user

---

## What's been verified working in the source tree

Nothing yet. Project is fresh: `src/` empty, `dev-doc/` empty (until this session populated it with the 2 design+plan files). `git` is **not initialized**; Task 1 Step 1 starts with `git init`.

---

## Minimum-viable first action (next agent)

If you want a single line of confidence-anchored action right away:

1. Open `superpowers:subagent-driven-development`.
2. Spawn a subagent for **Task 1 of the plan** ([dev-doc/4-plan-agentferry-mvp-2026-07-03.md](dev-doc/4-plan-agentferry-mvp-2026-07-03.md) §"Task 1: Project Skeleton & Dev Tooling").
3. Subagent should run `pip install -e ".[dev]"` and `pytest` at the end and report "1 passed" before declaring done.
4. On commit success, advance to Task 2.

If user asks "where are we" mid-stream, your answer should always reference the task number from the plan.

---

## Skills the next session might also benefit from

- `superpowers:requesting-code-review` — between tasks, when a subagent finishes, two-stage review before accepting (this is part of subagent-driven-development flow; mentioning for completeness)
- `superpowers:receiving-code-review` — when user pushes back on a subagent output
- `superpowers:test-driven-development` — already implicit in plan but useful to invoke explicitly when in doubt
- `find-skills` — if anything in plan execution feels ad-hoc, search before improvising

---

End of handoff. Good luck, next agent.
