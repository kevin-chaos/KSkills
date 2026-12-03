# 安装、升级与发布

## Agent 安装流程：不依赖 Codex 安装辅助脚本

缺少 `install-skill-from-github.py` 时，直接使用本项目入口继续完成已授权的 Skill 安装，不应让用户确认是否改用 Git。Git 也不是前置条件。

### 1. 获取项目入口

项目来源：[GitHub](https://github.com/kevin-chaos/KSkills) 或 [Gitee](https://gitee.com/kevinchaos/KSkills)。已获取完整仓库时使用根目录脚本；仅取得 inbrowser 子目录或独立 Skill ZIP 时，根目录引导器不在其中，应另外获取以下入口，不能假定它们已在本地：

- Windows：[install.ps1](https://raw.githubusercontent.com/kevin-chaos/KSkills/main/install.ps1)
- macOS/Linux：[install.sh](https://raw.githubusercontent.com/kevin-chaos/KSkills/main/install.sh)
- 已有兼容 Python：[install.py](https://raw.githubusercontent.com/kevin-chaos/KSkills/main/install.py)

先将脚本下载为本地文件并阅读，再执行，不使用未经阅读的远程脚本管道。系统引导器若找不到同目录的 install.py，会从指定来源和版本下载。首次完全无法获取 GitHub 内容时，仓库内部策略不能帮 Agent 获知其他入口：必须先由用户或其他可用渠道提供 Gitee 地址或源码包。安装器不会静默切换仓库来源。

### 2. 检查 Python；缺失时授权后自动安装

Windows：`powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 -Check`。
macOS/Linux：`bash install.sh --check`。

状态 PYTHON_READY 表示发现了兼容 Python；PYTHON_INSTALL_REQUIRED（退出码 3）表示需要安装环境。此时 Agent 向用户说明计划：下载并校验 uv 0.9.21，使用它安装 Python 3.11 到当前用户目录，不修改系统 Python或全局 PATH、不使用管理员权限。得到授权后由 Agent 自动执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 -AllowPythonInstall -Media
```

```sh
bash install.sh --allow-python-install --media
```

已有兼容 Python 时无需环境安装授权，直接省略 AllowPythonInstall 参数。`-Python PATH` / `--python PATH` 可指定解释器。检测同时检查 Python 3.10+、venv 和 ensurepip 模块，避免缺少虚拟环境支持的系统 Python 被误判为就绪。

uv 二进制取自 astral-sh/uv 的固定版本 GitHub Release，按发布方同源 SHA-256 校验；Python 下载与校验交给 uv 的受管运行时机制。同源校验可发现下载损坏，不等同于独立签名验证。Windows 支持 x64/ARM64，macOS 支持 Intel/Apple Silicon，Linux 支持 x64/ARM64 的 glibc/musl；最终兼容性仍受发行版、系统版本及 Playwright 限制。

Windows 用户运行时位于 `%LOCALAPPDATA%/KSkills/runtime`；Unix 位于 `${XDG_DATA_HOME:-~/.local/share}/kskills/runtime`。安装禁用 bin 快捷入口，Windows 同时禁用 Python 注册表登记；直接使用解释器绝对路径继续执行，不要求重新打开终端。Windows 引导器使用 PowerShell 的 HTTPS 下载能力；Unix 需要 bash、curl 或 wget、tar，以及 sha256sum 或 shasum。

### 3. 安装到宿主 Skill 目录

已有 Python 时可以直接运行：

```text
python install.py inbrowser --media
```

默认目标是 `$CODEX_HOME/skills/inbrowser`；CODEX_HOME 未设置时为 `~/.codex/skills/inbrowser`。其他 Agent 用 `--destination` 指定其 Skill 目录。该参数是最终 inbrowser 目录，而非父目录。系统引导器支持对应的参数并转发。

统一安装器只使用标准库。完整仓库中默认使用相邻的 inbrowser 源码，否则下载 HTTPS ZIP，不需要 Git。运行目录可以与脚本目录不同。

```text
python install.py [inbrowser]
  [--source github|gitee] [--ref main|TAG|COMMIT]
  [--source-dir LOCAL_SKILL_DIR | --archive LOCAL_ZIP]
  [--sha256 ARCHIVE_SHA256] [--destination EXACT_SKILL_DIR]
  [--media] [--skip-browser] [--with-deps]
  [--files-only] [--adopt-existing]
```

- `--source-dir`：指定本地完整 Skill 源码；不能与目标相同或相互嵌套。
- `--archive`：安装已获取的仓库/Skill ZIP；`--sha256` 可指定预期校验值。源码离线可用不代表依赖和浏览器已离线就绪。
- `--ref`：需要固定来源时使用不可变提交；远程包的实际 SHA-256 写入安装记录。仅下载成功和 ZIP 完整性不等同于版本来源的独立校验。
- `--files-only`：仅安装源码，返回 FILES_INSTALLED，不声称可运行。
- `--skip-browser`：安装 Python 依赖但跳过配套 Chromium及浏览器验证，返回 DEPENDENCIES_INSTALLED。
- `--with-deps`：允许 Playwright 安装 Linux 系统包，可能需要管理员操作。Agent 应在用户授权后使用该选项。
- `--adopt-existing`：接管没有安装记录的旧安装。必须先检查本地修改；该选项明确允许替换本次源码同名文件，保留 data、.venv 及其他文件。

正常流程：暂存并验证源码 → 安装文件 → 调用 Skill 依赖脚本 → 在本地页面验证无头 Chromium启动、截图和退出 → 返回 READY。验证不访问外部网页，也不操作真实账号。

安装记录保存在目标目录 `.kskills-install.json`，包括文件哈希、来源和阶段。下载/源码校验失败不更改原安装；普通源码写入错误恢复原文件。依赖安装或浏览器验证失败返回 DEPENDENCIES_FAILED，保留已安装源码和账号数据，修正网络/依赖问题后重跑同一命令即可。断电、强制杀进程或磁盘故障不承诺完整回滚，遗留暂存/备份目录需要检查后处理。

### 4. 已在 Skill 目录时安装运行依赖

以下命令只准备当前 Skill 的运行环境，不负责将目录安装到宿主，也不负责安装系统 Python：

```text
python scripts/install.py [--media] [--dev] [--skip-browser] [--with-deps]
python scripts/browser.py doctor
```

`--media` 安装 yt-dlp；FFmpeg 单独安装，合并/转换音视频需要。`--dev` 安装测试工具。依赖使用项目内 `.venv`，不修改全局 Python。doctor 只是环境检查，完整安装器另有实际浏览器验证。

下载遵循相关工具各自的代理设置；本项目不自动修改系统代理或 pip 镜像。`PLAYWRIGHT_BROWSERS_PATH` 若自定义，安装与运行需保持一致。安装完成后按宿主能力刷新 Skill 发现，必要时重启宿主；不保证下一轮一定自动可见。

### 5. 等待安装结束并恢复原任务

Agent 应将环境准备视为当前任务的一部分：

- 执行工具返回进程或会话 ID 时，保存 ID，通过该工具的等待/轮询能力获取后续输出和退出码。单次等待超时、下载进度或暂时没有输出均不代表安装失败或完成；不要并发启动第二个安装器。
- 安装期间提供简短进度更新，并继续等待。不能以“仍在下载，等完成后继续”作为最终回复；最终回复本身不会安排后续执行。
- 退出码为 0 后，用安装目录的 `scripts/browser.py doctor` 检查环境，再用 `open --url about:blank --headless` 验证实际启动，关闭返回的测试 `session_id`。这些命令都通过 `python scripts/browser.py` 执行，不访问账号网站。根目录完整安装器本次已返回 `READY` 时，可复用其实际浏览器验证结果。仅有 `--files-only`、`--skip-browser` 或 doctor 成功不足以确认浏览器可用。
- 验证通过后立即继续用户原任务，如查询账号元数据、打开目标页；需要登录时按 Skill 的 login/resume 流程交给用户。
- 进程非零退出时读取具体错误，区分 Python 依赖、Chromium 下载和浏览器启动失败，修复原因后再重试。同一原因修复后仍失败时停止盲目重试，报告失败步骤、错误及下一步需要的信息或操作，不声称环境就绪。
- 若持续无进展，检查进程是否仍存活及最近输出，不能只凭一次工具超时判断卡死。需要终止重试时，先终止并确认原安装进程已退出。跨轮恢复时先核实原进程状态；不要因丢失会话 ID 就重复安装。
- 仅在确需用户授权、登录、补充信息，或执行环境无法继续等待时暂停；明确说明实际阻塞点、安装是否仍在运行及恢复方式。用户取消时停止任务，并处理由本次任务启动的安装进程。

## 数据和密钥

默认 `<skill>/data`；可通过 `INBROWSER_HOME` 或 CLI 全局参数 `--data-dir` 指定绝对路径。直接安装 wheel 且没有 Skill 目录时默认 `~/.inbrowser`。

账号 JSON 的 `storage_state_encrypted` 是 Fernet 加密字符串，内含 Playwright storage_state。Windows/macOS 通常使用系统凭据库；Linux 需要可用且已解锁的 keyring/Secret Service。keyring 服务名为 `inbrowser`，项目数据路径的哈希区分密钥。

受控环境可通过 `INBROWSER_KEY` 注入 Fernet 密钥，避免依赖桌面 keyring。它必须保持稳定，不写入仓库、不在聊天或日志里输出。测试自动生成临时密钥。若更换环境变量，先 stop 再启动后台服务，否则旧进程仍使用旧环境。

运行目录权限依赖当前用户账户。POSIX 新文件/目录使用限制权限；Windows 使用用户目录继承的 ACL，因此不要部署到不可信用户可读写的共享目录。本地服务只监听 127.0.0.1，随机端口和 bearer token，拒绝浏览器 Origin；token 文件位于 data/runtime，不应共享。

已有登录态的会话按命令/30秒周期/正常关闭自动保存；首次登录必须经 login/resume 确认。运行时不自动识别站点身份，`--confirm-account` 必须由 Agent 根据用户确认填写。

## 升级与卸载

升级前结束任务并 `stop`，再运行同一入口。安装器会校验已管理源码的哈希：发现本地修改时停止，不静默覆盖；已丢失的管理文件可以补回，已被新版本移除的管理文件会删除。data 和 .venv 保持原路径，避免破坏账号密钥绑定及虚拟环境路径。先前不是本安装器安装的目录需检查后显式 --adopt-existing。

默认 data/runtime/server.json 存在时拒绝更新；先关闭服务，异常退出的遗留状态须确认进程已停止后处理。使用自定义 INBROWSER_HOME 的会话也应先手动结束。

账号目录更换路径或电脑可能导致原密钥不可用；不要通过明文解密登录态来迁移。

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
