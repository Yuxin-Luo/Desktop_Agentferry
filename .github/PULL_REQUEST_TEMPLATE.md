# Pull Request

> Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and the project rules
> ([`CLAUDE.md`](CLAUDE.md) + [`Agent Rules.txt`](Agent Rules.txt))
> **before opening** a PR.  These exist because we found out the
> slow way.

## Summary

<!-- A clear, concise description of what this PR does. -->

## Linked issues

<!-- Use `Closes #N` or `Refs #N` syntax. -->

## Type of change

<!-- Tick one. -->

- [ ] Bug fix (non-breaking change fixing an issue)
- [ ] New feature (non-breaking change adding capability)
- [ ] Breaking change (fix or feature that breaks existing usage)
- [ ] Documentation / dev-doc only

## Area touched

<!-- Tick the layers affected. -->

- [ ] `src/pet/`
- [ ] `src/cli/`
- [ ] `src/chat/`
- [ ] `src/llm/`
- [ ] `src/config/`
- [ ] `src/utils/`
- [ ] `assets/`
- [ ] `dev-doc/N-…` (new or amended)
- [ ] `README.md`, `CHANGELOG.md`, `pyproject.toml`, etc.

## Test discipline (dev-doc/22)

- [ ] I followed the 3-question gate before invoking pytest.
- [ ] I ran **only** the test files for the source files I changed.
  (`just test-one tests/<area>/test_<file>.py` is fine.)
- [ ] If I hit a hang / fail twice I opened a
      `dev-doc/N-debug-…` and stopped, did not loop on `-k` flags.

## Safety checklist (per [`SECURITY.md`](SECURITY.md))

- [ ] I did **not** weaken any side-effect path in
      `safe_tools` / `permission_dialog` / `safe_zones`.
- [ ] If I touched CC subprocess start-up flags, I documented why
      on a `dev-doc/` entry.
- [ ] If the user-visible safe-zone behaviour changed, I noted it
      in [`CHANGELOG.md`](CHANGELOG.md).

## Screenshots / clips

<!-- If this is a UI / animation change, attach a GIF or a short
     clip.  100–500 KB max. -->

## Checklist

- [ ] My code follows the style of the surrounding code.
- [ ] I left a `dev-doc/N-…` for any non-trivial change.
- [ ] I ran `just fmt && just lint`.
- [ ] I updated [`CHANGELOG.md`](CHANGELOG.md) under Unreleased
      (or the current release).
- [ ] My commits use the conventional-ish style
      (`area(scope): imperative summary`).

---

*By submitting this PR you confirm you have read
[`CONTRIBUTING.md`](CONTRIBUTING.md) and agree to the
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).*

*SPDX-License-Identifier: GPL-3.0-or-later*
