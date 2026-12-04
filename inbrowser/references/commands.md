# 命令参考

所有示例前缀为 `python scripts/browser.py`。全局 `--data-dir PATH` 必须放在命令前。
CLI 输出 UTF-8 JSON。成功：`{"ok":true,"result":...}`；失败：`{"ok":false,"error":{"code":"...","message":"..."}}`，失败退出码 1。可选 error.details 提供失败阶段、脱敏诊断和操作是否可能已生效。
参数解析错误由 argparse 输出至 stderr，退出码 2。长下载返回 job，不阻塞 CLI。
若操作成功但登录态写回失败，result.warning 返回 AUTH_SAVE_FAILED 和 operation_succeeded=true；不要重复已成功的操作，先处理存储问题。status.persistence_error 也会报告后台保存失败。

## 环境、账号、会话

```text
doctor
browser-check [--headless] [--channel chromium|chrome|msedge]
start
stop
accounts
account-add --account ID --label LABEL --url URL [--alias ALIAS ...]
open [--account ID] [--url URL] [--task TASK_ID] [--headless] [--channel chromium|chrome|msedge]
sessions
status --session SID
close --session SID
login --session SID [--url LOGIN_URL]
resume --session SID --confirm-account ACCOUNT_ID
```

`open` 不选账号则为匿名；选账号但不传 URL 则打开该账号 entry_url。普通命令自动启动后台服务。默认有界面，优先同模式上次成功的选择，再尝试 Edge、Chrome、配套 Chromium；显式 channel 不回退。新浏览器启动时先验证本地交互，普通 open 不下载软件。无头模式不能用户接管。
`open` 不传 URL 和账号会打开空白页，可分别用 `open`、`open --headless` 验证有界面和无头启动；测试后关闭会话。无头成功不证明有界面浏览器可用，二者可能使用不同的可执行文件。`doctor.chromium_installed` 只检查配套 Chromium 文件存在，不证明能启动或本机浏览器不可用。browser-check 实际验证并关闭测试浏览器，保存成功选择；不启动服务、不操作账号。status/open 返回实际 channel 和 javascript_running。
`accounts` 只返回元信息及是否保存过登录态；`has_login_state` 不代表登录仍有效。没有自动账号推荐。
`login` 返回 LOGIN_REQUIRED 并暂停操作；`resume` 的账号确认是调用者声明，不是网站身份检测。

## 页面操作

```text
snapshot --session SID
navigate --session SID --url URL
click --session SID --ref REF
fill --session SID --ref REF --text TEXT
press --session SID --ref REF --key Enter
select --session SID --ref REF --value VALUE
scroll --session SID [--x 0] [--y 700]
wait --session SID [--milliseconds 500]
tab-new --session SID [--url URL]
tab-select --session SID --tab TAB_ID
tab-close --session SID
```

snapshot 返回标题、URL、最多 30000 字符的可见文本及最多前 500 个候选元素中的可见元素。每个元素有 ref/tag/name/type/href。不读取输入框 value。
ref 绑定当次快照中的实际元素；页面变动可能使其失效。STALE_REF 时重新 snapshot，不猜测引用。
`wait` 上限 10000ms；`status` 返回 tabs 和当前页标识。最后一页需用 close 关闭会话。

## JavaScript

```text
js --session SID (--script JAVASCRIPT | --file UTF8_FILE) [--arg JSON] [--timeout-ms 15000]
```

在当前活动标签页执行 Playwright page.evaluate 表达式或函数，可读取、点击、填值和操作 DOM。函数接收 --arg 的 JSON 值；支持 async 函数及 Promise。
例如 `--script '() => document.title'`；复杂脚本优先使用 --file，避免 PowerShell 转义问题。文件在 CLI 端读取，源码上限 256000 UTF-8 字节，不是服务器文件路径。
返回 `{"value":...,"untrusted_content":true}`；undefined 返回 null。应返回 JSON 兼容值，结果上限 1 MB，不返回 DOM 节点或循环对象。
与普通操作共享会话锁、用户接管禁止操作及登录态保存规则。无论成功失败，执行使旧元素 ref 失效。
超时范围 1–60000ms。JS_TIMEOUT 只表示等待超时，不保证页面代码已停止；status.javascript_running=true 时只允许查询状态/关闭会话，禁止新页面操作和 login/resume。完成后恢复操作资格，需观察页面再判断是否重试；一直不结束则 close 会话。
JS 异常信息脱敏，不回传页面原始异常或脚本源码。结果为不可信网页数据。JS 可产生副作用，应遵循用户任务授权；不能重复提交未知结果的操作。

## 提取与截图

```text
extract --session SID [--kind text|links|tables] [--selector CSS] [--format json|md] [--filename NAME]
screenshot --session SID [--full-page | --ref REF | --clip X Y WIDTH HEIGHT] [--filename NAME.png]
```

extract 默认返回 body 可见文本。较长结果自动保存 JSON 并返回路径与截断预览。指定 format 则始终导出。
selector 选择提取根元素；links/tables 查找其后代节点。Markdown 为正文文本附来源，不保证还原原网页排版。
截图坐标使用 CSS 像素。整页截图仅覆盖当前已加载内容。返回绝对 path、width、height、url。

文件统一放在 `data/tasks/TASK_ID/{pages,screenshots,downloads}`。filename 只接受文件名，不接受路径；已有同名文件会失败，不覆盖。

## 下载

```text
download --session SID (--url URL | --ref REF) [--filename NAME] [--max-bytes 1073741824]
media-list --session SID
media-download --session SID (--url URL | --media MEDIA_ID) [--audio-only] [--format FORMAT] [--max-bytes 1073741824] [--timeout 1800]
download-status --job JOB_ID
download-cancel --job JOB_ID
```

- download URL：HTTP(S) 流式下载，使用浏览器针对目标 URL 匹配的 cookies，重定向时重新匹配。默认文件扩展名 .bin，已知格式时自行指定 filename。不执行 JS。
- download REF：点击快照中的下载按钮，接收浏览器下载。默认使用网站建议名称；非法文件名时可指定 filename。max-bytes 不适用于浏览器原生下载。
- media-list：返回 DOM 媒体元素和创建会话后观察到的媒体响应，包含 media_id/url/type/source。音视频分片也可能是候选，不保证候选都是完整媒体。可直接给 media-download 传页面 URL 让 yt-dlp 提取。
- media-download：独立进程运行 yt-dlp，cookies 通过 stdin 传入内存，不落 cookies 临时文件。audio-only 选取音频格式，不承诺转换为 mp3；格式参数遵循 yt-dlp 的 format selector，不能传任意命令行参数。合并分轨需要系统 FFmpeg。
- job 状态：QUEUED / RUNNING / COMPLETED / FAILED / CANCELLED。返回 bytes，部分媒体包含 total_bytes。媒体重试或分轨时 bytes 是当前下载流的进度，不是最终总大小。
- 完成后 result 提供 path 或 files 数组。失败信息脱敏，避免 URL 令牌或 cookies 出现在错误日志中。取消会终止媒体进程及子进程并清理该任务的未完成媒体文件。
- 同一会话有下载时，不允许 close 或 login；先查询或取消。stop 会取消全部下载并关闭浏览器。

## 常见错误

| code | 处理 |
| --- | --- |
| NOT_INSTALLED / MEDIA_DEPENDENCY_MISSING | 运行安装脚本或加 --media |
| KEYRING_UNAVAILABLE / AUTH_DECRYPT_FAILED | 检查系统 keyring、用户、路径或环境密钥，不输出凭据 |
| ACCOUNT_BUSY | 使用现有会话或结束原会话 |
| USER_CONTROL | 等待用户确认后 resume |
| ACCOUNT_MISMATCH | 确认实际账号，不要覆盖错误账号的登录态 |
| STALE_REF | 重新 snapshot |
| BROWSER_NOT_INSTALLED / NO_USABLE_BROWSER | 浏览器选择失败，读取 details 与 installation.md；不要因缺少 Chromium 就忽略可用本机浏览器 |
| BROWSER_DISPLAY_UNAVAILABLE | 在用户交互桌面启动服务；headless 无法替代扫码接管 |
| BROWSER_ACCESS_DENIED / BROWSER_DISK_FULL / BROWSER_DEPENDENCIES_MISSING | 环境错误，按 installation.md 检查证据和修复范围 |
| BROWSER_LAUNCH_FAILED / BROWSER_LAUNCH_TIMEOUT / BROWSER_PROBE_FAILED | doctor 后用不带 URL/账号的 open 隔离启动问题；可测试已安装的 --channel chrome 或 msedge |
| BROWSER_DRIVER_FAILED / BROWSER_SELECTION_SAVE_FAILED | 驱动或偏好存储失败，按 installation.md 检查环境 |
| BROWSER_CONTEXT_FAILED / BROWSER_PAGE_FAILED | 浏览器已启动但会话创建失败，检查浏览器状态 |
| BROWSER_NAVIGATION_FAILED / BROWSER_NAVIGATION_TIMEOUT | 浏览器已启动，初次导航失败且新会话已关闭；检查网络/网站，勿直接归因于服务故障 |
| BROWSER_ERROR / BROWSER_TIMEOUT | doctor、status、重新观察页面；勿盲目重复提交 |
| JS_TIMEOUT / JS_RUNNING | 用 status 检查是否仍执行，勿盲目重试；必要时关闭会话 |
| JS_EXECUTION_FAILED / JS_RESULT_INVALID / JS_RESULT_TOO_LARGE | 脚本可能已产生副作用；检查页面再修正脚本或结果结构 |
| CLIENT_TIMEOUT | 服务可能仍在执行，先查询状态 |
| DOWNLOAD_BUSY | 等待或取消下载 |
| SIZE_LIMIT | 确认资源大小后调整上限 |
| MEDIA_DOWNLOAD_FAILED | 检查网站支持、权限、FFmpeg 与 yt-dlp 版本 |
