# inbrowser

让 Agent 操作独立浏览器：多账号登录态复用、网页交互、内容提取、截图、文件及音视频下载。

**Agent 做判断，Python 执行操作。** 不需要 API Key，不接入大模型，不使用数据库。账号元信息与加密登录态保存在同一个 JSON 文件中。

## 通过 GitHub 地址安装

**不依赖 Codex 内置安装脚本，也不要求 Git。** 若提示缺少 `install-skill-from-github.py`，请继续使用[项目安装入口](../README.md#不依赖-codex-自带安装器)，完整流程见 [installation.md](references/installation.md)。缺少兼容 Python 时，由 Agent 请求授权后自动安装，再继续完成 Skill 安装。

本项目位于 `KSkills/inbrowser`，`inbrowser/` 是包含 `SKILL.md` 的 Skill 根目录。向具备本地命令执行能力的 Agent 发送：

> 请从 https://github.com/kevin-chaos/KSkills/tree/main/inbrowser 安装 inbrowser Skill。先阅读该子目录中的 SKILL.md 和 references/installation.md，将完整的 inbrowser 子目录安装到你的 skills 目录，运行安装脚本和 doctor，并用无登录网页验证能打开、截图和关闭。不需要配置大模型 API。也请安装音视频下载依赖。

也可从 [Gitee 镜像](https://gitee.com/kevinchaos/KSkills/tree/main/inbrowser) 安装。Agent 应获取完整的 `inbrowser` 子目录，放到宿主发现 Skill 的目录（例如 Codex 的 `$CODEX_HOME/skills/inbrowser`，未设置时为 `~/.codex/skills/inbrowser`），然后在安装后的 Skill 根目录执行：

```sh
python scripts/install.py --media
python scripts/browser.py doctor
```

当前以 Windows 为支持和验收范围，不提供 Linux 支持。安装器先验证本机 Edge/Chrome，成功则无需下载 Chromium；需要下载时，取得授权后附加 `--allow-browser-install`。Python 依赖只安装到项目 .venv，前置检查使用 `python scripts/check_environment.py`。FFmpeg 单独安装。

安装目录中不要再嵌套一层 `inbrowser`。宿主若未立即发现新 Skill，刷新 Skill 列表或重启宿主。其他 Agent 的发现目录可能不同，应遵循对应宿主的安装机制。

## 最小使用示例

```sh
python scripts/browser.py account-add --account work --label "工作账号" --url https://example.com
python scripts/browser.py open --account work
```

从返回 JSON 取得会话 ID；以下 `SESSION_ID` 需要替换成真实值：

```sh
python scripts/browser.py snapshot --session SESSION_ID
python scripts/browser.py login --session SESSION_ID
# 用户在独立窗口完成登录并确认账号身份后：
python scripts/browser.py resume --session SESSION_ID --confirm-account work
python scripts/browser.py screenshot --session SESSION_ID --full-page
python scripts/browser.py extract --session SESSION_ID --format md
python scripts/browser.py close --session SESSION_ID
```

`example.com` 仅用于演示地址格式，请换成实际网站。无登录任务可直接 `open --url URL`。

## 能力与边界

| 能力 | 支持范围 |
| --- | --- |
| 浏览器 | 优先已验证选择、系统 Edge / Chrome，再使用配套 Chromium；默认独立可见窗口 |
| 登录态 | cookies、localStorage、IndexedDB；按账号加密；不恢复 sessionStorage |
| 操作 | 多标签页、导航、点击、输入、按键、选择、滚动、CLI JavaScript 注入 |
| 内容 | 可见文本、链接、表格，Markdown / JSON 导出 |
| 截图 | 视口、整页、元素、坐标区域，PNG |
| 下载 | 浏览器下载、带会话 cookies 的 HTTP(S) 直链、yt-dlp 支持的媒体 |
| 下载管理 | 进度查询、取消；默认直链/媒体上限 1 GiB，可调整 |
| 接管 | 用户登录时暂停自动化，确认身份后保存并恢复 |

仅依赖 localStorage 中 bearer token 的直链接口，不会自动获得 Authorization 头；可尝试网站自己的下载按钮。不能保证所有网站可访问、所有媒体可下载，不绕过 DRM。直播录制不在本版范围内。

运行数据默认在项目 `data/`，由 `.gitignore` 排除。系统 keyring 不可用时，认证保存会明确失败，不退回明文。移动目录或更换电脑可能需要重新登录。浏览结果和下载文件本身不加密，请按需要清理。

## 开发和验证

Python 源码直接放在 `src/` 下，由 `pyproject.toml` 映射为 `inbrowser` 包。修改目录布局后需重新运行安装脚本，更新虚拟环境中的包映射。

```sh
python scripts/install.py --media --dev
# Windows:
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

测试使用本地模拟网站和临时加密密钥，不需要真实账号。Windows CI 配置见集合仓库根目录的 [inbrowser-tests.yml](../.github/workflows/inbrowser-tests.yml)。

更多内容：[安装与发布](references/installation.md) · [命令参考](references/commands.md)。

可运行 `python scripts/package.py` 生成 `dist/inbrowser-skill.zip`，其中只包含源码、Skill、文档和测试，不包含运行数据或虚拟环境。解压后的 `inbrowser` 文件夹可以独立安装，也可以作为集合仓库中的子目录。
