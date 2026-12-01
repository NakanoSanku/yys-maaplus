# 项目规则

- Before selecting versions, search official sources and choose the latest stable LTS or production-recommended version compatible with the project.
- Use `uv` for Python environments, dependencies, locking, and command execution.
- Prefer `pnpm` when installing dependencies.
- On Windows, prefer `winget` for system-level software installation.
- 控制台前端的界面变更遵循 Astryx 设计系统，且改动后须在真实浏览器中实际操作并查看实拍截图完成视觉验收（禁止仅凭代码臆断效果）。修改 `console/web/` 的界面时，先阅读[项目 Astryx 与视觉验收规则](.claude/rules/astryx-ui.md)。
