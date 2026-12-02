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

注意：`KSkills` 是集合仓库，`inbrowser/` 才是 Skill 根目录。不要把整个集合仓库直接当作一个 Skill 安装。安装时需要 Python 3.10+；首次安装会下载 Python 依赖和配套 Chromium，音视频合并可能另需 FFmpeg。

## 仓库

- GitHub：https://github.com/kevin-chaos/KSkills
- Gitee：https://gitee.com/kevinchaos/KSkills

本地运行数据、账号凭据、虚拟环境和构建产物不提交到仓库。各 Skill 的支持范围以对应文档为准。
