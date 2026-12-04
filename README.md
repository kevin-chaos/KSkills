# KSkills

可供 Agent 安装和使用的 Skill 集合。每个 Skill 位于独立子目录，包含自己的 `SKILL.md`、程序和使用说明。

| Skill | 功能 | 说明 |
| --- | --- | --- |
| [inbrowser](inbrowser/) | 独立浏览器、账号登录态复用、网页操作、截图与音视频下载 | [使用与安装](inbrowser/README.md) |

## 安装 inbrowser

向具备本地命令执行能力的 Agent 发送以下提示词：

> 请从 https://github.com/kevin-chaos/KSkills/tree/main/inbrowser 安装 inbrowser Skill。先阅读该子目录中的 SKILL.md 和 references/installation.md，将完整的 inbrowser 子目录安装到你的 Skill 目录，运行 scripts/install.py --media 和 doctor，并用无登录网页验证浏览、截图及关闭功能。不需要配置大模型 API。

GitHub 不便访问时可以使用 Gitee 镜像：

> 请从 https://gitee.com/kevinchaos/KSkills/tree/main/inbrowser 安装 inbrowser Skill，按照该目录中的安装说明完成安装和验证。

注意：`KSkills` 是集合仓库，`inbrowser/` 才是 Skill 根目录。不要把整个集合仓库直接当作一个 Skill 安装。安装时需要 Python 3.10+；Python 依赖安装到项目 .venv；优先验证本机 Edge/Chrome，均不可用时经授权下载配套 Chromium（--allow-browser-install / -AllowBrowserInstall）。当前 inbrowser 验收范围为 Windows；音视频合并可能另需 FFmpeg。

### 不依赖 Codex 自带安装器

没有 `install-skill-from-github.py` 或 Git 时，直接使用本项目入口继续安装。完整流程见 [安装说明](inbrowser/references/installation.md)。从完整仓库目录执行：

```powershell
# Windows：已有兼容 Python 时直接安装；否则输出授权安装计划
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Media
# 仅在用户同意安装计划后追加 -AllowPythonInstall
```

```sh
# macOS / Linux
bash install.sh --media
# 仅在用户同意安装计划后追加 --allow-python-install

# 已有 Python 3.10+，不需要系统引导时
python install.py inbrowser --media
```

引导脚本也可单独下载运行，会获取同一来源/版本的 `install.py`；不要求 Git。缺少 Python 时，经用户授权自动安装到用户目录，不替换系统 Python、不修改全局 PATH。默认安装到 `$CODEX_HOME/skills/inbrowser` 或 `~/.codex/skills/inbrowser`。

首次连项目内容都无法获取时，仓库内部无法提供兜底：请改用可访问的 Gitee 地址或离线源码包。只有拿到安装入口后，项目内的下载和重试逻辑才会生效。

## 仓库

- GitHub：https://github.com/kevin-chaos/KSkills
- Gitee：https://gitee.com/kevinchaos/KSkills

本地运行数据、账号凭据、虚拟环境和构建产物不提交到仓库。各 Skill 的支持范围以对应文档为准。
