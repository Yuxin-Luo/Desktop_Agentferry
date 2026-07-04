# Changelog

All notable changes to Aemeath are recorded here.  The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project adheres to [Semantic Versioning](https://semver.org/).

> Each release entry references the corresponding `dev-doc` design
> notes for context.

---

## [Unreleased]

### Added
- CC protocol prompt injection via
  `--append-system-prompt-file` — see
  [`assets/ameath/prompts/cc_protocol.md`](assets/ameath/prompts/cc_protocol.md)
  and [`dev-doc/21`](dev-doc/21-handoff-dev-doc-20-2026-07-04.md).
- Plain-text option-list detection in `phase_for_text()`:
  `A. xxx / B. xxx` patterns and `<AskUserQuestion>` XML both
  trigger the `asking` phase (screen3.gif).
- Inline 2-second hold for `error` phase (screen4.gif).
- `asking` phase pin: pet stays on screen3 until user reply.
- Inline options panel removed (streamlined per user feedback); replaced
  by simple input-field prompt.

### Changed
- `phase_for(event)` no longer wins over `phase_for_text(buffer)` —
  text-scan is now authoritative so option lists mid-stream take
  precedence over the generic `assistant → thinking` mapping.
- README rewritten for first public release (§§ restructured,
  troubleshooting expanded, contribution/security docs linked).
- `pyproject.toml` reorganised: keywords, classifiers, project URLs,
  flake8 / isort configs, dev extras (pytest-forked).

### Security
- Adopted standalone [`SECURITY.md`](SECURITY.md) describing the
  safe-zone + `safe_tools` whitelist threat model and the always-on
  side-effect dialog confirmation.
- CONTRIBUTING and CODE_OF_CONDUCT added.

---

## [0.1.0] — 2026-07-04

Initial public pre-release.

### Added
- PyQt6 desktop pet (`aemeath.main`) — 4-screen state machine
  driving `idle1~4`, `drag`, `ameath`, `screen1~4.gif`.
- Right-click menu with safe-zone settings, log viewer, music picker.
- Music player bound to `assets/ameath/sound/music/` (4 tracks shipped
  under `ameath` upstream MIT — see
  [`assets/ameath/README.md`](assets/ameath/README.md)).
- Claude Code CLI subprocess integration via `stream-json`
  (`claude --input-format stream-json --output-format stream-json`)
  through [`src/cli/runner.py`](src/cli/runner.py).
- Side-effect tool detection: every `Write` / `Edit` / `Bash` /
  `MultiEdit` / `Copy` / `Delete` / `NotebookEdit` request pops a
  modal Y/N dialog; safe-tools whitelist (4 entries) auto-allowed.
- Inline choice modal (AskUserQuestion) — currently deprecated in
  favour of text-driven replying; left in tree for future use.
- Headless offscreen support (`QT_QPA_PLATFORM=offscreen`) for
  tests and SSH-only deploys.
- pytest + pytest-qt test suite; CI parity under `just test`.

### Known caveats
- Audio teardown in some tests hangs >30 s when fixtures are not
  isolated — see `dev-doc/23`.  Workaround: `pytest-forked` or
  per-directory pytest invocation.
- Wayland support is **experimental**; X11 is the default.
- The CLI `xterm-watcher` mode (deprecated) is kept behind a
  `pytest.mark.skip` to preserve option §10 history.

### Notes
- Reference projects retained under `Reference/Code/` for context;
  every ported module carries the source path + license header.
- `Agent Rules.txt` and `CLAUDE.md` are part of the project tree and
  updated as project constitution evolves.

---

## Release template (for future versions)

```markdown
## [<version>] — <YYYY-MM-DD>

### Added
- ...

### Changed
- ...

### Deprecated
- ...

### Removed
- ...

### Fixed
- ...

### Security
- ...
```

---

*SPDX-License-Identifier: GPL-3.0-or-later*
*This file's format is adapted from Keep a Changelog v1.1.0, which is
itself MIT-licensed.*
