# Contributing to Aemeath

Thanks for your interest! Aemeath is a small project; the
maintainer team is happy to review PRs that respect our constraints.

> ⚠️ Before you start, **read [`CLAUDE.md`](CLAUDE.md) and
> [`Agent Rules.txt`](Agent Rules.txt)**.  These are the project's
> contract — they exist because we found hard lessons the slow way.

---

## TL;DR

```bash
git clone https://github.com/Yuxin-Luo/Desktop_Agentferry
cd Desktop_Agentferry
just install                  # pip install -e ".[dev]"
just run                      # launches the pet — see PET open in 5s
just test-qt                  # runs pytest under QT_QPA_PLATFORM=offscreen
just fmt && just lint         # style + flake8
```

* All Python source code lives under **`src/`** — never edit
  `Reference/Code/*` (read-only research dropbox).
* Python ≥ 3.11.
* PyQt6 ≥ 6.6.

---

## 1. Branching & commit model

- **`main`** is the stable branch.  No direct pushes.
- Branch off `main` using **kebab-case slugs**, e.g.
  `feature/inline-options-button`, `fix/screen3-pin` or
  `docs/readme-gpl-checklist`.
- Commit messages **MUST** match the project's
  [conventional-commits](https://www.conventionalcommits.org/)-ish
  style:

  ```
  <area>(<scope>): <imperative summary>

  <body — what & why, not how>
  ```

  Examples:

  ```
  feat(cli): support --append-system-prompt-file for CC protocol injection

  fix(pet): pin asking phase across CC result events

  docs(readme): add release checklist for v0.1
  ```

- Sign your commits (`git config user.signingkey ...`) is encouraged
  but not required.

---

## 2. Code style

| Layer | Style |
|-------|-------|
| Python | PEP 8; line length 100 (`just lint` enforces) |
| Imports | `isort` profile `black` (run `just fmt`) |
| Quotes  | double quotes by default |
| Type hints | wherever practical; pytest fixtures use `-> None` |
| Logging | `utils.log.get_logger("area.module")` |
| Comments | docstring first line = imperative summary; body = why |

Aemeath uses **only standard Qt + stdlib** for any non-trivial
interaction — please don't pull in additional heavy dependencies
without an RFC PR.

---

## 3. Test discipline

> 🛑 **Read [`dev-doc/22-decision-test-discipline-2026-07-04.md`](dev-doc/22-decision-test-discipline-2026-07-04.md)**
> before running pytest.  The team has explicit rules about
> debug-budget, full-suite hangs, and incremental testing.

Quick summary:

- Justify pytest runs before kicking one off (3-question gate).
- Default to running **only the tests for the file you changed**.
- Two pytest hang / fail in a row → stop, open a `dev-doc/N-debug-...`
  and switch to manual user testing.
- No XML skip tables — use discipline (and `pytest-testmon` if you
  need cross-session incremental testing).

Don't sweat 100% coverage — the integration tests in
`tests/test_integration.py` already exercise the dominant paths.
Add tests for any non-trivial behaviour you introduce.

---

## 4. Documentation style

| Doc | Format |
|-----|--------|
| `README.md` | end-user, links everything |
| `CLAUDE.md`  | **Claude agent** hand-book (meta, internal) |
| `Agent Rules.txt` | project constitution (immutable) |
| `dev-doc/N-*.md` | design / debug / decision notes — one per non-trivial change |
| Code docstrings | Google-style; first line imperative |

Every non-trivial change should leave a `dev-doc` trail — see
[`CLAUDE.md §4`](CLAUDE.md#4-接到任务时的标准动作清单).

---

## 5. PR workflow

1. Fork + branch.
2. Make changes; keep commits logical.
3. Run `just fmt && just lint && just test-qt`.  PRs that fail CI
   will be bounced to a follow-up regardless of content.
4. Open a PR against `main` using the
   [PR template](.github/PULL_REQUEST_TEMPLATE.md).
5. Address review feedback by **amend / fixup commits** — we squash
   on merge.

PRs are reviewed with an explicit focus on:

- **Safety**: does this strengthen or weaken a safe-zone / safe-tool
  guard?  Show us how you tested the boundary.
- **Pet / UX**: does the pet feel reactive rather than glitchy?  No
  silent regressions on the screen1/2/3/4 ↔ GIF mapping.
- **Test scope**: if you touched `pet/` or `cli/`, you almost
  certainly need a test.

---

## 6. Areas needing help

We accept PRs in any of the following — open a draft first to
coordinate:

| Area | Why it needs help |
|------|-------------------|
| Wayland support | We default to X11.  Bring up a second backend. |
| PyInstaller single-file build | Phase 2 in `README §13`. |
| Cross-session memory | Phase 2 candidate — current `chat/history.py` only stores in-session turns. |
| Plugin hot-reload | Alife reference, not yet ported. |
| Async audio teardown | `dev-doc/23`; affects tests. |
| Voice / i18n | Currently zh-CN only. |

---

## 7. Conduct

This project follows the
[Contributor Covenant](CODE_OF_CONDUCT.md).  Be patient with new
contributors; we were all new at this once.

---

*SPDX-License-Identifier: GPL-3.0-or-later*
