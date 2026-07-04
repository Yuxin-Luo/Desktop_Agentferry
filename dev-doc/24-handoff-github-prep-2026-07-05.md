# 24 — handoff: GitHub open-source prep (2026-07-05)

> 任务:帮用户把 Aemeath 整理成可直接 push 到 GitHub 的形态。
> 状态:**12/12 文件已落盘**;**3 项工作仍需用户/维护者手动完成**。

---

## 1. 已完成清单(本次任务)

| # | 文件 | 动作 |
|---|------|------|
| 1 | `LICENSE` | 在 GPL-3.0 文本前加 "Copyright (C) 2026 Aemeath Contributors" |
| 2 | `pyproject.toml` | 重写:keywords、classifiers、project URLs、`scripts.aemeath = aemeath.main:run`、dev extras (`pytest-forked`/`isort`/`flake8`)、`pytest.markers`、flake8 + isort 配置 |
| 3 | `justfile` | 重写:`install`/`run`/`run-py`/`test`/`test-qt`/`test-one`/`fmt`/`lint`/`build`/`clean` + `default` 总览 |
| 4 | `SECURITY.md` | 新建。文档化"硬安全" (safe-zone + safe_tools 4 默认 + popup) 与"软开关"(safe_tools append-only) 边界 |
| 5 | `CONTRIBUTING.md` | 新建。branch 规范、`<area>(<scope>): imperative summary`、test discipline 检查项、PR checklist |
| 6 | `CODE_OF_CONDUCT.md` | 新建。Contributor Covenant v2.1 + 升级阶梯 |
| 7 | `CHANGELOG.md` | 新建。[Unreleased] 收本期变更;[0.1.0] 收首版;附 Keep-a-Changelog 模板 |
| 8 | `.github/ISSUE_TEMPLATE/bug_report.md` | 新建 |
| 9 | `.github/ISSUE_TEMPLATE/feature_request.md` | 新建 |
| 10 | `.github/PULL_REQUEST_TEMPLATE.md` | 新建。含 test discipline + safety checklist |
| 11 | `.github/workflows/test.yml` | 新建。lint job + 3× Python 矩阵 + 可选 `claude-cli` 烟雾测试 |
| 12 | `README.md` | 重写为 GitHub 首页:Highlights → Demo → Install → Quick start → Configuration → Run → Test&dev → Project layout → Credits → License → Troubleshooting → FAQ → Roadmap → Maintainer docs |

---

## 2. 用户仍需手动完成(按建议顺序)

### A. 替换占位符(必须,否则 GitHub 链接全断)

| 文件 | 行 | 占位符 | 含义 |
|------|----|----|------|
| `pyproject.toml` | 55–59 | `https://github.com/<owner>/Desktop_Agentferry[/...]` | 5 处 `project.urls` → `Yuxin-Luo` |
| `README.md` | 124、153 | `git clone https://github.com/<owner>/Desktop_Agentferry` | 2 处 install + quick start → `Yuxin-Luo` |
| `SECURITY.md` | 103 | `**`<owner-email-placeholder>`**` | 漏洞报告邮箱 → `l9394520X@163.com` |
| `SECURITY.md` | 114 | `https://github.com/<owner>/.../security/advisories/new` | GitHub Security tab 链接 → `Yuxin-Luo` |
| `CODE_OF_CONDUCT.md` | 74 | `**`<owner-email-placeholder>`**` | 投诉邮箱 → `l9394520X@163.com` |
| `CONTRIBUTING.md` | 15 | `git clone https://github.com/<owner>/...` | clone URL → `Yuxin-Luo`(本轮补刀) |

> 决策:用 `<owner>` / `<owner-email-placeholder>` 这种机器友好的字符串,方便
> `sed -i 's|<owner>|your-org|g'` 一次性批量替换。

### B. 录制/抓取 30 秒 demo(可选,但 README 当前是占位图)

`README.md` 第 76 行引用 `docs/demo.gif`。建议:
```bash
wf-recorder -g "$(xwininfo -root -tree | grep -B1 'Aemeath' | head -1 | awk '{print $NF}')" \
    -f gif -c gif -r 5 --duration=30 docs/demo.gif
```
或者 `obs-cli` / 任何录屏工具。

### C. 补齐 `LICENSES/` 下 7 个参考项目的许可证原文

| 缺失 | 需抄文件来源 |
|------|----------|
| `makocode-LICENSE` | `Reference/Code/makocode/LICENSE` (MIT) |
| `Sakura-LICENSE`     | `Reference/Code/Sakura/LICENSE` (MIT) |
| `OpenPet-LICENSE`    | `Reference/Code/OpenPet/LICENSE` (GPL-3.0) |
| `Konqi-Pet-LICENSE`  | `Reference/Code/Konqi-Pet/LICENSE` (MIT) |
| `codepet-LICENSE`    | `Reference/Code/codepet/LICENSE` (Apache-2.0) |
| `Alife-LICENSE`      | `Reference/Code/Alife/LICENSE` (AGPL-3.0) |
| `xpet-LICENSE`       | `Reference/Code/xpet/LICENSE` (GPL-3.0) |

`README.md` § Credits 末尾 `fill in the rest before tagging v0.2.0` 已显式标注此缺口。

---

## 3. 与 README 表述的对齐发现(本次)

| 项 | 当前 | 备注 |
|----|------|------|
| GIF 清单 | `idle1~4.gif` + `drag.gif` + `ameath.gif` + `screen1~4.gif` = **11 个** | README 顶部 "8 段动画 / 8-state" 措辞需保留(对应 8 个 status);不和 4-screen SM 矛盾,因为 4 idle GIF 也是"动画状态"。沿用旧措辞,已 OK |
| dev-doc/22 | `22-decision-test-discipline-2026-07-04.md` ✓ | 与 README § Test discipline 引用一致 |
| dev-doc/23 | `23-debug-audio-teardown-hang-2026-07-04.md` ✓ | 与 README § Troubleshooting #4 + workflows 引用一致 |
| `docs/demo.gif` | 不存在 | README § Demo 内联占位 `_(placeholder — record a 30-second clip...)_` |

---

## 4. 已采但未生效的决策

| 决策 | 理由 | 待触发条件 |
|------|------|----------|
| 保留 v0.1.0 而非直接 bump v0.2.0 | 本次只动了文档 / 工程文件,无功能变更 | 用户 push 后决定首发 tag |
| `claude-cli` job 默认 `if: false` | CI 没有绑 ANTHROPIC API key,跑会泄露 token | 用户在 GitHub Secrets 添加后改为 `if: env.SMOKE != ''` |

---

## 5. 后续建议(可选,不阻塞 push)

1. 在 `Repository → Settings → General` 把 "Social preview" 设成一张静态截图。
2. 在 `Repository → About` 编辑 "Topics": `desktop-pet`, `claude-code`, `pyqt6`, `linux`.
3. 推完后跑一遍 `just lint && just test-qt` 确认 CI 通过。
4. 第一个 release 标签建议 `v0.1.0`,沿用 CHANGELOG 现有条目。

---

*SPDX-License-Identifier: GPL-3.0-or-later*
