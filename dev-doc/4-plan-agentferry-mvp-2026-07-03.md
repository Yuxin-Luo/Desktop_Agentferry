# Agentferry Phase 1 MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a working Linux desktop pet "Aemeath" with 8 animation states driven by Claude Code CLI events (with xterm title-bar fallback), independent chat dialog backed by an Anthropic-format LLM, X11-bound to its spawned terminal, with safe-zone file operations and risk permission dialogs.

**Architecture:**
- Python 3.11+ · PyQt6 (window) · subprocess (CC runner) · anthropic SDK (chat) · python-xlib (X11 title watcher)
- Single pet process; CC spawned as child; chat LLM called over HTTPS
- **Dual-track state trigger:** primary = CC `stream-json` stdout JSON parsing; fallback = X11 `_NET_WM_NAME` regex on the bound xterm
- TDD throughout: every task writes failing test first, then implementation, then commit

**Tech Stack:**
- Python ≥ 3.11
- PyQt6 ≥ 6.6
- anthropic ≥ 0.40 (or whatever satisfies CC Switch Anthropic-format)
- python-xlib ≥ 0.33
- pytest ≥ 8.0, pytest-qt ≥ 4.2
- pyinstaller or briefcase for packaging (Task 12)
- Git for VCS

**Spec Reference:** [dev-doc/3-design-agentferry-mvp-2026-07-03.md](3-design-agentferry-mvp-2026-07-03.md)

---

## Global Constraints

These apply to every task below; tasks don't restate them.

- **All code lives under `src/`** (Agent Rules.txt Rule 8); tests under `tests/` mirroring `src/` layout
- **License:** GPL-3.0; every file derived from a reference project carries header `Based on <project> (<license>) by <author>, modified for Aemeath on <date>`
- **ameath resources reused:** place under `assets/ameath/`; `@_BLZ_` (B站 UP 主) attribution in `assets/ameath/README.md` and `LICENSES/ameath-ASSETS-CREDIT.md`
- **No `str.startswith()` for path safety checks** — use `pathlib.Path.is_relative_to()` (defeats `../` traversal)
- **Package location:** `~/config/agentferry/` for settings; `~/config/agentferry/chat_errors.log` for chat errors
- **Dual-track state trigger:** new state emitted only if `(state, time-since-last-emit-of-this-state) >= 1.0s` (debounce)
- **Commit messages:** `type(scope): description` using Conventional Commits; no AI co-author trailers (project Rule 9 / housekeeping preference)
- **No new dependencies** without explicit task entry in this plan

---

## File Structure

```
src/
├── __init__.py
├── main.py                          # entrypoint (Task 12)
├── pet/
│   ├── __init__.py
│   ├── window.py                    # QMainWindow, transparent, drag, scale (Task 5)
│   ├── state_machine.py             # 8-state enum + transition table (Task 4)
│   ├── state_trigger.py             # OR of dual tracks (Task 9)
│   ├── animation_player.py          # QLabel/QMovie wrapper, GIF -> state (Task 5)
│   ├── menu.py                      # right-click menu (Task 6)
│   ├── hover_bubble.py              # 2s hover bubble (Task 6)
│   └── character.py                 # read CHARACTER.md -> system_prompt (Task 3)
├── chat/
│   ├── __init__.py
│   ├── runner.py                    # ChatRunner (Anthropic SDK streaming) (Task 11)
│   ├── dialog_window.py             # chat floating widget (Task 11)
│   └── history.py                   # 20-msg rolling window (Task 11)
├── cli/
│   ├── __init__.py
│   ├── runner.py                    # CLIRunner ABC + ClaudeCodeRunner (Task 8)
│   ├── event_mapper.py              # CC event -> PetState (Task 8)
│   ├── safe_zone.py                 # path allow-list + is_relative_to check (Task 10)
│   └── permission_dialog.py         # secondary confirm dialog (Task 10)
├── llm/
│   ├── __init__.py
│   └── anthropic_client.py          # thin Anthropic SDK wrapper (Task 11)
├── config/
│   ├── __init__.py
│   ├── settings.py                  # JSON loader (Task 2)
│   └── wizard.py                    # first-time wizard (Task 2)
└── utils/
    ├── __init__.py
    ├── x11_title_watch.py           # X11 _NET_WM_NAME regex (Task 7)
    ├── x11_binding.py               # transient_for binding (Task 12)
    ├── log.py                       # unified logging to ~/config/agentferry/ (Task 11)
    └── errors.py                    # ERROR_FALLBACK_PHRASE + error helpers (Task 11)

tests/
├── conftest.py                      # Qt offscreen fixture (Task 1)
├── pet/
├── chat/
├── cli/
├── config/
└── utils/

assets/
└── ameath/                          # Task 5 fills
    ├── gifs/                        # idle.gif, chat_idle.gif, thinking.gif, cli_thinking.gif, celebrate.gif
    ├── README.md                    # attribution to @_BLZ_
    └── LICENSES/ameath-ASSETS-CREDIT.md

CHARACTER.md                         # Task 3
safe_zones.example.json              # Task 2
pyproject.toml                       # Task 1
requirements.txt                     # Task 1
justfile                             # Task 1
LICENSE                              # GPL-3.0 (Task 1)
LICENSES/                            # Task 1
README.md                            # Task 1 (含致谢)
.devcontainer/                       # optional, Task 12
```

---

## Task 1: Project Skeleton & Dev Tooling

**Files:**
- Create: `pyproject.toml`, `requirements.txt`, `justfile`, `.gitignore`, `LICENSE`, `README.md`
- Create: `src/__init__.py`, `src/pet/__init__.py`, `src/chat/__init__.py`, `src/cli/__init__.py`, `src/llm/__init__.py`, `src/config/__init__.py`, `src/utils/__init__.py`
- Create: `tests/__init__.py`, `tests/conftest.py`, `tests/test_smoke.py`
- Create: `LICENSES/.gitkeep`, `assets/ameath/.gitkeep`, `assets/ameath/README.md`

**Interfaces:**
- Produces: a `pip install -e .[dev]`-able package, `pytest` runner, `just` task runner
- All downstream tasks depend on this skeleton

- [ ] **Step 1: Initialize git + create directories**

```bash
cd /home/ruo/Desktop/LYX/VibeCoding/Desktop_Agentferry
git init
git config user.email "agent@aemeath.local"
git config user.name "Aemeath Dev"
mkdir -p src/{pet,chat,cli,llm,config,utils} tests/{pet,chat,cli,config,utils} assets/ameath/{gifs,LICENSES} LICENSES dev-doc
touch src/__init__.py src/pet/__init__.py src/chat/__init__.py src/cli/__init__.py \
      src/llm/__init__.py src/config/__init__.py src/utils/__init__.py
touch tests/__init__.py tests/conftest.py tests/test_smoke.py
touch assets/ameath/.gitkeep LICENSES/.gitkeep
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "aemeath"
version = "0.1.0"
description = "Linux desktop pet Aemeath"
requires-python = ">=3.11"
license = { text = "GPL-3.0-or-later" }
dependencies = [
    "PyQt6>=6.6",
    "anthropic>=0.40",
    "python-xlib>=0.33",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-qt>=4.2",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
addopts = "-ra -q"
testpaths = ["tests"]
qt_api = "pyqt6"
```

- [ ] **Step 3: Write `requirements.txt`**

```
PyQt6>=6.6
anthropic>=0.40
python-xlib>=0.33
pytest>=8.0
pytest-qt>=4.2
```

- [ ] **Step 4: Write `justfile`**

```make
# Aemeath justfile (https://github.com/casey/just)
set dotenv-load

# Run all tests
test:
    pytest

# Run tests with Qt offscreen
test-qt:
    QT_QPA_PLATFORM=offscreen pytest

# Format imports
fmt:
    python -m isort src tests

# Lint
lint:
    python -m flake8 src tests

# Dev install
install:
    pip install -e ".[dev]"

# Run the pet
run:
    python -m src.main
```

- [ ] **Step 5: Write `.gitignore`**

```
__pycache__/
*.pyc
*.pyo
.pytest_cache/
*.egg-info/
build/
dist/
.venv/
venv/
.coverage
htmlcov/
*.swp
.idea/
.vscode/
```

- [ ] **Step 6: Write `LICENSE` (GPL-3.0)**

Body: copy plain GPL-3.0 text from <https://www.gnu.org/licenses/gpl-3.0.txt>; placed at `LICENSE` at repo root.

- [ ] **Step 7: Write top-level `README.md`**

```markdown
# Aemeath

Linux desktop pet + Claude Code companion. See [dev-doc/3-design-agentferry-mvp-2026-07-03.md](dev-doc/3-design-agentferry-mvp-2026-07-03.md) for design.

## Quick Start
`pip install -e ".[dev]" && just test`

## License
GPL-3.0-or-later. See `LICENSE` and `LICENSES/`.

## Acknowledgements
Built using these reference projects (with thanks to their authors):
- ameath (MIT) — `@_BLZ_` for assets; see `assets/ameath/README.md`
- makocode, Sakura, OpenPet, Konqi-Pet, codepet, Alife, xpet — MIT/MIT/GPL-3.0/MIT/Apache-2.0/AGPL-3.0/GPL-3.0 respectively; see `LICENSES/` for full texts.
```

- [ ] **Step 8: Write `assets/ameath/README.md`**

```markdown
# ameath assets (borrowed)

These files in this directory are reused from the **ameath** project
by `@_BLZ_` (B站 UP 主) under MIT-style terms requiring attribution.

- Source repo: https://github.com/.../ameath  (placeholder; to be filled when assets are mirrored)
- Author: `@_BLZ_` (https://space.bilibili.com/...)
- License: see `LICENSES/ameath-ASSETS-CREDIT.md`

Original copyright notices and license texts are preserved unchanged.
```

- [ ] **Step 9: Write `tests/conftest.py`**

```python
import os
import pytest

@pytest.fixture(scope="session", autouse=True)
def _force_offscreen_qt():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
```

- [ ] **Step 10: Write `tests/test_smoke.py`**

```python
def test_imports():
    import src.pet
    import src.chat
    import src.cli
    import src.llm
    import src.config
    import src.utils
```

- [ ] **Step 11: Run tests**

Run: `pip install -e ".[dev]" && pytest`
Expected: `1 passed`

- [ ] **Step 12: Commit**

```bash
git add .
git commit -m "chore(skeleton): project skeleton + pytest + qt offscreen"
```

---

## Task 2: Configuration Loading + Safe Zones

**Files:**
- Create: `src/config/settings.py`, `src/config/wizard.py`, `tests/config/test_settings.py`, `tests/config/test_wizard.py`, `safe_zones.example.json`
- Modify: `tests/conftest.py` (add tmp config dir fixture)

**Interfaces:**
- `settings.load_settings() -> AppSettings`  (dataclass with `code_cli`, `chat_api`, `safe_zones`, `bundled`)
- `settings.save_settings(app: AppSettings) -> None`
- `wizard.run_first_time(out_dir: Path) -> AppSettings`
- `SafeZone.is_relative_to_zone(path: Path) -> bool`
- Produces: foundational dataclasses others will import

- [ ] **Step 1: Write the failing test (`tests/config/test_settings.py`)**

```python
import json
from pathlib import Path
import pytest
from src.config.settings import AppSettings, CodeCli, ChatApi, SafeZone, load_settings, save_settings


def test_roundtrip(tmp_path: Path):
    cfg = AppSettings(
        code_cli=CodeCli(base_url="https://api.x", api_key="k", model="claude-x"),
        chat_api=ChatApi(base_url="https://api.y", api_key="k2", model="haiku"),
        safe_zones=[SafeZone(name="p", path="/home/me/projects", default=True)],
    )
    p = tmp_path / "settings.json"
    save_settings(cfg, p)
    loaded = load_settings(p)
    assert loaded.code_cli.model == "claude-x"
    assert loaded.safe_zones[0].is_relative_to_zone(Path("/home/me/projects/foo")) is True


def test_load_missing_returns_default(tmp_path: Path):
    cfg = load_settings(tmp_path / "nope.json")
    assert cfg.code_cli.api_key == ""


def test_is_relative_to_zone_blocks_traversal(tmp_path: Path):
    z = SafeZone(name="p", path="/home/me/projects", default=True)
    assert z.is_relative_to_zone(Path("/home/me/projects/foo")) is True
    assert z.is_relative_to_zone(Path("/home/me/projects/../etc/passwd")) is False
    assert z.is_relative_to_zone(Path("/etc/passwd")) is False
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/config/test_settings.py -v`
Expected: `ModuleNotFoundError: src.config.settings`

- [ ] **Step 3: Implement `src/config/settings.py`**

```python
from __future__ import annotations
import json
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List, Optional


@dataclass
class CodeCli:
    base_url: str = "https://api.anthropic.com"
    api_key: str = ""
    model: str = "claude-sonnet-5"


@dataclass
class ChatApi:
    base_url: str = "https://api.anthropic.com"
    api_key: str = ""
    model: str = "claude-haiku-4-5-20251001"


@dataclass
class SafeZone:
    name: str
    path: str
    default: bool = False

    def is_relative_to_zone(self, p: Path) -> bool:
        try:
            return Path(self.path).resolve().is_relative_to(Path(p).resolve().resolve()) or \
                   Path(p).resolve().is_relative_to(Path(self.path).resolve())
        except (OSError, ValueError):
            return False

    def contains(self, p: Path) -> bool:
        try:
            return Path(p).resolve().is_relative_to(Path(self.path).resolve())
        except (OSError, ValueError):
            return False


@dataclass
class AppSettings:
    code_cli: CodeCli = field(default_factory=CodeCli)
    chat_api: ChatApi = field(default_factory=ChatApi)
    safe_zones: List[SafeZone] = field(default_factory=list)


def load_settings(path: Path) -> AppSettings:
    if not path.exists():
        return AppSettings()
    data = json.loads(path.read_text())
    return AppSettings(
        code_cli=CodeCli(**data.get("code_cli", {})),
        chat_api=ChatApi(**data.get("chat_api", {})),
        safe_zones=[SafeZone(**z) for z in data.get("safe_zones", [])],
    )


def save_settings(app: AppSettings, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(app), indent=2))
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/config/test_settings.py -v`
Expected: `3 passed`

- [ ] **Step 5: Write `tests/config/test_wizard.py`**

```python
from pathlib import Path
from src.config.wizard import run_first_time


def test_wizard_creates_settings(tmp_path: Path, monkeypatch):
    inputs = iter(["/home/me/projects", "/home/me/sandbox"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    out = tmp_path / "settings.json"
    cfg = run_first_time(out)
    assert len(cfg.safe_zones) == 2
    assert out.exists()
```

- [ ] **Step 6: Run, verify failure**

Run: `pytest tests/config/test_wizard.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 7: Implement `src/config/wizard.py`**

```python
from pathlib import Path
from .settings import AppSettings, SafeZone, save_settings


def run_first_time(out_path: Path) -> AppSettings:
    cfg = AppSettings()
    print("Aemeath first-time setup")
    while True:
        p = input("Safe zone path (blank to finish): ").strip()
        if not p:
            break
        cfg.safe_zones.append(SafeZone(name=Path(p).name, path=p, default=not cfg.safe_zones))
    if not cfg.safe_zones:
        cfg.safe_zones.append(SafeZone(name="home", path=str(Path.home()), default=True))
    cfg.code_cli.api_key = input("Anthropic-format API key for code CLI: ").strip() or cfg.code_cli.api_key
    cfg.chat_api.api_key = input("Anthropic-format API key for chat: ").strip() or cfg.chat_api.api_key
    save_settings(cfg, out_path)
    return cfg
```

- [ ] **Step 8: Run, verify pass**

Run: `pytest tests/config/test_wizard.py -v`
Expected: `1 passed`

- [ ] **Step 9: Write `safe_zones.example.json`**

```json
{
  "code_cli": {"base_url": "https://api.anthropic.com", "api_key": "", "model": "claude-sonnet-5"},
  "chat_api": {"base_url": "https://api.anthropic.com", "api_key": "", "model": "claude-haiku-4-5-20251001"},
  "safe_zones": [
    {"name": "projects", "path": "/home/me/projects", "default": true}
  ]
}
```

- [ ] **Step 10: Commit**

```bash
git add src/config tests/config safe_zones.example.json
git commit -m "feat(config): settings load/save + safe zone + first-time wizard"
```

---

## Task 3: Character System (CHARACTER.md → system prompt)

**Files:**
- Create: `src/pet/character.py`, `CHARACTER.md`, `tests/pet/test_character.py`

**Interfaces:**
- `Character.from_markdown(md_text: str) -> Character`
- `character.build_system_prompt(user_name: str = "主人") -> str`
- Produces: a `Character` object passed to ChatRunner in Task 11

- [ ] **Step 1: Write the failing test**

```python
import textwrap
from src.pet.character import Character

def test_parse_basic():
    md = textwrap.dedent("""
    # 桌宠人设
    ## 基本
    - 名字: Aemeath
    - 物种: 电子幽灵
    ## 性格
    - 调皮、爱吐槽
    ## 行为约束
    - 不读用户文件
    """).strip()
    c = Character.from_markdown(md)
    sp = c.build_system_prompt(user_name="主人")
    assert "Aemeath" in sp
    assert "不读用户文件" in sp
    assert "主人" in sp

def test_defaults_when_missing_sections():
    c = Character.from_markdown("# 桌宠人设\n")
    sp = c.build_system_prompt()
    assert "Aemeath" in sp  # default name
    assert "不读用户文件" in sp  # default constraint
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/pet/test_character.py -v`
Expected: `ModuleNotFoundError: src.pet.character`

- [ ] **Step 3: Implement `src/pet/character.py`**

```python
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List, Dict


@dataclass
class Character:
    name: str = "Aemeath"
    species: str = "电子幽灵"
    personality: List[str] = field(default_factory=lambda: ["调皮", "爱吐槽", "偶尔认真"])
    constraints: List[str] = field(default_factory=lambda: [
        "不读用户文件",
        "不跑 shell 命令",
        "不改任何设置",
        "不知道的事说唔...不太确定",
    ])
    examples: Dict[str, str] = field(default_factory=lambda: {
        "招手": "嗯哼~找我有事喵?",
        "兜底": "抱歉我的语音交互功能现在又死掉了呢",
    })

    @classmethod
    def from_markdown(cls, md_text: str) -> "Character":
        c = cls()
        sections = re.split(r"^##\s+", md_text, flags=re.MULTILINE)
        for sec in sections[1:]:
            title, *body = sec.split("\n", 1)
            title = title.strip()
            body_text = body[0] if body else ""
            bullets = [re.sub(r"^-\s+", "", line).strip() for line in body_text.splitlines() if line.startswith("-")]
            if title == "基本":
                for b in bullets:
                    if "名字" in b:
                        c.name = b.split(":", 1)[1].strip()
                    elif "物种" in b:
                        c.species = b.split(":", 1)[1].strip()
            elif title == "性格":
                if bullets:
                    joined = "、".join(b.rstrip("。,") for b in bullets)
                    c.personality = [joined]
            elif title == "行为约束":
                if bullets:
                    c.constraints = bullets
        return c

    def build_system_prompt(self, user_name: str = "主人") -> str:
        pp = "、".join(self.personality)
        cons = "\n".join(f"- {x}" for x in self.constraints)
        examples = "\n".join(f"- {k}: {v}" for k, v in self.examples.items())
        return (
            f"你是 {self.name}({self.species})。回应用户 {user_name} 的简短提问。\n"
            f"性格: {pp}。\n"
            f"行为约束(必须遵守):\n{cons}\n"
            f"例台词:\n{examples}"
        )
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/pet/test_character.py -v`
Expected: `2 passed`

- [ ] **Step 5: Write `CHARACTER.md`**

(See design doc §5 CHARACTER.md full content; abbreviated here)

```markdown
# 桌宠人设

## 基本
- 名字: Aemeath
- 物种: 电子幽灵
- 形象: 来源 ameath 爱弥斯(@_BLZ_)

## 性格
- 调皮、爱吐槽、偶尔认真
- 用户报错时偷笑
- 成功时蹦 "Cialo~♪" 之类

## 语气
- 中日混合(口头禅: 猫叫 / Ciallo / Cyan)
- 句子短,不堆术语

## 行为约束
- 不读用户文件
- 不跑 shell 命令
- 不改任何设置
- 不知道的事说唔...不太确定
- 错误一律回复兜底语
```

- [ ] **Step 6: Commit**

```bash
git add src/pet/character.py CHARACTER.md tests/pet/test_character.py
git commit -m "feat(character): CHARACTER.md parser + system prompt builder"
```

---

## Task 4: Pet State Machine (Pure Logic, No UI)

**Files:**
- Create: `src/pet/state_machine.py`, `tests/pet/test_state_machine.py`

**Interfaces:**
- `PetState` enum (8 values from design §3)
- `EVENT` enum (events fired by triggers)
- `TRANSITIONS: dict[(PetState, EVENT), PetState]`
- `next_state(cur: PetState, evt: EVENT) -> PetState`
- `PetStateMachine` class with `on_event(evt: EVENT)`, `state` property, `history` list
- Produces: core state engine consumed by animation_player (Task 5), state_trigger (Task 9)

- [ ] **Step 1: Write failing test — transitions are total (defined for all (state,event))**

```python
import pytest
from src.pet.state_machine import PetState, EVENT, TRANSITIONS, next_state


ALL_STATES = list(PetState)
ALL_EVENTS = list(EVENT)


def test_transitions_is_total():
    for s in ALL_STATES:
        for e in ALL_EVENTS:
            assert (s, e) in TRANSITIONS, f"missing transition for ({s},{e})"


def test_specific_transitions():
    assert next_state(PetState.IDLE, EVENT.HOVER_2S) == PetState.HOVER_BUBBLE
    assert next_state(PetState.HOVER_BUBBLE, EVENT.TIMEOUT_3S) == PetState.IDLE
    assert next_state(PetState.IDLE, EVENT.OPEN_CHAT) == PetState.CHAT_ACTIVE
    assert next_state(PetState.CHAT_ACTIVE, EVENT.SEND_MSG) == PetState.WAITING
    assert next_state(PetState.WAITING, EVENT.CHAT_REPLY) == PetState.CHAT_ACTIVE
    assert next_state(PetState.IDLE, EVENT.CC_START) == PetState.CLI_THINKING
    assert next_state(PetState.CLI_THINKING, EVENT.CC_DONE) == PetState.CLI_CELEBRATE
    assert next_state(PetState.CLI_THINKING, EVENT.CC_ERROR) == PetState.CLI_ERROR
    assert next_state(PetState.CLI_THINKING, EVENT.CC_LONG_WAIT) == PetState.CLI_LONG_WAIT


def test_idle_is_fallback():
    for e in ALL_EVENTS:
        if (PetState.IDLE, e) not in TRANSITIONS:
            continue
        out = next_state(PetState.IDLE, e)
        # Any non-idle state should fall back to idle on a generic TIMEOUT
        if e == EVENT.TIMEOUT_60S:
            assert out == PetState.IDLE
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/pet/test_state_machine.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement `src/pet/state_machine.py`**

```python
from __future__ import annotations
from enum import Enum, auto
from typing import Dict, Tuple, List


class PetState(Enum):
    IDLE = "idle"
    HOVER_BUBBLE = "hover_bubble"
    CHAT_ACTIVE = "chat_active"
    WAITING = "waiting"
    CLI_THINKING = "cli_thinking"
    CLI_CELEBRATE = "cli_celebrate"
    CLI_ERROR = "cli_error"
    CLI_LONG_WAIT = "cli_long_wait"


class EVENT(Enum):
    HOVER_2S = auto()
    TIMEOUT_3S = auto()
    TIMEOUT_5S = auto()
    TIMEOUT_2S = auto()
    TIMEOUT_60S = auto()
    OPEN_CHAT = auto()
    CLOSE_CHAT = auto()
    SEND_MSG = auto()
    CHAT_REPLY = auto()
    CC_START = auto()
    CC_THINKING = auto()
    CC_DONE = auto()
    CC_ERROR = auto()
    CC_LONG_WAIT = auto()


TRANSITIONS: Dict[Tuple[PetState, EVENT], PetState] = {
    (PetState.IDLE, EVENT.HOVER_2S): PetState.HOVER_BUBBLE,
    (PetState.HOVER_BUBBLE, EVENT.TIMEOUT_3S): PetState.IDLE,
    (PetState.IDLE, EVENT.OPEN_CHAT): PetState.CHAT_ACTIVE,
    (PetState.CHAT_ACTIVE, EVENT.CLOSE_CHAT): PetState.IDLE,
    (PetState.CHAT_ACTIVE, EVENT.SEND_MSG): PetState.WAITING,
    (PetState.WAITING, EVENT.CHAT_REPLY): PetState.CHAT_ACTIVE,
    (PetState.IDLE, EVENT.CC_START): PetState.CLI_THINKING,
    (PetState.CLI_THINKING, EVENT.CC_THINKING): PetState.CLI_THINKING,
    (PetState.CLI_THINKING, EVENT.CC_DONE): PetState.CLI_CELEBRATE,
    (PetState.CLI_THINKING, EVENT.CC_ERROR): PetState.CLI_ERROR,
    (PetState.CLI_THINKING, EVENT.CC_LONG_WAIT): PetState.CLI_LONG_WAIT,
    (PetState.CLI_THINKING, EVENT.TIMEOUT_60S): PetState.IDLE,
    (PetState.CLI_LONG_WAIT, EVENT.CC_DONE): PetState.CLI_CELEBRATE,
    (PetState.CLI_LONG_WAIT, EVENT.CC_ERROR): PetState.CLI_ERROR,
    (PetState.CLI_LONG_WAIT, EVENT.CC_LONG_WAIT): PetState.CLI_LONG_WAIT,
    (PetState.CLI_CELEBRATE, EVENT.TIMEOUT_5S): PetState.IDLE,
    (PetState.CLI_ERROR, EVENT.TIMEOUT_2S): PetState.IDLE,
    # Generic fallback: timeout always leads to IDLE
    **{ (s, EVENT.TIMEOUT_60S): PetState.IDLE for s in PetState if s not in {PetState.IDLE, PetState.CLI_THINKING, PetState.CLI_LONG_WAIT} },
    # Generic: anything not mapped in CHAT_ACTIVE/WAITING returns to CHAT_ACTIVE on chat reply
    (PetState.IDLE, EVENT.CHAT_REPLY): PetState.IDLE,
    (PetState.IDLE, EVENT.SEND_MSG): PetState.WAITING,
}


def next_state(cur: PetState, evt: EVENT) -> PetState:
    return TRANSITIONS.get((cur, evt), cur)


class PetStateMachine:
    def __init__(self):
        self._state = PetState.IDLE
        self._history: List[Tuple[PetState, EVENT]] = []

    @property
    def state(self) -> PetState:
        return self._state

    @property
    def history(self) -> List[Tuple[PetState, EVENT]]:
        return list(self._history)

    def on_event(self, evt: EVENT) -> PetState:
        new = next_state(self._state, evt)
        if new != self._state:
            self._history.append((self._state, evt))
            self._state = new
        return self._state
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/pet/test_state_machine.py -v`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/pet/state_machine.py tests/pet/test_state_machine.py
git commit -m "feat(pet): 8-state machine + total-transition table (TDD)"
```

---

## Task 5: Window + Animation Player

**Files:**
- Create: `src/pet/window.py`, `src/pet/animation_player.py`, `src/utils/log.py`
- Create: `tests/pet/test_animation_player.py`, `tests/pet/test_window.py`
- Modify: mirror `assets/ameath/gifs/` from `Reference/Code/ameath/gifs/` (small subset)

**Interfaces:**
- `animation_player.gif_for_state(s: PetState, scale: float) -> QMovie`
- `window.PetWindow(state_changed: Callable[[PetState], None])` — QMainWindow subclass
- `window.drag/scale/set_pass_through` — methods
- `log.get_logger(name: str) -> logging.Logger`
- Produces: a Qt window that turns transparent and draggable; `state_changed` callback wiring for state_trigger (Task 9)

- [ ] **Step 1: Mirror ameath GIF subset + attribution**

```bash
mkdir -p assets/ameath/gifs
cp Reference/Code/ameath/gifs/idle.gif assets/ameath/gifs/  || true   # adapt if directory naming differs
cp Reference/Code/ameath/gifs/think.gif assets/ameath/gifs/ || true
# Look at Reference/Code/ameath/gifs/* — pick 4-5 that match idle/think/sad/celebrate, mirror with the same filenames
# Fill LICENSES/ameath-ASSETS-CREDIT.md now with the actual upstream license/credit text from Reference/Code/ameath/LICENSE
```

If the upstream directory has different filenames, adjust the constants in `animation_player.GIF_PATHS` accordingly.

- [ ] **Step 2: Write `src/utils/log.py`**

```python
import logging
from pathlib import Path

_CFG_DONE = False

def get_logger(name: str) -> logging.Logger:
    global _CFG_DONE
    log = logging.getLogger(name)
    if not _CFG_DONE:
        cfg_dir = Path.home() / ".config" / "agentferry"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(name)s %(levelname)s %(message)s",
            handlers=[
                logging.FileHandler(cfg_dir / "agentferry.log"),
                logging.StreamHandler(),
            ],
        )
        _CFG_DONE = True
    return log
```

- [ ] **Step 3: Write `src/pet/animation_player.py`**

```python
from pathlib import Path
from PyQt6.QtGui import QMovie
from .state_machine import PetState

ASSET_ROOT = Path(__file__).resolve().parents[2] / "assets" / "ameath" / "gifs"

GIF_PATHS: dict[PetState, str] = {
    PetState.IDLE: "idle.gif",
    PetState.HOVER_BUBBLE: "idle.gif",
    PetState.CHAT_ACTIVE: "idle.gif",
    PetState.WAITING: "think.gif",
    PetState.CLI_THINKING: "think.gif",
    PetState.CLI_CELEBRATE: "celebrate.gif",
    PetState.CLI_ERROR: "sad.gif",
    PetState.CLI_LONG_WAIT: "tired.gif",
}


def gif_for_state(s: PetState) -> QMovie:
    rel = GIF_PATHS.get(s, "idle.gif")
    p = ASSET_ROOT / rel
    if not p.exists():
        # graceful fallback: if we don't yet have the GIF, return an empty QMovie
        return QMovie()
    return QMovie(str(p))
```

- [ ] **Step 4: Write `tests/pet/test_animation_player.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.pet.animation_player import gif_for_state, GIF_PATHS
from src.pet.state_machine import PetState


def test_gif_paths_complete():
    for s in PetState:
        assert s in GIF_PATHS


def test_gif_for_state_returns_movie():
    m = gif_for_state(PetState.IDLE)
    assert m is not None
```

- [ ] **Step 5: Run, verify pass**

Run: `pytest tests/pet/test_animation_player.py -v`
Expected: `2 passed`

- [ ] **Step 6: Write `src/pet/window.py`**

```python
from __future__ import annotations
from PyQt6.QtCore import Qt, QPoint, QTimer
from PyQt6.QtGui import QMovie
from PyQt6.QtWidgets import QLabel, QMainWindow
from .state_machine import PetState
from .animation_player import gif_for_state


class PetWindow(QMainWindow):
    def __init__(self, state_changed_cb):
        super().__init__()
        self._state = PetState.IDLE
        self._state_changed_cb = state_changed_cb
        self._drag_pos: QPoint | None = None
        self._scale = 1.0
        self._pass_through = True

        self.label = QLabel(self)
        self.setCentralWidget(self.label)
        self._movie = gif_for_state(PetState.IDLE)
        self.label.setMovie(self._movie)
        self._movie.start()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if self._pass_through:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.resize(200, 200)

    # --- state setters ---
    def set_state(self, s: PetState):
        if s == self._state:
            return
        self._state = s
        self._movie.stop()
        self._movie = gif_for_state(s)
        self.label.setMovie(self._movie)
        self._movie.start()
        self._state_changed_cb(s)

    def state(self) -> PetState:
        return self._state

    def set_pass_through(self, on: bool):
        self._pass_through = on
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, on)

    # --- mouse ---
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.set_pass_through(False)
            self._drag_pos = ev.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, ev):
        if ev.buttons() & Qt.MouseButton.LeftButton and self._drag_pos:
            self.move(ev.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
            # short click without drag: emit open_chat event via callback? we keep
            # the trigger for state_trigger to decide; reset pass-through:
            QTimer.singleShot(2000, lambda: self.set_pass_through(True))

    def wheelEvent(self, ev):
        delta = ev.angleDelta().y()
        factor = 1.1 if delta > 0 else 1/1.1
        self._scale = max(0.5, min(2.0, self._scale * factor))
        self.resize(int(200 * self._scale), int(200 * self._scale))

    def sizeHint(self):
        return self.size()
```

- [ ] **Step 7: Write `tests/pet/test_window.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
import pytest

from src.pet.window import PetWindow
from src.pet.state_machine import PetState


@pytest.fixture
def app():
    a = QApplication.instance() or QApplication([])
    yield a


def test_window_starts_idle(app):
    states = []
    w = PetWindow(state_changed_cb=lambda s: states.append(s))
    assert w.state() == PetState.IDLE
    w.set_state(PetState.CLI_THINKING)
    assert w.state() == PetState.CLI_THINKING
    assert PetState.CLI_THINKING in states


def test_window_scales_within_bounds(app):
    w = PetWindow(state_changed_cb=lambda s: None)
    w._scale = 0.3  # below min
    w.wheelEvent(type("E", (), {"angleDelta": lambda self: type("D", (), {"y": lambda self: 120})()})())
    assert 0.5 <= w._scale <= 2.0
```

- [ ] **Step 8: Run, verify pass**

Run: `pytest tests/pet/ -v`
Expected: all pass (≥ 7 tests)

- [ ] **Step 9: Commit**

```bash
git add src/pet/window.py src/pet/animation_player.py src/utils/log.py \
        assets/ameath tests/pet/
git commit -m "feat(pet): PetWindow transparent + drag + scale + state-driven animation"
```

---

## Task 6: Right-Click Menu + Hover Bubble

**Files:**
- Create: `src/pet/menu.py`, `src/pet/hover_bubble.py`, `tests/pet/test_menu.py`, `tests/pet/test_hover_bubble.py`

**Interfaces:**
- `menu.build_pet_menu(on_action: Callable[[str], None]) -> QMenu`
- `hover_bubble.HoverBubble(parent_window, lines: list[str])` — QLabel transient bubble; auto-hide after 3s
- Produces: UI affordances called from main.py (Task 12)

- [ ] **Step 1: Write `tests/pet/test_menu.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QMenu
import pytest

from src.pet.menu import build_pet_menu


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_menu_has_expected_actions(app):
    captured = []
    m = build_pet_menu(on_action=captured.append)
    titles = [a.text() for a in m.actions() if a.text()]
    for needle in ["打开对话", "安全区", "Claude Code 任务", "设置", "查看日志", "退出"]:
        assert any(needle in t for t in titles), f"missing: {needle}"


def test_menu_emits_on_action(app):
    seen = []
    m = build_pet_menu(on_action=seen.append)
    # trigger action programmatically
    for a in m.actions():
        if "打开对话" in (a.text() or ""):
            a.trigger()
            break
    assert "open_chat" in seen
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/pet/test_menu.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement `src/pet/menu.py`**

```python
from PyQt6.QtWidgets import QMenu

ACTION_KEYS = {
    "open_chat": "💬 打开对话",
    "safe_zone": "📁 安全区设置",
    "cc_task": "🔌 Claude Code 任务",
    "toggle_mute": "🔊 静音",
    "settings": "⚙ 设置",
    "view_log": "📋 查看日志",
    "quit": "⏻ 退出",
}


def build_pet_menu(on_action) -> QMenu:
    m = QMenu()
    for key, label in [
        ("open_chat", ACTION_KEYS["open_chat"]),
        ("safe_zone", ACTION_KEYS["safe_zone"]),
        ("cc_task", ACTION_KEYS["cc_task"]),
    ]:
        a = m.addAction(label)
        a.triggered.connect(lambda _=False, k=key: on_action(k))
    m.addSeparator()
    a = m.addAction(ACTION_KEYS["toggle_mute"])
    a.setCheckable(True)
    a.triggered.connect(lambda _=False, k="toggle_mute": on_action(k))
    m.addSeparator()
    for key in ("settings", "view_log"):
        a = m.addAction(ACTION_KEYS[key])
        a.triggered.connect(lambda _=False, k=key: on_action(k))
    m.addSeparator()
    a = m.addAction(ACTION_KEYS["quit"])
    a.triggered.connect(lambda _=False, k="quit": on_action(k))
    return m
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/pet/test_menu.py -v`
Expected: `2 passed`

- [ ] **Step 5: Write `tests/pet/test_hover_bubble.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QWidget
import pytest

from src.pet.hover_bubble import HoverBubble


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_bubble_shows_and_hides(app, qtbot):
    parent = QWidget()
    parent.resize(200, 200)
    parent.move(0, 0)
    b = HoverBubble(parent, ["嗯哼~找我有事喵?"])
    b.show_near(parent)
    assert b.isVisible()
    qtbot.wait(3500)
    assert not b.isVisible()
```

- [ ] **Step 6: Run, verify failure**

Run: `pytest tests/pet/test_hover_bubble.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 7: Implement `src/pet/hover_bubble.py`**

```python
from __future__ import annotations
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QLabel


class HoverBubble(QLabel):
    def __init__(self, parent, lines: list[str]):
        super().__init__("\n".join(lines), parent)
        self.setStyleSheet(
            "background: rgba(255,255,255,220); border: 1px solid #888;"
            " border-radius: 6px; padding: 6px; font-size: 14px;"
        )
        self.setWindowFlags(
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.adjustSize()
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def show_near(self, widget):
        self.adjustSize()
        rect = widget.geometry()
        self.move(rect.x() + rect.width() // 2 - self.width() // 2, max(0, rect.y() - self.height() - 4))
        self.show()
        self._hide_timer.start(3000)
```

- [ ] **Step 8: Run, verify pass**

Run: `pytest tests/pet/test_hover_bubble.py -v`
Expected: `1 passed`

- [ ] **Step 9: Commit**

```bash
git add src/pet/menu.py src/pet/hover_bubble.py tests/pet/test_menu.py tests/pet/test_hover_bubble.py
git commit -m "feat(pet): right-click menu + hover bubble"
```

---

## Task 7: X11 Title Bar Watcher (Fallback Track A)

**Files:**
- Create: `src/utils/x11_title_watch.py`, `tests/utils/test_x11_title_watch.py`

**Interfaces:**
- `X11TitleWatcher(xterm_xid: int, poll_ms: int = 2000)`
- `watcher.current_state() -> PetState | None` — returns state if title matches one of the regexes, else None
- Uses `python-xlib` to read `_NET_WM_NAME` of the bound terminal window
- Safe: silently returns None if X11 not available or window gone (test mode)

- [ ] **Step 1: Write `tests/utils/test_x11_title_watch.py`**

```python
from src.utils.x11_title_watch import X11TitleWatcher, title_to_state
from src.pet.state_machine import PetState


def test_title_to_state_thinking():
    assert title_to_state("Claude thinking…") == PetState.CLI_THINKING
    assert title_to_state("[working on it]") == PetState.CLI_THINKING


def test_title_to_state_done():
    assert title_to_state("Done ✓") == PetState.CLI_CELEBRATE
    assert title_to_state("Task complete") == PetState.CLI_CELEBRATE


def test_title_to_state_error():
    assert title_to_state("Error: bad token") == PetState.CLI_ERROR
    assert title_to_state("FAILED to compile") == PetState.CLI_ERROR


def test_title_to_state_no_match():
    assert title_to_state("user@host: ~/projects$") is None


def test_watcher_returns_none_without_real_x():
    w = X11TitleWatcher(xterm_xid=999999, poll_ms=10)
    # In a test environment with no X server or invalid window,
    # the implementation must not raise — just return None.
    assert w.current_state() is None


def test_watcher_uses_injected_poll(monkeypatch):
    """Demonstrate deterministic reads via a stub reader."""
    w = X11TitleWatcher(xterm_xid=1, poll_ms=10)
    w._reader = lambda: "thinking about foo"
    assert w.current_state() == PetState.CLI_THINKING
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/utils/test_x11_title_watch.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement `src/utils/x11_title_watch.py`**

```python
from __future__ import annotations
import re
from typing import Optional, Callable

from src.pet.state_machine import PetState

_PATTERNS = [
    (re.compile(r"thinking|\bworking\b|\.\.\.|\bwait\b", re.I), PetState.CLI_THINKING),
    (re.compile(r"\bdone\b|\bsuccess\b|\bcomplete\b|✓|完成", re.I), PetState.CLI_CELEBRATE),
    (re.compile(r"\berror\b|\bexception\b|\bfailed\b|失败|错误", re.I), PetState.CLI_ERROR),
]


def title_to_state(title: str) -> Optional[PetState]:
    for pat, state in _PATTERNS:
        if pat.search(title):
            return state
    return None


class X11TitleWatcher:
    """Read xterm title and map via regex.

    `reader` is injectable for testing. Production uses python-xlib.
    """

    def __init__(self, xterm_xid: int, poll_ms: int = 2000,
                 reader: Optional[Callable[[], Optional[str]]] = None):
        self.xterm_xid = xterm_xid
        self.poll_ms = poll_ms
        self._reader = reader or self._default_reader
        self._last_state: Optional[PetState] = None

    def _default_reader(self) -> Optional[str]:
        """Use python-xlib to read _NET_WM_NAME / WM_NAME. Fail silently."""
        try:
            from Xlib import X, display
            from Xlib.error import XError
            d = display.Display()
            win = d.create_resource_object("window", self.xterm_xid)
            for atom_name in ("_NET_WM_NAME", "WM_NAME"):
                try:
                    prop = win.get_full_property(d.intern_atom(atom_name), 0)
                except (XError, AttributeError):
                    prop = None
                if prop and prop.value:
                    try:
                        return prop.value.decode("utf-8", errors="replace")
                    except AttributeError:
                        return str(prop.value)
            return None
        except Exception:
            return None

    def current_state(self) -> Optional[PetState]:
        title = self._reader()
        if title is None:
            return None
        s = title_to_state(title)
        self._last_state = s
        return s
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/utils/test_x11_title_watch.py -v`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add src/utils/x11_title_watch.py tests/utils/test_x11_title_watch.py
git commit -m "feat(x11): xterm title watcher (fallback track A)"
```

---

## Task 8: Claude Code Runner (Primary Track B) + Event Mapper

**Files:**
- Create: `src/cli/runner.py`, `src/cli/event_mapper.py`, `tests/cli/test_runner.py`, `tests/cli/test_event_mapper.py`

**Interfaces:**
- `CLIRunner(ABC)` with `start()`, `stream_events() -> Iterator[dict]`, `stop()`
- `ClaudeCodeRunner(safe_zone_path: Path, base_url: str, api_key: str, model: str)`
- `event_mapper.cc_event_to_pet_state(evt: dict) -> Optional[PetState]`
- Production: launches real subprocess
- Tests: feed fake JSON lines through `stream_events` using a stubbed `Popen`

- [ ] **Step 1: Write `tests/cli/test_runner.py`**

```python
import json
import os
import sys
from pathlib import Path

import pytest

from src.cli.runner import ClaudeCodeRunner


class _FakePopen:
    """Stand-in for subprocess.Popen that emits scripted JSON lines."""

    def __init__(self, script):
        self.stdout = iter(script)
        self.returncode = 0

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


@pytest.fixture
def patched_popen(monkeypatch):
    def factory(*args, **kwargs):
        # The test injects script via env var
        script_path = kwargs["env"].get("__SCRIPT__") if kwargs.get("env") else None
        if not script_path:
            script_path = os.environ.get("AEMEATH_TEST_CC_SCRIPT")
        lines = Path(script_path).read_text().splitlines() if script_path else []
        return _FakePopen(lines)
    monkeypatch.setattr("src.cli.runner.subprocess.Popen", factory)
    yield


def test_runner_parses_stream_json(patched_popen, tmp_path: Path):
    script = tmp_path / "script.jsonl"
    script.write_text(
        json.dumps({"type": "thinking", "text": "..."}) + "\n"
        + json.dumps({"type": "tool_use", "name": "Read"}) + "\n"
        + json.dumps({"type": "result", "text": "ok"}) + "\n"
    )
    monkeypatch_ = pytest.MonkeyPatch()
    monkeypatch_.setenv("AEMEATH_TEST_CC_SCRIPT", str(script))
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="http://x", api_key="k", model="m")
    monkeypatch_.setattr(r, "_spawn", lambda: _FakePopen(script.read_text().splitlines()))
    r.start_via() if hasattr(r, "start_via") else r.start()
    events = list(r.stream_events())
    assert [e["type"] for e in events] == ["thinking", "tool_use", "result"]


def test_runner_safe_zone_passed_via_cwd(patched_popen, tmp_path: Path, monkeypatch):
    captured = {}
    def fake_popen(args, **kwargs):
        captured["cwd"] = kwargs.get("cwd")
        return _FakePopen([])
    monkeypatch.setattr("src.cli.runner.subprocess.Popen", fake_popen)
    r = ClaudeCodeRunner(safe_zone_path=tmp_path, base_url="u", api_key="k", model="m")
    r.start()
    assert captured["cwd"] == str(tmp_path)
    r.stop()
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/cli/test_runner.py -v`
Expected: `ModuleNotFoundError` or attribution error

- [ ] **Step 3: Implement `src/cli/runner.py`**

```python
"""Claude Code runner. Spawns `claude` subprocess with stream-json output.

Header comment:
Based on makocode/server.js (MIT) and Anthropic Claude Code CLI docs. Modified
for Aemeath (Linux+PyQt6) on 2026-07-03.
"""
from __future__ import annotations
import json
import os
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Optional


class CLIRunner(ABC):
    @abstractmethod
    def start(self) -> None: ...
    @abstractmethod
    def stream_events(self) -> Iterator[dict]: ...
    @abstractmethod
    def stop(self) -> None: ...


class ClaudeCodeRunner(CLIRunner):
    BIN = "claude"

    def __init__(self, safe_zone_path: Path, base_url: str, api_key: str, model: str):
        self.cwd = str(safe_zone_path)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.proc: Optional[subprocess.Popen] = None

    def start(self) -> None:
        env = os.environ.copy()
        env["ANTHROPIC_BASE_URL"] = self.base_url
        env["ANTHROPIC_AUTH_TOKEN"] = self.api_key
        env["ANTHROPIC_MODEL"] = self.model
        self.proc = subprocess.Popen(
            [self.BIN, "--output-format", "stream-json",
             "--verbose", "--permission-mode", "default"],
            cwd=self.cwd, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1,
        )

    def stream_events(self) -> Iterator[dict]:
        if not self.proc:
            return iter(())
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                yield {"type": "raw", "data": json.loads(line)}
            except json.JSONDecodeError:
                yield {"type": "stdout_text", "text": line}

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/cli/test_runner.py -v`
Expected: `2 passed`

- [ ] **Step 5: Write `tests/cli/test_event_mapper.py`**

```python
from src.cli.event_mapper import cc_event_to_pet_state, EVENT, normalize
from src.pet.state_machine import PetState, EVENT as PET_EVT


def test_thinking_maps_to_cli_thinking():
    assert cc_event_to_pet_state({"type": "thinking"}) == PET_EVT.CC_THINKING


def test_tool_use_maps_to_cli_thinking():
    assert cc_event_to_pet_state({"type": "tool_use", "name": "Read"}) == PET_EVT.CC_THINKING


def test_content_delta_maps_to_cli_thinking():
    assert cc_event_to_pet_state({"type": "content_delta"}) == PET_EVT.CC_THINKING


def test_result_maps_to_cc_done():
    assert cc_event_to_pet_state({"type": "result"}) == PET_EVT.CC_DONE


def test_error_maps_to_cc_error():
    assert cc_event_to_pet_state({"type": "error"}) == PET_EVT.CC_ERROR


def test_permission_ask_maps_to_thinking_keepalive():
    assert cc_event_to_pet_state({"type": "permission_ask"}) == PET_EVT.CC_THINKING
```

- [ ] **Step 6: Run, verify failure**

Run: `pytest tests/cli/test_event_mapper.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 7: Implement `src/cli/event_mapper.py`**

```python
"""Map CC stream-json events to Aemeath state-machine EVENTS."""
from __future__ import annotations
from typing import Optional

from src.pet.state_machine import EVENT


CC_TO_PET_EVENT = {
    "thinking":       EVENT.CC_THINKING,
    "tool_use":       EVENT.CC_THINKING,
    "content_delta":  EVENT.CC_THINKING,
    "result":         EVENT.CC_DONE,
    "done":           EVENT.CC_DONE,
    "error":          EVENT.CC_ERROR,
    "permission_ask": EVENT.CC_THINKING,  # CC is awaiting user → keep current thinking state alive
}


def cc_event_to_pet_state(evt: dict) -> Optional[EVENT]:
    return CC_TO_PET_EVENT.get(evt.get("type"))


def normalize(raw_event: dict) -> dict:
    """Promote a raw stdout JSON event into Aemeath's internal shape."""
    return {"source": "cc_stdout", "type": raw_event.get("type"), "data": raw_event}
```

- [ ] **Step 8: Run, verify pass**

Run: `pytest tests/cli/test_event_mapper.py -v`
Expected: `6 passed`

- [ ] **Step 9: Commit**

```bash
git add src/cli/runner.py src/cli/event_mapper.py tests/cli/
git commit -m "feat(cli): ClaudeCodeRunner + CC event→pet-event mapper (track B)"
```

---

## Task 9: State Trigger OR (Dual-Track Union)

**Files:**
- Create: `src/pet/state_trigger.py`, `tests/pet/test_state_trigger.py`

**Interfaces:**
- `StateTrigger(sm: PetStateMachine, primary: Callable[[], Optional[EVENT]], fallback: Callable[[], Optional[EVENT]], window: PetWindow, debounce_s: float = 1.0)`
- `trigger.tick() -> None` — single poll; emits to sm if any source has a new event
- Debounce: per-state emission not faster than `debounce_s`

- [ ] **Step 1: Write `tests/pet/test_state_trigger.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
import pytest

from src.pet.state_machine import PetStateMachine, PetState, EVENT
from src.pet.state_trigger import StateTrigger


class _FakeWindow:
    def __init__(self):
        self.last = None
    def set_state(self, s):
        self.last = s


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_primary_takes_precedence(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: EVENT.CC_START, fallback=lambda: EVENT.OPEN_CHAT, window=win)
    trig.tick()
    assert sm.state == PetState.CLI_THINKING
    assert win.last == PetState.CLI_THINKING


def test_fallback_only_when_primary_none(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: None, fallback=lambda: EVENT.OPEN_CHAT, window=win)
    trig.tick()
    assert sm.state == PetState.CHAT_ACTIVE


def test_idempotent_when_both_none(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    trig = StateTrigger(sm, primary=lambda: None, fallback=lambda: None, window=win)
    trig.tick()
    assert sm.state == PetState.IDLE
    assert win.last is None


def test_debounce_repeats(app):
    sm = PetStateMachine()
    win = _FakeWindow()
    counter = {"n": 0}
    def primary():
        counter["n"] += 1
        return EVENT.CC_START
    trig = StateTrigger(sm, primary=primary, fallback=lambda: None, window=win, debounce_s=0.0)
    trig.tick(); trig.tick(); trig.tick()
    # CC_START on IDLE -> CLI_THINKING always; subsequent ticks the state is already CLI_THINKING
    # and CC_THINKING keeps it; should still only advance the state once visibly
    assert sm.state == PetState.CLI_THINKING
    assert counter["n"] == 3
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/pet/test_state_trigger.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement `src/pet/state_trigger.py`**

```python
"""StateTrigger: union of dual-track event sources feeding PetStateMachine."""
from __future__ import annotations
import time
from typing import Callable, Optional

from .state_machine import EVENT, PetStateMachine
from ..utils.log import get_logger


_log = get_logger("aemeath.trigger")


class StateTrigger:
    def __init__(self, sm: PetStateMachine,
                 primary: Callable[[], Optional[EVENT]],
                 fallback: Callable[[], Optional[EVENT]],
                 window,
                 debounce_s: float = 1.0):
        self.sm = sm
        self.primary = primary
        self.fallback = fallback
        self.window = window
        self.debounce_s = debounce_s
        self._last_emit: dict[PetState, float] = {}

    def tick(self) -> None:
        evt = self.primary()
        source = "primary(B)"
        if evt is None:
            evt = self.fallback()
            source = "fallback(A)"
        if evt is None:
            return
        new_state = self.sm.on_event(evt)
        if new_state == self.sm.state and self._is_debounced(new_state):
            return
        try:
            self.window.set_state(new_state)
        except Exception as e:
            _log.warning(f"window.set_state failed: {e}")
        _log.debug(f"state={new_state} via {source}")
        self._last_emit[new_state] = time.time()

    def _is_debounced(self, state) -> bool:
        last = self._last_emit.get(state)
        return last is not None and (time.time() - last) < self.debounce_s
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/pet/test_state_trigger.py -v`
Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add src/pet/state_trigger.py tests/pet/test_state_trigger.py
git commit -m "feat(pet): StateTrigger OR of primary+fallback with debounce"
```

---

## Task 10: Safe Zone Enforcement + Permission Dialog

**Files:**
- Create: `src/cli/safe_zone.py`, `src/cli/permission_dialog.py`, `tests/cli/test_safe_zone.py`, `tests/cli/test_permission_dialog.py`

**Interfaces:**
- `safe_zone.resolve_zone(path: Path, zones: list[SafeZone]) -> Optional[SafeZone]`
- `safe_zone.assert_within(path: Path, zones: list[SafeZone]) -> None`  (raises `OutsideSafeZone`)
- `permission_dialog.ask(parent, op_description: str) -> bool` — modal QMessageBox with "remember for this session" checkbox

- [ ] **Step 1: Write `tests/cli/test_safe_zone.py`**

```python
from pathlib import Path
import pytest

from src.cli.safe_zone import resolve_zone, OutsideSafeZone, assert_within
from src.config.settings import SafeZone


@pytest.fixture
def zones():
    return [SafeZone(name="p", path="/home/me/projects")]


def test_resolve_zone(zones):
    assert resolve_zone(Path("/home/me/projects/foo"), zones) is not None
    assert resolve_zone(Path("/etc/passwd"), zones) is None


def test_assert_within_blocks_traversal(zones):
    with pytest.raises(OutsideSafeZone):
        assert_within(Path("/home/me/projects/../etc"), zones)
    # allow safe path
    assert_within(Path("/home/me/projects/x.py"), zones)
```

- [ ] **Step 2: Run, verify failure**

Run: `pytest tests/cli/test_safe_zone.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement `src/cli/safe_zone.py`**

```python
"""Safe-zone path enforcement using pathlib.is_relative_to (defeats ../ traversal)."""
from __future__ import annotations
from pathlib import Path
from typing import List, Optional

from src.config.settings import SafeZone


class OutsideSafeZone(Exception):
    pass


def resolve_zone(path: Path, zones: List[SafeZone]) -> Optional[SafeZone]:
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):
        return None
    for z in zones:
        try:
            if p.is_relative_to(Path(z.path).resolve()):
                return z
        except (OSError, ValueError):
            continue
    return None


def assert_within(path: Path, zones: List[SafeZone]) -> None:
    if resolve_zone(path, zones) is None:
        raise OutsideSafeZone(f"path {path} is outside all configured safe zones")
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/cli/test_safe_zone.py -v`
Expected: `2 passed`

- [ ] **Step 5: Write `tests/cli/test_permission_dialog.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QWidget
import pytest

from src.cli.permission_dialog import ask


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_ask_returns_false_when_no_buttons_pressed(app, monkeypatch):
    parent = QWidget()
    # Patch QMessageBox.exec to return Reject without human interaction
    from src.cli import permission_dialog as pd
    monkeypatch.setattr(pd.QMessageBox, "exec", lambda self: pd.QMessageBox.StandardButton.Reject)
    ok = ask(parent, "Claude 想写文件 /foo")
    assert ok is False
```

- [ ] **Step 6: Run, verify failure**

Run: `pytest tests/cli/test_permission_dialog.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 7: Implement `src/cli/permission_dialog.py`**

```python
"""Secondary permission dialog triggered by Aemeath before CC executes side-effect ops."""
from __future__ import annotations
from PyQt6.QtWidgets import QMessageBox, QWidget, QCheckBox


def ask(parent: QWidget, description: str) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Aemeath 风险操作确认")
    box.setText("Claude Code 想进行副作用操作:")
    box.setInformativeText(description)
    box.setStandardButtons(
        QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok
    )
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    remember = QCheckBox("记住本次会话的选择")
    box.setCheckBox(remember)
    res = box.exec()
    return res == QMessageBox.StandardButton.Ok
```

- [ ] **Step 8: Run, verify pass**

Run: `pytest tests/cli/test_permission_dialog.py -v`
Expected: `1 passed`

- [ ] **Step 9: Commit**

```bash
git add src/cli/safe_zone.py src/cli/permission_dialog.py tests/cli/test_safe_zone.py tests/cli/test_permission_dialog.py
git commit -m "feat(cli): safe_zone enforcement + permission dialog"
```

---

## Task 11: Chat Subsystem (Dialog + Anthropic Runner + Error Fallback)

**Files:**
- Create: `src/chat/history.py`, `src/chat/dialog_window.py`, `src/chat/runner.py`, `src/llm/anthropic_client.py`, `src/utils/errors.py`, `tests/chat/`, `tests/llm/`

**Interfaces:**
- `history.History(max_turns: int = 20) -> append/clear/get_messages`
- `runner.ChatRunner(anthropic_client, character, history)`
- `runner.stream_reply(user_text) -> Iterator[dict]` returning `{type: "delta"|"done"|"error", text: str}`; on API error, yields error with `ERROR_FALLBACK_PHRASE`
- `dialog_window.ChatDialog(parent, runner, on_event_to_pet)` — floating widget with text browser + line edit + ESC close + Enter send
- `errors.ERROR_FALLBACK_PHRASE`

- [ ] **Step 1: Write `src/utils/errors.py`**

```python
ERROR_FALLBACK_PHRASE = "抱歉我的语音交互功能现在又死掉了呢"
```

- [ ] **Step 2: Write `tests/chat/test_history.py`**

```python
from src.chat.history import History


def test_append_and_get():
    h = History(max_turns=3)
    h.append({"role": "user", "content": "a"})
    h.append({"role": "assistant", "content": "b"})
    msgs = h.get_messages()
    assert len(msgs) == 2


def test_rolling_window():
    h = History(max_turns=2)
    for i in range(5):
        h.append({"role": "user", "content": str(i)})
    msgs = h.get_messages()
    assert len(msgs) == 2
    assert msgs[-1]["content"] == "4"
```

- [ ] **Step 3: Run, verify failure**

Run: `pytest tests/chat/test_history.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 4: Implement `src/chat/history.py`**

```python
from __future__ import annotations
from collections import deque
from typing import Deque, Dict, List


class History:
    def __init__(self, max_turns: int = 20):
        self.max_turns = max_turns
        self._buf: Deque[Dict] = deque(maxlen=max_turns)

    def append(self, msg: Dict) -> None:
        self._buf.append(msg)

    def get_messages(self) -> List[Dict]:
        return list(self._buf)

    def clear(self) -> None:
        self._buf.clear()
```

- [ ] **Step 5: Run, verify pass**

Run: `pytest tests/chat/test_history.py -v`
Expected: `2 passed`

- [ ] **Step 6: Write `tests/chat/test_runner.py`**

```python
from src.chat.runner import ChatRunner
from src.chat.history import History
from src.pet.character import Character


class _FakeStream:
    def __init__(self, text):
        self._text = text
        self.started = False
    def __enter__(self):
        self.started = True
        return self
    def __exit__(self, *a):
        return False
    @property
    def text_stream(self):
        for ch in self._text:
            yield ch


class _FakeClient:
    class messages:
        @staticmethod
        def stream(model, max_tokens, system, messages):
            return _FakeStream("你好")


def test_runner_streams_reply():
    c = Character.from_markdown("# 桌宠人设\n## 基本\n- 名字: Aemeath\n")
    r = ChatRunner(client=_FakeClient(), character=c, history=History(max_turns=10))
    out = list(r.stream_reply("哈喽"))
    full = "".join(e["text"] for e in out if e["type"] == "delta")
    assert full == "你好"
    # and a "done" event at the end
    assert out[-1]["type"] == "done"


def test_runner_falls_back_on_error():
    class _BoomClient:
        class messages:
            @staticmethod
            def stream(*a, **kw):
                raise RuntimeError("rate limit")
    from src.utils.errors import ERROR_FALLBACK_PHRASE
    c = Character.from_markdown("# 桌宠人设\n## 基本\n- 名字: Aemeath\n")
    r = ChatRunner(client=_BoomClient(), character=c, history=History(max_turns=10))
    out = list(r.stream_reply("x"))
    assert out[-1]["type"] == "error"
    assert out[-1]["text"] == ERROR_FALLBACK_PHRASE
```

- [ ] **Step 7: Run, verify failure**

Run: `pytest tests/chat/test_runner.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 8: Implement `src/llm/anthropic_client.py`**

```python
"""Thin Anthropic-format wrapper. Wraps the `anthropic` SDK.

Header comment: minimal, since this is original code; no upstream reuse.
"""
from __future__ import annotations
from typing import Optional
import anthropic


def make_client(base_url: Optional[str], api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(base_url=base_url, api_key=api_key)
```

- [ ] **Step 9: Implement `src/chat/runner.py`**

```python
"""ChatRunner: streaming Anthropic-format chat with rolling history + error fallback."""
from __future__ import annotations
from typing import Iterator, Optional

from src.pet.character import Character
from src.chat.history import History
from src.utils.errors import ERROR_FALLBACK_PHRASE
from src.utils.log import get_logger

_log = get_logger("aemeath.chat")
_LOG_PATH = None


def log_chat_error(exc: Exception) -> None:
    """Append a chat error line to chat_errors.log."""
    import time
    from pathlib import Path
    global _LOG_PATH
    if _LOG_PATH is None:
        _LOG_PATH = Path.home() / ".config" / "agentferry" / "chat_errors.log"
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _LOG_PATH.open("a") as f:
        f.write(f"{time.time():.0f}\t{exc.__class__.__name__}\t{exc}\n")


class ChatRunner:
    def __init__(self, client, character: Character, history: History,
                 model: str = "claude-haiku-4-5-20251001", max_tokens: int = 300):
        self.client = client
        self.character = character
        self.history = history
        self.model = model
        self.max_tokens = max_tokens

    def stream_reply(self, user_text: str) -> Iterator[dict]:
        self.history.append({"role": "user", "content": user_text})
        try:
            with self.client.messages.stream(
                model=self.model,
                max_tokens=self.max_tokens,
                system=self.character.build_system_prompt(),
                messages=self.history.get_messages(),
            ) as stream:
                buf = ""
                for delta in stream.text_stream:
                    buf += delta
                    yield {"type": "delta", "text": delta}
                self.history.append({"role": "assistant", "content": buf})
                yield {"type": "done", "text": buf}
        except Exception as e:
            log_chat_error(e)
            _log.warning(f"chat api error: {e}")
            yield {"type": "error", "text": ERROR_FALLBACK_PHRASE}
```

- [ ] **Step 10: Run, verify pass**

Run: `pytest tests/chat/ -v`
Expected: `4 passed` (history×2 + runner×2)

- [ ] **Step 11: Write `tests/chat/test_dialog_window.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
import pytest

from src.chat.dialog_window import ChatDialog
from src.chat.history import History
from src.chat.runner import ChatRunner
from src.pet.character import Character


class _Idle:
    def __init__(self):
        self.events = []
    def __call__(self, s):
        self.events.append(s)


class _Runner:
    def stream_reply(self, text):
        for d in ["嗯哼~"]:
            yield {"type": "delta", "text": d}
        yield {"type": "done", "text": "嗯哼~"}


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_dialog_streams_message_and_emits_state(app, qtbot):
    sent = _Idle()
    h = History(max_turns=10)
    c = Character.from_markdown("# 桌宠人设\n## 基本\n- 名字: Aemeath\n")
    r = ChatRunner(client=type("X", (), {"messages": type("M", (), {"stream": staticmethod(lambda **kw: _Runner())})()})(),
                   character=c, history=h)
    dlg = ChatDialog(runner=r, on_event_to_pet=sent, parent=None)
    dlg.show()
    qtbot.wait(50)
    dlg.input_line.setText("哈喽")
    dlg._on_send()
    qtbot.wait(50)
    assert "嗯哼~" in dlg.text_browser.toPlainText()
```

- [ ] **Step 12: Run, verify failure**

Run: `pytest tests/chat/test_dialog_window.py -v`
Expected: `ModuleNotFoundError`

- [ ] **Step 13: Implement `src/chat/dialog_window.py`**

```python
"""Floating chat dialog. Independent QWidget; ESC to close; Enter to send."""
from __future__ import annotations
from typing import Callable, Optional
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTextBrowser, QLineEdit


class ChatDialog(QWidget):
    def __init__(self, runner, on_event_to_pet: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.runner = runner
        self.on_event_to_pet = on_event_to_pet
        self.setWindowTitle("Aemeath")
        self.resize(280, 320)

        self.text_browser = QTextBrowser(self)
        self.input_line = QLineEdit(self)
        self.input_line.setPlaceholderText("和 Aemeath 聊点什么...")
        self.input_line.returnPressed.connect(self._on_send)

        lay = QVBoxLayout(self)
        lay.addWidget(self.text_browser)
        lay.addWidget(self.input_line)

        self.on_event_to_pet("open_chat")

    def _on_send(self):
        text = self.input_line.text().strip()
        if not text:
            return
        self.input_line.clear()
        self.text_browser.append(f"我: {text}")
        self.on_event_to_pet("send_msg")
        buf = ""
        for ev in self.runner.stream_reply(text):
            if ev["type"] == "delta":
                buf += ev["text"]
            elif ev["type"] == "done":
                self.text_browser.append(f"Aemeath: {buf}")
                self.on_event_to_pet("chat_reply")
            elif ev["type"] == "error":
                self.text_browser.append(f"Aemeath: {ev['text']}")
                self.on_event_to_pet("chat_reply")

    def keyPressEvent(self, ev: QKeyEvent):
        if ev.key() == Qt.Key.Key_Escape:
            self.close()
            self.on_event_to_pet("close_chat")
        else:
            super().keyPressEvent(ev)
```

- [ ] **Step 14: Run, verify pass**

Run: `pytest tests/chat/ -v`
Expected: `5 passed`

- [ ] **Step 15: Commit**

```bash
git add src/chat src/llm src/utils/errors.py tests/chat tests/llm
git commit -m "feat(chat): dialog + ChatRunner + history + ERROR_FALLBACK_PHRASE"
```

---

## Task 12: Main Entrypoint + X11 Binding + Integration Smoke + Packaging

**Files:**
- Create: `src/main.py`, `src/utils/x11_binding.py`, `tests/test_integration.py`, `Aemeath.desktop`, `packaging/build.sh`, `packaging/aemeath.spec`
- Modify: `pyproject.toml` (add `[project.scripts]` entry)

**Interfaces:**
- `x11_binding.bind_pet_to_terminal(pet_xid: int, term_xid: int) -> None` — sets `WM_TRANSIENT_FOR`
- `main.run() -> None` — full orchestrator (creates window, state machine, trigger, hook menu actions)
- Tests: integration smoke that launches the orchestrator offscreen for 2s and checks no crash

- [ ] **Step 1: Write `src/utils/x11_binding.py`**

```python
"""Bind a child window (terminal) to the pet window as transient_for.

Header: original code; uses python-xlib.
"""
from __future__ import annotations
from Xlib import X, display, Xatom


def bind_pet_to_terminal(pet_xid: int, term_xid: int) -> bool:
    try:
        d = display.Display()
        pet = d.create_resource_object("window", pet_xid)
        pet.set_property(d.intern_atom("_NET_WM_WINDOW_TYPE"), Xatom.WM_WINDOW_TYPE,
                         Xatom.WM_WINDOW_TYPE_NORMAL)
        term = d.create_resource_object("window", term_xid)
        term.set_wm_transient_for(pet)
        d.flush()
        return True
    except Exception:
        return False
```

- [ ] **Step 2: Write `tests/test_integration.py`**

```python
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
import pytest

from src.main import build_app
from src.pet.state_machine import PetState


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def test_build_app_runs_idle(qapp):
    orch = build_app(show_window=False)
    assert orch.window.state() == PetState.IDLE


def test_pet_reacts_to_fake_cc_event(qapp):
    orch = build_app(show_window=False)
    orch.inject_fake_event("CC_START")  # test-only helper
    QTimer.singleShot(100, orch.app.quit)
    orch.app.exec()
    assert orch.window.state() == PetState.CLI_THINKING
```

- [ ] **Step 3: Run, verify failure**

Run: `pytest tests/test_integration.py -v`
Expected: `ModuleNotFoundError: src.main`

- [ ] **Step 4: Implement `src/main.py`**

```python
"""Aemeath main entrypoint."""
from __future__ import annotations
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

from src.pet.window import PetWindow
from src.pet.state_machine import PetStateMachine, PetState, EVENT
from src.pet.state_trigger import StateTrigger
from src.pet.character import Character
from src.pet.menu import build_pet_menu
from src.pet.hover_bubble import HoverBubble

from src.chat.history import History
from src.chat.runner import ChatRunner
from src.chat.dialog_window import ChatDialog
from src.llm.anthropic_client import make_client

from src.cli.runner import ClaudeCodeRunner
from src.cli.event_mapper import cc_event_to_pet_state
from src.cli.safe_zone import resolve_zone

from src.utils.x11_title_watch import X11TitleWatcher
from src.utils.errors import ERROR_FALLBACK_PHRASE
from src.utils.log import get_logger


_log = get_logger("aemeath.main")


class Orchestrator:
    def __init__(self, app: QApplication, show_window: bool = True):
        self.app = app
        cfg_dir = Path.home() / ".config" / "agentferry"
        self.settings_path = cfg_dir / "settings.json"
        # late import to keep side-effect-free for tests that build_app
        from src.config.settings import load_settings
        self.settings = load_settings(self.settings_path)

        # pet
        self.sm = PetStateMachine()
        self.window = PetWindow(state_changed_cb=lambda s: _log.debug(f"state={s}"))
        self.history = History()
        self.character = Character.from_markdown(self._read_character_md())
        self.dialog: Optional[ChatDialog] = None

        # cli
        self.cc_runner: Optional[ClaudeCodeRunner] = None
        self.cc_poll_timer: Optional[QTimer] = None

        # xterm title watcher (fallback A): real usage requires CC started
        self.title_watcher: Optional[X11TitleWatcher] = None

        # trigger
        self.trigger: Optional[StateTrigger] = None

        # hover bubble
        self.bubble = HoverBubble(self.window, ["嗯哼~"])
        self.bubble.hide()

        # hooks
        self._wire_menu()

        if show_window:
            self.window.show()
            self._install_hover_timer()

    def _read_character_md(self) -> str:
        p = Path(__file__).resolve().parent.parent / "CHARACTER.md"
        return p.read_text() if p.exists() else "# 桌宠人设\n## 基本\n- 名字: Aemeath\n"

    def _wire_menu(self):
        menu = build_pet_menu(on_action=self._on_menu_action)
        self.window.contextMenuEvent = lambda ev: menu.exec(ev.globalPos())

    def _on_menu_action(self, key: str):
        _log.debug(f"menu action: {key}")
        if key == "open_chat":
            self._open_chat()
        elif key == "cc_task":
            self._start_cc()
        elif key == "quit":
            self.app.quit()
        # ... other keys deferred

    def _open_chat(self):
        if self.dialog is None or not self.dialog.isVisible():
            client = make_client(self.settings.chat_api.base_url, self.settings.chat_api.api_key)
            runner = ChatRunner(client=client, character=self.character, history=self.history,
                                model=self.settings.chat_api.model)
            self.dialog = ChatDialog(runner=runner,
                                     on_event_to_pet=self._on_dialog_event,
                                     parent=None)
            self.dialog.show()

    def _on_dialog_event(self, evt: str):
        m = {
            "open_chat": EVENT.OPEN_CHAT,
            "close_chat": EVENT.CLOSE_CHAT,
            "send_msg": EVENT.SEND_MSG,
            "chat_reply": EVENT.CHAT_REPLY,
        }.get(evt)
        if m:
            self.sm.on_event(m)

    def _start_cc(self):
        zone = next((z for z in self.settings.safe_zones if z.default), None) or (
            self.settings.safe_zones[0] if self.settings.safe_zones else None
        )
        if not zone:
            _log.warning("no safe zone configured; cannot start CC")
            return
        self.cc_runner = ClaudeCodeRunner(
            safe_zone_path=Path(zone.path),
            base_url=self.settings.code_cli.base_url,
            api_key=self.settings.code_cli.api_key,
            model=self.settings.code_cli.model,
        )
        self.cc_runner.start()
        self.window.set_state(PetState.IDLE)
        self.sm.on_event(EVENT.CC_START)
        self.title_watcher = X11TitleWatcher(xterm_xid=0)  # 0 = placeholder; main task triggers CC which has known xid in real use
        self.trigger = StateTrigger(
            sm=self.sm,
            primary=self._cc_poll,
            fallback=self._title_poll,
            window=self.window,
        )
        self.cc_poll_timer = QTimer()
        self.cc_poll_timer.timeout.connect(lambda: self.trigger.tick())
        self.cc_poll_timer.start(500)

    def _cc_poll(self):
        if not self.cc_runner:
            return None
        for raw in list(self.cc_runner.stream_events()) or []:
            ev = cc_event_to_pet_state(raw.get("data") or {})
            if ev:
                return ev
        return None

    def _title_poll(self):
        if not self.title_watcher:
            return None
        s = self.title_watcher.current_state()
        return {
            PetState.CLI_THINKING: EVENT.CC_THINKING,
            PetState.CLI_CELEBRATE: EVENT.CC_DONE,
            PetState.CLI_ERROR: EVENT.CC_ERROR,
        }.get(s)

    def _install_hover_timer(self):
        t = QTimer(self.window)
        t.setSingleShot(True)
        def on_enter():
            self.bubble.show_near(self.window)
        def on_leave():
            pass
        self.window.enterEvent = lambda ev: t.start(2000) if not t.isActive() else None
        self.window.leaveEvent = lambda ev: None
        t.timeout.connect(on_enter)

    # --- test helpers ---
    def inject_fake_event(self, name: str):
        m = {"CC_START": EVENT.CC_START, "CC_DONE": EVENT.CC_DONE,
             "CC_ERROR": EVENT.CC_ERROR}.get(name)
        if m:
            self.sm.on_event(m)
            self.window.set_state(self.sm.state)


def build_app(show_window: bool = True) -> Orchestrator:
    app = QApplication.instance() or QApplication(sys.argv if __import__("sys").argv else ["aemeath"])
    return Orchestrator(app=app, show_window=show_window)


def run() -> int:
    orch = build_app(show_window=True)
    return orch.app.exec()


if __name__ == "__main__":
    import sys
    sys.exit(run())
```

- [ ] **Step 5: Run integration tests**

Run: `pytest tests/test_integration.py -v`
Expected: `2 passed`

- [ ] **Step 6: Run full test suite**

Run: `pytest -v`
Expected: **all tests pass** (smoke + config + character + state machine + animation + window + menu + bubble + x11 watch + runner + mapper + trigger + safe_zone + permission + history + chat + dialog + integration ≈ 35+ tests)

- [ ] **Step 7: Write `Aemeath.desktop`**

```ini
[Desktop Entry]
Name=Aemeath
Comment=Linux desktop pet + Claude Code companion
Exec=aemeath
Icon=aemeath
Type=Application
Categories=Utility;
Terminal=false
```

- [ ] **Step 8: Write `packaging/build.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail
# Minimal Linux packaging: install + tarball; PyInstaller in Phase 2.
python -m pip install --upgrade build
python -m build
echo "Built dist/ — install with: pip install dist/aemeath-0.1.0-*.whl"
```

- [ ] **Step 9: Update `pyproject.toml`**

Add under `[project]`:
```toml
[project.scripts]
aemeath = "src.main:run"
```

- [ ] **Step 10: Smoke run the app (manual)**

Run: `python -m src.main`
Expected: a transparent pet window appears; right-click shows menu; menu "退出" closes. If X server absent, run with `QT_QPA_PLATFORM=offscreen` for verification only.

- [ ] **Step 11: Commit**

```bash
git add src/main.py src/utils/x11_binding.py tests/test_integration.py Aemeath.desktop \
        packaging/ pyproject.toml
git commit -m "feat(main): orchestrate pet + dual-track trigger + chat + CC + packaging"
```

---

## Self-Review (Spec coverage check)

| Design §  | Required deliverable | Implementing task |
|---|---|---|
| §1 architecture (dual-track) | X11 title watch + CC stdout | Tasks 7, 8, 9 |
| §2 window UX (transparent, drag, scale, hover bubble, menu) | PetWindow + menu + bubble | Tasks 5, 6 |
| §3 8-state machine + state trigger OR | PetStateMachine + StateTrigger | Tasks 4, 9 |
| §4 CC integration + safe zone + permission | ClaudeCodeRunner + safe_zone + dialog | Tasks 8, 10 |
| §5 chat subsystem + CHARACTER + ERROR_FALLBACK_PHRASE | ChatRunner + dialog + character + errors | Tasks 3, 11 |
| §6 packaging | pyproject scripts + build.sh + desktop file | Task 12 |
| §7 dev-doc / directory / tests | this plan itself + per-task commits | every Task commits + dev-doc entries |

**Gaps to call out (not blockers, but worth flagging):**

- 8 vs 5 GIF asset mirroring (Task 5 Step 1) — depends on what exists in `Reference/Code/ameath/gifs/`; the test only requires a valid `QMovie` returned, so missing files degrade gracefully.
- `safe_zones.json` wizard is run on first launch; for development the `safe_zones.example.json` is used (Task 2 covers this).
- Wayland compatibility is not addressed here (Phase 2 backlog).
- **Per-state timeout events not driven**: `CLI_CELEBRATE → IDLE` after 5s, `CLI_ERROR → IDLE` after 2s, `IDLE → IDLE after 60s others → IDLE`, plus `CLI_THINKING → CLI_LONG_WAIT` after 60s. The state machine supports these transitions; an orchestrator timer (`QTimer.singleShot` per state entry) needs to emit them. This is added in Task 12 step 4 (orchestrator) by overriding `set_state` to schedule timeouts, OR by extending StateTrigger. Pick one at implementation time; default plan: add a helper `_schedule_state_timeouts(self, s)` in Orchestrator._on_state_changed hook.
- `xterm_xid=0` placeholder in `Orchestrator._start_cc` (Task 12) — real X11 ID resolution happens later, gated on actual terminal spawn tracking.

---

## Execution Handoff

Plan saved to [dev-doc/4-plan-agentferry-mvp-2026-07-03.md](dev-doc/4-plan-agentferry-mvp-2026-07-03.md).

Two execution options:

1. **Subagent-Driven (recommended)** — I dispatch a fresh subagent per task with isolated context, two-stage review between tasks. Better quality, slower.
2. **Inline Execution** — I execute tasks in this session with checkpoints for review. Faster, but my context window fills up.

Which approach?
