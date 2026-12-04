# 安装、环境诊断与修复

仅在首次安装、依赖缺失或运行环境/浏览器启动故障时读取。日常浏览规则见 SKILL.md，命令协议见 commands.md。
当前支持和验证范围为 Windows；本轮不提供 Linux 支持，macOS 未纳入验收。
运行时不调用大模型：程序返回证据，Agent 判断、取得必要授权并完成修复。

## 1. 获取项目及准备 Python

不依赖 Codex 的 `install-skill-from-github.py`，不要求 Git；缺少该辅助脚本时直接使用项目入口。
来源：[GitHub](https://github.com/kevin-chaos/KSkills) 或 [Gitee](https://gitee.com/kevinchaos/KSkills)。
入口位于集合仓库根目录，不在独立 Skill ZIP 内：
[install.ps1](https://raw.githubusercontent.com/kevin-chaos/KSkills/main/install.ps1)、
[install.py](https://raw.githubusercontent.com/kevin-chaos/KSkills/main/install.py)。
下载为本地文件并阅读后执行，不执行未经阅读的远程脚本管道。不能访问 GitHub 时，可使用用户提供的 Gitee 来源或源码包，不静默更换来源。

已有 Python 3.10+，且 venv/ensurepip 可用时，直接继续。否则运行根目录入口：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 -Check
```

返回 PYTHON_INSTALL_REQUIRED 时，说明将下载并校验 uv 0.9.21、安装受管 Python 3.11 到当前用户目录，不修改系统 Python、全局 PATH 或使用管理员权限。
取得授权后运行 `install.ps1 -AllowPythonInstall`。入口会继续安装项目；浏览器下载授权由下面的流程处理，可在已授权时附加 `-AllowBrowserInstall`。
用户已明确授权同一范围时不要重复询问。`-Python PATH` 可指定现有解释器。
Windows 受管运行时位于 `%LOCALAPPDATA%/KSkills/runtime`。同源哈希校验可发现损坏，不等于独立签名验证。

## 2. 安装 Skill 文件

完整仓库中使用根目录安装器，默认读取相邻 inbrowser 源码；否则下载 HTTPS ZIP：

```text
python install.py inbrowser [--media] [--allow-browser-install] [--headless]
  [--source github|gitee] [--ref main|TAG|COMMIT]
  [--source-dir LOCAL_SKILL_DIR | --archive LOCAL_ZIP]
  [--sha256 ARCHIVE_SHA256] [--destination EXACT_SKILL_DIR]
  [--skip-browser] [--files-only] [--adopt-existing]
```

默认安装到 `$CODEX_HOME/skills/inbrowser`，未设置时为 `~/.codex/skills/inbrowser`。
`--destination` 是最终 Skill 目录，不是父目录；不要再嵌套一层 inbrowser。
安装器记录文件哈希和来源，升级拒绝静默覆盖本地修改。`--adopt-existing` 用于接管无记录的旧安装，先检查修改并确认其覆盖范围。
`--files-only` 只返回 FILES_INSTALLED；`--skip-browser` 只准备 Python 环境，返回 DEPENDENCIES_INSTALLED，均不表示浏览器可用。
`READY` 表示本次请求模式的本地验证成功；`--headless` 的 READY 不证明可以扫码接管。

## 3. 项目虚拟环境和依赖

在安装后的 Skill 目录执行：

```text
python scripts/check_environment.py [--media] [--dev]
python scripts/install.py [--media] [--dev] [--skip-browser]
  [--allow-browser-install] [--headless]
```

前置检查入口只依赖标准库启动，检查 `.venv` 解释器是否可执行、是否隔离、Python 版本、项目导入、pyproject.toml 所列版本及 pip check 的依赖完整性。即使项目依赖未安装，也能返回结构化结果。
依赖清单只维护在 pyproject.toml；Agent 不另外维护一份版本列表。普通使用不需要 --dev。
安装器按清单将缺失/不合要求的依赖装入 `.venv`，不修改全局 Python。已有环境健康时跳过重复安装。
若 `.venv` 损坏，先查明解释器是否被移动、删除或拦截，再制定重建方案；不能直接递归删除一个尚未核实的目录，也不建立无必要备份。
所有运行命令使用 `python scripts/browser.py ...`，自动选择项目虚拟环境。

## 4. 浏览器选择与验证

默认流程为：同一模式上次成功的浏览器 → 本机 Edge → 本机 Chrome → 已安装的配套 Chromium。
每个新启动的候选都在隔离的本地页面上验证读取、填入、点击和截图，关闭测试上下文后才用于任务。不访问账号或外部网站。
成功选择按 headed/headless 分别记录于 data/browser-selection.json；服务内可复用已验证且仍连接的浏览器进程。
自动选择会返回实际 channel。显式 `--channel chromium|chrome|msedge` 只使用该候选，失败时不擅自切换。
复用的是浏览器程序，不是用户日常个人资料；账号仍采用现有临时 context 与加密登录态快照。

```text
python scripts/browser.py doctor
python scripts/browser.py browser-check
python scripts/browser.py browser-check --headless
python scripts/browser.py browser-check --channel msedge
```

doctor 只报告环境信息和保存的偏好，不宣称实际验证通过。`chromium_installed: false` 不代表必须下载：本机 Edge/Chrome 可能可用。
默认 browser-check 验证有界面模式。扫码任务必须验证该模式；程序成功不等于用户确认窗口可见，必要时请用户确认。
普通 open 不会下载软件。安装器先尝试已有浏览器；全部失败且没有明确环境阻塞时返回下载建议。
需要下载而尚未授权时，向用户汇报失败事实、未知原因、计划下载配套 Chromium 及影响。用户同意后执行：

```text
python scripts/install.py --allow-browser-install
```

该参数只授权在有安装建议时下载 Chromium，不授权修改安全策略、关闭防护或安装系统组件。若已有环境可用，即使传此参数也不重复下载。
下载后指定 Chromium 再验证；仍失败则依据新证据处理，不重复下载形成循环。

## 5. 诊断、授权、修复、续接

1. 保存失败命令、error.code/message/details；区分失败阶段、会话是否存在及操作是否可能已生效。原始浏览器日志可能含路径、URL 令牌或环境变量，不输出到聊天或提交仓库。
2. 准确区分事实、推测、未知。找不到 Playwright 预期的可执行文件，不证明整台机器完全没安装该浏览器；进程提前退出也不能直接断言安装损坏。
3. 自动做已授权的只读检查和本地验证。可先验证另一已安装浏览器，不盲目重启共享服务。
4. 新增安装、安全设置修改或影响其他会话时，说明具体计划和影响并取得必要授权；同一已授权范围不要重复询问。不能自行禁用安全软件或规避组织策略。
5. 用户授权后自动执行、等待完成并验证，再恢复原任务。不要只给用户命令或以“请自行修复/重启”结束。
6. 工具返回进程 ID 时持续等待同一进程，提供简短进度；没有输出或一次超时不是安装结果，不并发启动第二个安装器。终止前核实进程，重试前确认原进程已经结束。
7. 不无限重试同一失败。扫码/验证码、组织政策、网站服务不可用等无法自动解决时，明确阻塞点和需要的用户动作；不承诺所有问题必能自动修好。
8. 验证后续接任务。提交、发布等操作失败或超时后可能已经生效，应先核实，不能自动重复；JS 超时同理。

Windows 环境故障重点：浏览器文件不存在/损坏、版本兼容、权限不足、安全策略拦截、非交互桌面、系统版本/架构不支持、磁盘或内存不足。只有有证据时才给出确定根因。
`NO_USABLE_BROWSER.details.attempts` 包含各候选的脱敏结果；`chromium_install_recommended` 只是下一步建议，不是根因结论。
访问网站失败、元素失效、登录过期通常属于日常任务恢复，不应触发浏览器重装。初次导航失败会关闭本次新会话；已存在的会话通过 status 检查现场。

## 6. 登录态、下载与服务

保存登录态需要可用的系统 keyring，或稳定有效的 `INBROWSER_KEY`；不回退明文、不打印密钥。匿名任务不需要账号加密保存。
数据默认在 Skill 的 data/，也可用 `INBROWSER_HOME` 或全局 `--data-dir` 指定。密钥绑定当前用户和数据路径，迁移可能需要重新登录。
账号配置、login/resume 用户确认、Cookie/localStorage/IndexedDB 快照恢复机制保持不变；不支持完整持久化 profile、sessionStorage 或保证设备绑定认证恢复。
媒体下载额外使用 --media 安装 yt-dlp，部分合并/转换需要另外安装 FFmpeg。
下载遵循工具的代理设置，不自动更改系统代理。`PLAYWRIGHT_BROWSERS_PATH` 安装与运行必须一致。
服务保留启动时环境；升级或环境变更后需先检查 sessions/下载任务，再安全停止并重启，不能打断其他任务。

## 7. 升级、清理与发布

升级前结束任务并 stop。根目录安装器检查源码哈希并移除被新版替代的受管文件，保留 data 和 .venv。
存在服务状态文件时拒绝升级；异常退出遗留文件需核实进程已结束，自定义数据目录也需检查。
安装/验证失败保留账号数据，报告阶段；源码文件复制出错会尽量回滚，不承诺断电或磁盘故障的完整恢复。
卸载前 stop，并另存要保留的导出文件；系统凭据库和共享浏览器缓存不应未经检查一并删除。
修改后清理直接影响范围内的旧实现、失效引用和临时文件；不提交 data、.venv、凭据或网页内容。
Windows 验证：`python -m pytest`、`python -m ruff check .`（使用项目虚拟环境解释器）。CI 在集合仓库根 .github/workflows/。
当前未指定开源许可证；发布前由作者决定。Playwright 固定在 1.61 系列，升级应重新验证。
