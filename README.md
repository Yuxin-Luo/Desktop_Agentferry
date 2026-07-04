# Aemeath

> **Linux AI 桌宠** —— 透明漂浮、爱弥斯形象、跟随 Claude Code 状态自动
> 切 8 段动画的桌面伴侣。GPL-3.0-or-later 开源。

**`aemeath`** is a slim, transparent Linux desktop pet that:

- 🎬 Drives its 8-state animation from your **running Claude Code session**
- 🔒 Enforces a hard **safe-zone whitelist** before any tool touches your files
- 💬 Offers a tiny **right-click chat window** for quick questions
- 🎵 Picks from a built-in music shelf (`assets/ameath/sound/music/`)
- ⚙ Built on **PyQt6 + the CC `stream-json` protocol** — no daemon, no Electron

Look how it behaves:

| Claude Code state   | Pet GIF          | What you see |
|--------------------|------------------|--------------|
| idle / waiting     | `idle1~4.gif`   | Sighing, wide-eyed, waving, cheering |
| reading a prompt   | `screen1.gif`   | Eager, ready |
| thinking + tool use | `screen2.gif`   | Tapping buttons |
| asking you a question | `screen3.gif` | Off-the-hook (you must reply!) |
| error / failure    | `screen4.gif`    | Crying |
| task done          | `ameath.gif`     | Sunglasses + heads-up |

---

## Table of contents

- [Highlights](#highlights)
- [Demo](#demo)
- [Install](#install)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Run the pet](#run-the-pet)
- [Test & develop](#test--develop)
- [Project layout](#project-layout)
- [Credits](#credits)
- [License](#license)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Roadmap](#roadmap)
- [Maintainer docs](#maintainer-docs)

---

## Highlights

- 🎯 **Live CC integration** — spawns `claude --input-format stream-json
  --output-format stream-json` and reads its event stream directly,
  with no xterm / tmux wrapper required.
- 🛡️ **Hard safe-zones** — every side-effect tool (`Write`, `Edit`,
  `Bash`, `MultiEdit`, `Copy`, `Delete`, `NotebookEdit`) is gated
  behind a popup. Read-only tools (`Read`, `Glob`, `Grep`, `LS`) are
  auto-allowed. **There is no "remember my choice" toggle** — see
  [`SECURITY.md`](SECURITY.md).
- 🧠 **Smart phase detection** — even when Claude replies in plain
  text (not via `AskUserQuestion`), a 4-screen pet UI switches
  correctly between `idle / thinking / asking / error` based on a
  rolling-text buffer scan
  ([`src/cli/event_mapper.py:phase_for_text`](src/cli/event_mapper.py)).
- 🔌 **Inline-friendly input** — option prompts become "please reply
  with A/B/1/2" hints in the dialog; nothing pops over your terminal.
- 🪪 **Honest licensing** — pet assets reused under upstream MIT
  (`ameath`/`sinlatansen`); code GPL-3.0-or-later; every ported
  reference file carries its own license header.
- 🐧 **Linux-first** — tested on Ubuntu 22.04.5 LTS, X11. Wayland is
  experimental; Windows / macOS are intentionally out of scope.

---

## Demo

![Aemeath demo GIF](docs/demo.gif)

> Demo GIF is a 30-second clip (3.6 MB, 720p @ 10 fps) trimmed from the
> full walk-through.  Original `.webm` is intentionally **not**
> tracked — see [`.gitignore`](.gitignore) — and the long-form version
> lives on Bilibili:

🎬 **[主参考视频 / Long-form walk-through (Bilibili)](https://www.bilibili.com/video/BV12rcMznEcG/)— [我的分享视频 / My Aemeath——linux 爱弥斯桌宠 代码开源(Bilibili)] https://www.bilibili.com/video/BV1N6MK6UEFQ/** 
     

What the pet **does** step by step (you'll see it in 30 seconds with
`just run`):

1. The pet appears on the desktop; `idle1~4.gif` cycles.
2. Right-click → **🔌 Claude Code 任务** → a dialog opens; CC spawns.
3. As you type into the dialog, the pet switches to `screen1.gif`
   (eager), then `screen2.gif` (thinking), streaming text in real time.
4. If Claude tries to delete a file or run a shell command, a modal
   popup asks **OK / Cancel**.  Side-effects are never implicit.
5. When Claude is done, the pet cheers (`ameath.gif`) for 5 s and
   returns to idle.

---

## Install

### 1. System packages (Ubuntu 22.04.5 LTS, X11)

```bash
sudo apt update
sudo apt install -y \
    libxcb-cursor0 libxcb-cursor-dev \
    libxcb-icccm4 libxcb-icccm4-dev \
    libxcb-keysyms1 libxcb-keysyms1-dev \
    libxcb-image0 libxcb-image0-dev \
    libxcb-randr0 libxcb-randr0-dev \
    libxcb-render-util0 libxcb-render-util0-dev \
    libxcb-shape0 libxcb-shape0-dev \
    libxcb-xfixes0 libxcb-xfixes0-dev \
    libxcb-xkb1 libxcb-xkb-dev
```

PyQt6 ≥ 6.5 requires `libxcb-cursor0` at *runtime*.  Missing this
makes the pet crash on launch (see [Troubleshooting](#troubleshooting)).

### 2. Claude Code CLI

```bash
# See https://docs.claude.com/en/docs/claude-code for the official installer.
curl -fsSL https://claude.ai/install.sh | sh
claude --version
```

### 3. Aemeath (editable install)

```bash
git clone https://github.com/Yuxin-Luo/Desktop_Agentferry
cd Desktop_Agentferry
pip install -e ".[dev]"
```

The `.[dev]` extras pull in `pytest`, `pytest-qt`, `pytest-forked`,
`isort`, and `flake8`.

### Optional: `just` task runner

```bash
# Cargo (recommended, installs to ~/.cargo/bin)
cargo install just
# or apt on Ubuntu 24.04+
sudo apt install just
```

`just` is purely a convenience — every command has a plain `bash`
equivalent shown in `[Test & develop](#test--develop)`.

---

## Quick start

```bash
# 0. (once) start the system-package install + CC install
#    (see [Install](#install))

# 1. clone + dev install
git clone https://github.com/Yuxin-Luo/Desktop_Agentferry
cd Desktop_Agentferry
pip install -e ".[dev]"

# 2. seed the safe-zone config
cp safe_zones.example.json ~/.config/agentferry/safe_zones.json
#   ^ edit this — fill in your project path and your Anthropic API key

# 3. launch
just run              # or: aemeath  (entry point)
```

On launch:

- The pet opens in the top-right of your screen (or wherever you last
  dragged it).
- 4 idle GIFs cycle (`idle1~4`).
- Right-click the pet for the menu:
  - 💬 **打开对话** — small chat window with a lightweight Anthropic
    Haiku client
  - 📁 **安全区设置** — open / edit your safe zones
  - 🔌 **Claude Code 任务** — start the CC sub-process
  - 🔊 **静音** — toggle voice / sound
  - 🎬 **动作** — pick a one-shot animation (`idle1/2/3/4/drag/ameath`)
  - 🎵 **选曲** — pick a background song from `assets/ameath/sound/music/`
  - ⚙ **设置** — adjust interval / scale / pass-through
  - 📋 **查看日志** — open the log file
  - ⏻ **退出**

---

## Configuration

| File (under `~/.config/agentferry/`) | Required? | Purpose |
|--------------------------------------|-----------|---------|
| `safe_zones.json`                    | ✅ | Whitelist + LLM endpoints — see [`safe_zones.example.json`](safe_zones.example.json) |
| `settings.json`                      | ⛏ optional | Side-effect-free tuning (safe-tools extras, voice enable, ... ) |

Minimal `safe_zones.json`:

```json
{
  "code_cli": {
    "base_url": "https://api.anthropic.com",
    "api_key": "sk-ant-...your-key...",
    "model": "claude-sonnet-5"
  },
  "chat_api": {
    "base_url": "https://api.anthropic.com",
    "api_key": "sk-ant-...same-key-or-different...",
    "model": "claude-haiku-4-5-20251001"
  },
  "safe_zones": [
    {"name": "projects", "path": "/home/<you>/projects", "default": true}
  ]
}
```

### Auto-allowed side-effect-free tools (`cc.safe_tools`)

Default whitelist: `{ Read, Glob, Grep, LS }`.  These never trigger a
popup.  Append-only:

```json
// ~/.config/agentferry/settings.json
{
  "cc": {
    "safe_tools": ["WebSearch", "WebFetch"]
  }
}
```

> ⚠️ Side-effect tools (`Write`, `Edit`, `Bash`, `Copy`, `Delete`,
> `MultiEdit`, `NotebookEdit`, `Shell`) **cannot** enter this list
> under any configuration — every such call requires a fresh
> permission popup.  See [`SECURITY.md §1.2`](SECURITY.md).

---

## Run the pet

```bash
just run                                       # common
python -m aemeath.main                         # equivalent
aemeath                                        # via entry point
QT_QPA_PLATFORM=offscreen aemeath              # headless (SSH-only)
```

### Switching LLMs

Edit `safe_zones.json` and add `backend: "opencode"` to `code_cli` to
use OpenCode CLI instead of Claude Code.

---

## Test & develop

```bash
just test             # full pytest (needs X11)
just test-qt          # QT_QPA_PLATFORM=offscreen pytest (CI / SSH)

just fmt              # python -m isort src tests
just lint             # python -m flake8 src tests
```

### Test discipline

> 🛑 Read
> [`dev-doc/22-decision-test-discipline-2026-07-04.md`](dev-doc/22-decision-test-discipline-2026-07-04.md)
> **before** running pytest — it explains the 3-question gate that
> prevents another 14-call pytest debug disaster.

Quick rules:

- Default to running **only** the test file for the source file you
  changed.
- Two pytest hang / fail in a row → stop, open a `dev-doc/N-debug-…`,
  switch to manual user testing.
- No XML skip tables — use discipline (and `pytest-testmon` for
  cross-session incremental runs).

---

## Project layout

```
Desktop_Agentferry/
├── Agent Rules.txt              ← project constitution
├── CLAUDE.md                    ← Claude (and any agent) handbook
├── README.md                    ← this file
├── pyproject.toml               ← packaging, deps, scripts
├── justfile                     ← task runner recipes
├── LICENSE                      ← GPL-3.0-or-later
├── CONTRIBUTING.md              ← how to PR
├── CODE_OF_CONDUCT.md           ← community standards
├── SECURITY.md                  ← safe-zone / safe-tools threat model
├── CHANGELOG.md                 ← release notes
├── LICENSES/                    ← third-party license texts + credits
├── assets/
│   └── ameath/                  ← ⭐ ameath upstream assets (MIT)
│       ├── gifs/                ← 10 animations
│       ├── sound/voice/         ← 8 voice cues (WAV)
│       ├── sound/music/         ← 4 background songs (MP3)
│       └── prompts/cc_protocol.md   ← auto-injected into CC
├── src/                         ← all Python code (Rule 8)
│   ├── aemeath/main.py          ← entry point + 8-state SM
│   ├── pet/                     ← window, GIF swap, screen rotator
│   ├── chat/                    ← standalone small chat dialog
│   ├── cli/                     ← CC runner + stream reader + dialog
│   ├── llm/                     ← Anthropic HTTP client
│   ├── config/                  ← safe-zones + dataclass settings
│   └── utils/                   ← logger + X11 helpers
├── tests/                       ← pytest (cli, config, pet, chat, utils)
├── dev-doc/                     ← design + debug + decision notes
├── Reference/                   ← read-only research dropbox
├── packaging/build.sh           ← wheel + sdist
└── Aemeath.desktop              ← XDG menu entry
```

---

## Credits

Aemeath stands on the shoulders of (in roughly decreasing influence):

| Project | Borrowed | License | Where |
|---------|----------|---------|-------|
| **[ameath](https://github.com/sinlatansen/ameath)** | Pet sprite + GIFs + voice line pairings | MIT | `assets/ameath/` |
| **[makocode](https://github.com/liebaojun/makocode)** | CC sub-process integration + risk confirmation pattern | MIT | `Reference/Code/makocode/` |
| **Sakura** | Proactive perception + plugin / memory patterns | MIT | `Reference/Code/Sakura/` |
| **OpenPet** | Agent → Pet control API design | GPL-3.0 | `Reference/Code/OpenPet/` |
| **Konqi-Pet** | Linux-native pet idiom | MIT | `Reference/Code/Konqi-Pet/` |
| **codepet** | Developer-grow-by-use mechanics | Apache-2.0 | `Reference/Code/codepet/` |
| **Alife** | Plugin hot-reload + token economy | AGPL-3.0 | `Reference/Code/Alife/` |
| **xpet** | Minimal C implementation reference | GPL-3.0 | `Reference/Code/xpet/` |

Each reference projects' full license text lives in
[`LICENSES/`](LICENSES/):

| File | Upstream project |
|------|----------------|
| `LICENSES/makocode-MIT.txt` | makocode |
| `LICENSES/Sakura-MIT.txt` | Sakura |
| `LICENSES/Konqi-Pet-MIT.txt` | Konqi-Pet |
| `LICENSES/OpenPet-GPL-3.0.txt` | OpenPet |
| `LICENSES/codepet-Apache-2.0.txt` | codepet |
| `LICENSES/Alife-AGPL-3.0.md` | Alife |
| `LICENSES/xpet-GPL-3.0.txt` | xpet |
| `LICENSES/ameath-ASSETS-CREDIT.md` | ameath (assets only, MIT) |

---

## License

- **Source code**: [GPL-3.0-or-later](LICENSE)
- **Assets** under `assets/ameath/`: MIT (from upstream
  [`sinlatansen/ameath`](https://github.com/sinlatansen/ameath)) —
  attribution preserved verbatim in
  [`LICENSES/ameath-ASSETS-CREDIT.md`](LICENSES/ameath-ASSETS-CREDIT.md).
- **Reference projects**: original licenses preserved in `LICENSES/`
  and noted in module docstrings (e.g. `cli/runner.py`,
  `cli/question_detector.py` carry `Adapted from makocode`).

---

## Troubleshooting

### 1. `aemeath`: `No module named 'src'`

Your `pip install -e ".[dev]"` either failed silently or installed to
a different venv.  Re-install:

```bash
pip uninstall aemeath -y
pip install -e ".[dev]"
which aemeath         # → current venv
aemeath --help
```

### 2. Startup crash: `qt.qpa.plugin: Could not load the Qt platform plugin "xcb"`

You are missing the `libxcb-*` system packages.  See
[Install §1](#1-system-packages-ubuntu-22045-lts-x11) for the full
list.

### 3. Headless / SSH / no desktop

```bash
QT_QPA_PLATFORM=offscreen aemeath
```

> Note: the pet won't *appear* — `offscreen` mode renders into a
> shadow buffer; useful for tests and CI only.

### 4. Tests hang / fail on `tests/test_integration.py`

Known pre-existing audio teardown deadlock (PyQt6 + QMediaPlayer).
See [`dev-doc/23`](dev-doc/23-debug-audio-teardown-hang-2026-07-04.md):

```bash
pytest tests/cli tests/config tests/pet tests/chat tests/utils -q
# OR the supported workaround:
QT_QPA_PLATFORM=offscreen pytest tests/ -q --tb=line --forked
```

### 5. Pet never reacts to CC

Verify in order:

1. CC actually runs: `ps aux | grep claude`
2. `~/.config/agentferry/safe_zones.json` has a `default` safe-zone
   whose `path` exists
3. `~/.local/share/aemeath/aemeath.log` (run with `INFO` level if
   needed) — look for "raw event" lines

### 6. Write rejected ("outside safe zone")

Aemeath will **never** write outside `safe_zones[].path`.  Common
reasons:

- typo or case mismatch in the path
- `~` / `$VAR` not expanded by the upstream tool — supply an
  absolute path
- `/tmp/` or `/etc/` — these are **permanently outside** any
  whitelist by policy.

---

## FAQ

### Is this safe to leave running?

Yes — but review the
[**threat model**](SECURITY.md) before turning on auto-allow for
custom tools.  Anything we haven't shipped defaults-open is locked.

### Can I add my own pet animation?

Yes — drop a `.gif` matching the existing pixel size into
`assets/ameath/gifs/`, then map it in
[`src/pet/animation_player.py:STATE_GIFS`](src/pet/animation_player.py)
*and* the action list in [`src/pet/idle_rotator.py:ACTIONS`](src/pet/idle_rotator.py).
Same for voice cues under `assets/ameath/sound/voice/` and music
under `assets/ameath/sound/music/` (the menu picks them up
automatically).

### Can it drive a non-Claude Code LLM?

Not yet — only `claude` (via `claude --input-format stream-json`) and
`opencode` (toggleable in `safe_zones.json`) are wired.  Adding a
third backend means implementing a new `CLIRunner` in
`src/cli/runner.py`; see the ABC there.

### Why no Windows / macOS support?

[X11 + `python-xlib`] is core to the title-watcher fallback
(`src/utils/x11_title_watch.py`) and the framing dance on
frameless-window drag.  Porting is **out of scope** until a future
maintainer asks.

### Why GPL?

We use MIT-licensed code from `makocode` (the CC sub-process driver)
and ameath-derived sprite frames — both are compatible with GPL-3.0+
but **not** with permissive downstream reuse.  If you fork, please
keep the license + the [`SECURITY.md`](SECURITY.md) threat model
intact.

---

## Roadmap

| Phase | What | Status |
|-------|------|--------|
| **1 (MVP)** | transparent pet + 4-screen SM + safe-zone + permission dialogs + small chat | ✅ shipped as 0.1.0 |
| **2** | PyInstaller single-file build + cross-session memory + plugin hot-reload + proactive perception | 📋 candidate |
| **3** | Wayland support + i18n + themeable assets + second backend | 📋 candidate |

Detailed plan: [`dev-doc/3-design-agentferry-mvp-2026-07-03.md`](dev-doc/3-design-agentferry-mvp-2026-07-03.md).

---

## Maintainer docs

These are the files **contributors / future maintainers** should
read first:

| Doc | What's in it |
|-----|--------------|
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | PR / branch / commit conventions |
| [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) | community standards |
| [`SECURITY.md`](SECURITY.md) | safe-zone + safe-tools threat model |
| [`CHANGELOG.md`](CHANGELOG.md) | release notes; pre-1.0 we bump minor aggressively |
| [`CLAUDE.md`](CLAUDE.md) | the hand-book any AI agent should read first |
| [`Agent Rules.txt`](Agent Rules.txt) | **project constitution** — don't argue with it |
| [`dev-doc/`](dev-doc/) | every non-trivial change has a trail here |

If you are a **Claude agent** about to do work in this repo, read
CLAUDE.md §4 (the standard task checklist) before touching `src/`.

---

*Last touched: 2026-07-05 — first public-draft README rewrite.*

*SPDX-License-Identifier: GPL-3.0-or-later*
