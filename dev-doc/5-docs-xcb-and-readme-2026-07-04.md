# 5. Doc fix — xcb platform plugin error + README 完整版

**Date**: 2026-07-04
**Type**: docs
**Author**: Claude (controller)

---

## 背景

用户 `2026-07-04` 报告：

```
qt.qpa.plugin: From 6.5.0, xcb-cursor0 or libxcb-cursor0 is needed to load the Qt xcb platform plugin.
qt.qpa.plugin: Could not load the Qt platform plugin "xcb" in "" even though it was found.
已中止 (核心已转储)
```

`aemeath` 入口能跑（之前的 packaging hotfix 解决），但启动 PyQt6 时少系统包 `libxcb-cursor0`。

同时用户要求"在 readme 中更新完全版的操作指南"。

---

## 根因

- PyQt6 6.5+ 的 xcb 后端硬依赖 `libxcb-cursor0`
- 这是**系统包**（apt），不是 pip 包，pip install 解决不了
- 上游错误信息明示：`xcb-cursor0 or libxcb-cursor0 is needed`

**不是 bug**，是缺一行 `apt install`。

---

## 决策

按用户选择：**仅文档化系统依赖，源码不动**。

| 选项 | 决策 | 理由 |
|------|------|------|
| 自动 fallback offscreen | ❌ | 自动切换会让 GUI 用户误以为是设计意图 |
| install.sh 自动装包 | ❌ | YAGNI，一个 apt 命令即可 |
| 文档化 | ✅ | 最短路径，符合 Rule 2 |

---

## README 覆盖范围

按用户选择：**完整版**：

1. 项目是什么 + 一句话目标
2. 系统依赖（xcb 系列）
3. Python 依赖安装
4. Claude Code / OpenCode CLI 前置
5. 配置文件（safe_zones）
6. 跑测试
7. 跑桌宠
8. 验证（headless offscreen 用法）
9. 打包
10. 目录结构
11. 参考项目致谢
12. License
13. 排错（troubleshooting）
14. 路线图

---

## 变更

1. `dev-doc/5-docs-xcb-and-readme-2026-07-04.md`（本文件）
2. `README.md` 重写为完整版

**未变更**：源码、配置、依赖清单。
