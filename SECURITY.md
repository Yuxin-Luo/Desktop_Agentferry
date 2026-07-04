# Security Policy

## Aemeath's Threat Model

Aemeath is a **desktop pet** that runs on your machine alongside Claude
Code (CC). Because it can drive a full-privileged CC sub-process, we
treat every command CC tries to execute as potentially dangerous and
gate each one with an explicit whitelist + 弹窗确认.

Aemeath's safety guarantees are summarised below.  **Read this entire
file before reporting a vulnerability.**

---

## 1. Hard guards (always-on, cannot be disabled)

### 1.1 Safe-zone whitelist

Aemeath **must** operate inside a directory the user has explicitly
whitelisted in `~/.config/agentferry/safe_zones.json` — see
[`safe_zones.example.json`](safe_zones.example.json) and
[`README §3`](README.md#3-配置文件).

Any read / write / delete / edit / shell attempt whose target path is
**not** under one of these directories is rejected *before* being sent
to CC.  The user sees a denial message via the pet log; nothing
leaves the boundary.

Default policies:
- **Never** auto-allow anything that affects the FS outside `safe_zones`
- **Never** auto-allow shell commands, `Write`, `Edit`, `Delete`,
  `MultiEdit`, `Copy`, `NotebookEdit`, `Bash`.  These go through the
  permission dialog each time (even on subsequent invocations — there is
  no "remember" or "always allow" toggle, by design decision).

### 1.2 Side-effect tool whitelist (`cc.safe_tools`)

CC has a default safe-tool whitelist of **exactly 4** tools:
`{ Read, Glob, Grep, LS }`.  These are auto-allowed (no popup) because
they are pure read operations on whitelisted paths and cannot mutate
state.

Users may **append** additional read-only tools (e.g. `WebSearch`,
`WebFetch`) to this list via `settings.json` — see
[`README §12.2`](README.md#122-配置-cc-safe_toolsdev-doc20-§62).

`safe_tools` is **strictly additive**: you cannot remove the default 4
through configuration.  Side-effect tools (`Write`, `Edit`, ...) can
**never** enter this list, even by user request.

### 1.3 UI-driven permission flow

When CC requests a side-effect tool, Aemeath pops a **modal dialog**
*before* the call is forwarded.  The user must click `OK` (allow) or
`Cancel` (reject) per occurrence.  No "session-wide allow" — every
side-effect requires fresh confirmation.

---

## 2. Soft controls (users can tune)

| Control | Default | Source |
|---------|---------|--------|
| Safe zones | one required | `safe_zones.json` |
| `cc.safe_tools` extra list | `[]` | `settings.json` → `cc.safe_tools` |
| `cc.permission-mode` for CC | `default` (aemeath always re-confirms) | runner flags |
| Voice / sound | enabled | settings |

---

## 3. What Aemeath does NOT protect against

Aemeath runs **on your machine, with your credentials**.  We cannot
shield you from:

- A *legitimately whitelisted* directory containing secrets or unsafe
  files — be careful what you add to `safe_zones`.
- A *compromised* Python dependency or system package — keep your OS
  patched and your venv clean.
- User-error giving CC a destructive command in chat — confirm
  intent in the dialog when asked.

If you find a way to bypass the white-list or permission flow, please
file a vulnerability (§5).

---

## 4. Out-of-scope

The following are intentionally NOT security guarantees and are not
considered vulnerabilities:

- Buggy CC output that asks the user to run a hand-crafted shell
  command outside the dialog (user responsibility)
- Anyone with root / sudo on your machine
- Side-channel attacks (telemetry, screen-capture, etc.)

---

## 5. Reporting a Vulnerability

**Do not** file an issue on GitHub for security-sensitive bugs.
Instead, send an email to **`l9394520X@163.com`** with:

1. A short description of the bug
2. Reproduction steps (or a minimal PoC)
3. Affected versions
4. Impact assessment (e.g. "permits arbitrary shell execution")

We aim to respond within 72 hours.  Critical issues get a patch
window of 14 days before coordinated disclosure.

You can also open a draft security advisory on the
[GitHub Security tab](https://github.com/Yuxin-Luo/Desktop_Agentferry/security/advisories/new)
once the repo is public.

---

## 6. Recognition

We credit security researchers in [`CHANGELOG.md`](CHANGELOG.md) (with
your consent).  Past reports and patches are listed there.

---

*SPDX-License-Identifier: GPL-3.0-or-later*
*This document's threat model is part of Aemeath's contract with end
users, not a marketing statement — please report gaps.*
