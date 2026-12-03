# inbrowser

Python 3.10+，源码直接位于 `src/`，通过 pyproject.toml 映射为 Python 包 `inbrowser`。Agent 决定账号和浏览步骤，运行时不调用大模型。
保持 SKILL.md、references/commands.md 与实际 CLI 同步。不得提交 data/、登录态、密钥或浏览内容。
验证：`python -m pytest`、`python -m ruff check .`。浏览器测试需要先安装 Chromium。

## 功能变更后的清理要求

每次功能变更完成后，检查本次变更直接影响范围内的旧实现、
重复逻辑、失效引用、过期配置、文档和临时文件。
对于已被替代且确认不再使用的内容，同步删除或合并并验证。
不要保留“以后可能有用”的备用实现，也不要创建无必要的备份副本。
证据不足的内容保留，并在交付说明中注明。
清理应限定在本次变更相关范围，避免无关的全项目重构。
