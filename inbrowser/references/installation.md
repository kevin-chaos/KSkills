# 安装、升级与发布

## Agent 从 GitHub 安装

1. 默认来源为 `https://github.com/kevin-chaos/KSkills/tree/main/inbrowser`，镜像为 `https://gitee.com/kevinchaos/KSkills/tree/main/inbrowser`。读取 `inbrowser/SKILL.md` 和本文件；若用户指定其他仓库或版本，以用户指定为准。
2. 确认 Python 3.10+ 和 Git 可用。Windows 通常用 `python` 或 `py -3`，macOS/Linux 通常用 `python3`。
3. 确定宿主的 Skill 目录。Codex 默认 `~/.codex/skills`；若设置 `CODEX_HOME`，使用其 `skills` 子目录。其他宿主遵循自己的约定。
4. 若宿主提供 GitHub Skill 安装器，使用仓库 `kevin-chaos/KSkills` 和路径 `inbrowser` 安装。否则将集合仓库克隆到独立暂存目录：`git clone --depth 1 https://github.com/kevin-chaos/KSkills.git <暂存目录>/KSkills`，再将其中完整的 `inbrowser` 子目录复制到 `<skills目录>/inbrowser`。Gitee 替换为 `https://gitee.com/kevinchaos/KSkills.git`。不要直接克隆整个集合仓库到 `<skills目录>/inbrowser`，否则入口会多嵌套一层。路径有空格时正确引用。目标已存在时先检查，不覆盖已有代码或 data。
5. 在安装后的 `inbrowser` 根目录运行 `python scripts/install.py`，需要媒体则添加 `--media`。它创建项目内 `.venv`、安装 editable 包并下载 Chromium。
6. 运行 `python scripts/browser.py doctor`，检查 Chromium、媒体依赖和 keyring。doctor 只是环境检查，不代表浏览器已成功启动。
7. 运行 `open --url https://example.com`（无桌面的环境用 `--headless`），取 session_id，执行 snapshot、screenshot、close。仅测试无登录页面，不创建用户账号或处理真实凭据。
8. 提醒宿主刷新 Skill 发现；交付实际安装位置和检查结果。

`inbrowser` 子目录才是完整 Skill，不要只复制 SKILL.md。源代码、scripts、references、pyproject.toml 都需要保留。安装不依赖 PyPI 上名为 inbrowser 的包，也无需运行未知远程 shell 脚本。

## 安装选项

```text
python scripts/install.py [--media] [--dev] [--skip-browser] [--with-deps]
```

- `--media`：安装 yt-dlp。FFmpeg 是系统程序，脚本不自动下载安装它。
- `--dev`：安装 pytest、ruff、build 等开发依赖。
- `--skip-browser`：跳过 Chromium 下载；之后用 `open --channel chrome` 或 `--channel msedge`，或自行安装配套 Chromium。
- `--with-deps`：让 Playwright 安装 Linux 系统依赖，可能涉及管理员权限。默认不执行。

依赖下载遵循 pip/Playwright 的标准代理与镜像设置。浏览器默认放在 Playwright 用户缓存中；若设置 `PLAYWRIGHT_BROWSERS_PATH`，安装和运行必须保持相同值。

## 数据和密钥

默认 `<skill>/data`；可通过 `INBROWSER_HOME` 或 CLI 全局参数 `--data-dir` 指定绝对路径。直接安装 wheel 且没有 Skill 目录时默认 `~/.inbrowser`。

账号 JSON 的 `storage_state_encrypted` 是 Fernet 加密字符串，内含 Playwright storage_state。Windows/macOS 通常使用系统凭据库；Linux 需要可用且已解锁的 keyring/Secret Service。keyring 服务名为 `inbrowser`，项目数据路径的哈希区分密钥。

受控环境可通过 `INBROWSER_KEY` 注入 Fernet 密钥，避免依赖桌面 keyring。它必须保持稳定，不写入仓库、不在聊天或日志里输出。测试自动生成临时密钥。若更换环境变量，先 stop 再启动后台服务，否则旧进程仍使用旧环境。

运行目录权限依赖当前用户账户。POSIX 新文件/目录使用限制权限；Windows 使用用户目录继承的 ACL，因此不要部署到不可信用户可读写的共享目录。本地服务只监听 127.0.0.1，随机端口和 bearer token，拒绝浏览器 Origin；token 文件位于 data/runtime，不应共享。

已有登录态的会话按命令/30秒周期/正常关闭自动保存；首次登录必须经 login/resume 确认。运行时不自动识别站点身份，`--confirm-account` 必须由 Agent 根据用户确认填写。

## 升级与卸载

升级前结束任务并 `stop`。如果使用完整集合仓库 checkout，则检查本地修改后拉取选定的分支/版本；如果由安装器或复制子目录安装，则重新获取指定版本的 `inbrowser` 源码，并在保留 data、.venv 和本地修改的前提下更新。之后重新运行安装脚本。不要删除 data。移动路径可能无法找到原 keyring 密钥，重新登录即可；不要将旧账号文件明文解密作为迁移手段。

卸载前 stop，再移除 Skill 目录；该操作也删除默认位于项目内的资料。需要保留的导出文件先单独保存。系统 keyring 条目和共享 Playwright 缓存可能仍然存在，可通过系统凭据管理器/Playwright 工具按需清理，不应删除其他应用的凭据或浏览器。

## 已知限制

- Python 3.10+ 不代表操作系统一定受 Playwright 支持；具体 OS/架构以所安装 Playwright 的支持列表为准。
- 无桌面服务器只支持无头自动化；本版未提供远程可视化登录。要交给用户登录请使用桌面上的 headed 会话。
- 不支持 sessionStorage、持久化 profile、浏览器扩展或设备绑定认证恢复；此类网站需要后续适配。
- 快照与提取当前只遍历主页面，不自动深入 iframe；嵌入式复杂应用需要后续增加 frame 操作。
- 下载任务、标签页和元素引用保存在进程内，崩溃后无法恢复。任务导出保留在磁盘，当前无自动保留期清理。
- 直链下载不执行页面 JS，不复制任意 Authorization 头；按 URL 获取 cookies 并逐跳重新匹配，不能替代所有网站的下载接口。
- 媒体提取器会随网站变化而失效；在项目虚拟环境中更新 yt-dlp 后再验证。没有 DRM 解密或直播录制。
- 浏览器按钮下载使用浏览器原生下载机制，无法在传输开始前保证大小上限；直链和媒体下载提供大小限制，媒体在进度回调检查时可能短暂超出。

## GitHub 发布检查

`KSkills/inbrowser` 提交源码、Skill、文档和测试；CI 放在集合仓库根目录的 `.github/workflows/`。不提交 data、.venv、.env、浏览内容或密钥。首次 `git add` 前检查 `git status --ignored`；发布前查看暂存文件。推荐通过 `python -m build` 验证 Python 包，Skill 安装以完整 `inbrowser` 子目录为准。

当前尚未指定开源许可证，由作者选择并添加 LICENSE，以明确他人的使用与再分发权限。

Playwright 暂固定在 1.61 系列以对应本版验证的浏览器协议。升级该范围时应重新运行浏览器与下载集成测试。
