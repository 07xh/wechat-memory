# 微信记忆 · WeChat Memory

独立单仓，Windows 本地业务与 Cloudflare 控制面分开运行。当前为开发版，云端连接默认关闭。

## 本地验证

在仓库根目录运行以下命令。使用 Python 3.12 和 Node.js 24，无需生产配置。

```sh
python apps/desktop/preview.py
python -m unittest discover -s apps/desktop
cd apps/cloud
npm test
```

- apps/desktop 使用合成分页消息验证授权范围、排序、重复消息处理、关键词查询和通知预览。传入的分页回调必须固定查询范围及快照。预览键不能用作正式滴答去重键。
- apps/cloud 从 [wechat-cloud](https://github.com/07xh/wechat-cloud/tree/b4df561d2217e56d8d14771ef5cc93b0b2ca9b05) 迁入 Worker、数据库迁移、测试和接口说明。未带入部署绑定。不要对已有 D1 重放迁移。
- upstream.lock 只记录上游接口参考版本。没有安装或启动真实读取服务。

## 桌面端连接开发环境

本地读取需要已配置并授权的上游服务。迁移期间保留旧系统作为唯一写入端，新版使用 `sync_preview` 对账。定时任务可在主配置中设置 `"transcribeVoice": true` 请求上游转写，语音候选进入人工复核。修改主配置会重新计算扫描范围。

状态上报与远程查询分别启用。已迁移的默认配置使用当前 Windows 用户的 DPAPI 设备凭据。其他配置可通过环境变量 `WECHAT_CLOUD_DEVICE_TOKEN` 获取配对后的设备令牌。不要将令牌写入仓库。开发版只连接 `https://wechat-cloud-dev.3267597860.workers.dev`。主配置为 `local.json` 时，在同目录建立 `local.json.cloud.json`，内容示例如下。

```json
{
  "reportSync": true,
  "remoteQueries": false,
  "groups": {"demo": "demo@chatroom"},
  "tools": ["group_stats"]
}
```

- 状态上报只发送客户端版本、运行状态和固定错误码。静默时段、缓存命中和查看历史不触发上报。部分群失败记为 `local_partial`。网络失败时保留本地结果，结束回执丢失可能使云端记录停留在运行中。
- 启用远程查询前核对群代号和群 ID 与主配置一致，将 `remoteQueries` 设为 true 后重新加载配置。托管模式由登录任务独立轮询，关闭窗口不影响服务。非托管模式随窗口关闭停止。移除授权后已领取的请求可能等到过期。
- `group_stats` 只回传总数和类型分布。按需增加 `search_messages` 或 `recent_messages` 会回传相应消息片段，远程附件列表关闭。云端会保存查询参数及结果，查询超时不代表删除数据。要求数据完全留在本机时请保持两个开关关闭。
- 独立命令行 `remote_worker.py` 使用独立参数，不读取上述桌面授权文件。不要与工作台并行启动。

## 离线对账

```sh
python apps/desktop/audit.py apps/desktop/example.json --allow demo
```

示例应得到 1 条候选、1 条待核对。输入为合成的 MCP 工具结果页和任务列表，格式见 example.json。实际快照仅保存在忽略目录 local/，禁止提交。群授权由调用方单独指定。命令只输出统计，不连接微信或滴答，不写游标。

分类、日期、脱敏和标题归一化来自 07xh/Academic-OS 的 3cd8b7f 版本。相同标题仅提示核对，无法证明是同一任务。引用、取消及改期进入审核。缺少稳定来源身份时禁止自动写入。输入方需保证所有页面来自同一快照。

## 本地双流程演示

运行 `python apps/desktop/demo.py`。演示仅启动合成数据子进程，以 301 条消息验证跨页查询和只读对账。不会启动微信、读取真实账号、访问网络或写入任务。

local_client.py 对接受信任的本地标准输入输出进程，使用 MCP 2025-03-26。仅请求明确授权群的消息页，禁用媒体和语音转写。服务与客户端需使用同一时区。响应错位或超时会结束进程，需要上层新建会话。总数校验无法检测总数不变的内容替换，不能作为正式同步游标保证。

batch.check_groups 按输入顺序返回本地统计，全成功、部分成功、全失败分别对应 exit_code 0、2、1。计划任务通过 scheduled.py 调用，远程查询及任务写入默认关闭。

## 多群快照批量对账（Windows PowerShell）

在仓库根目录运行合成示例，使用新的临时目录，不覆盖已有数据。

```powershell
$dir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
Set-Content -LiteralPath (Join-Path $dir.FullName 'groups.json') -Value '{"g1":"demo"}' -Encoding Ascii
Copy-Item apps/desktop/example.json (Join-Path $dir.FullName 'g1.json')
python apps/desktop/snapshot_run.py $dir.FullName
python apps/desktop/snapshot_run.py $dir.FullName
```

首次返回 ok，第二次 cached。使用 --force 可强制重新核对。groups.json 是本机维护的授权表，键使用 g1、g2 等非敏感代号，值为精确群 ID。每个代号对应同目录的同名 JSON 快照。请将真实输入放在仓库外的受保护目录，授权表与快照都不能由远端请求改写。

状态文件 audit.sqlite 只保存每个代号最近一次成功的输入与代码联合摘要、候选量和复核量。每次均检查授权与输入，失败不沿用旧统计。全部成功退出 0，部分成功退出 2，全部失败或配置错误退出 1。补齐缺失快照后重新运行即可。缓存命中只代表输入未变，不代表微信有新消息或已完成同步。没有注册计划任务、修改同步游标、写入滴答或上传结果。

## 对账汇总

使用上节的临时目录运行 `python apps/desktop/receipt.py $dir.FullName`。仅输出群数、失败数、缓存命中数、候选数、待复核数和操作名，不联网。云端新增 audit_summary，使用设备身份验证，记录独立审计事件，绝不将对账标为已同步。跨语言测试使用临时目录、合成数据及内存 Worker，不访问生产环境。运行云端测试也需要 Python。

## 本地授权服务入口

connect.py 启动本机已经安装、配置并授权的两个标准输入输出 MCP 服务。客户端使用 2025-03-26 版本和逐行 JSON。它不能直接使用 HTTP 地址。服务程序和配置都必须由本机用户控制，配置中的命令会在本机执行。不要使用聊天附件或远程提供的配置。不要把凭据放在参数里。

在仓库外保存本地 JSON。以下路径和标识仅为占位符，各程序使用绝对路径。reader 应提供 wechat_get_messages，ticktick 应提供 filter_tasks 和 list_completed_tasks_by_date。组名只使用本地代号，值必须是明确的授权群 ID。

```json
{
  "reader": ["C:/LocalServices/reader.exe"],
  "groups": {"g1": "demo@chatroom"},
  "ticktick": ["C:/LocalServices/tasks.exe"],
  "projects": ["example-project"]
}
```

```powershell
$cfg = Join-Path $HOME 'wechat-memory-local.json'
python apps/desktop/connect.py search $cfg --group g1 --keyword 报告 --hours 48
python apps/desktop/connect.py preview $cfg --hours 24
python apps/desktop/connect.py audit $cfg --hours 24
```

search 在终端显示本地脱敏片段，preview 只输出候选统计。只有 audit 启动滴答服务，对照指定项目未完成和近 365 天已完成任务。遇到已知分页未读完标记会停止对账。标题匹配只标记复核。默认不请求语音转写，--voice 可向支持的服务请求转写。上游已缓存的转写可能仍随正文返回。常规对账只处理资源描述，单独的 file 命令可请求文件预览。查询窗口 1 至 168 小时，每群最多 100 页。终端统计不会自动发送。未实现真实写入、远程访问、自动部署或后台调度。

## 按群查看资源

在本地配置中将 attachmentRoot 设为本人授权的专用收件目录的绝对路径。文件预览要求上游提供 wechat_read_file。资源清单每页 100 条，--offset 为清单偏移量。固定 --end 可减少翻页时窗口漂移。

```powershell
$end = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
python apps/desktop/connect.py resources $cfg --group g1 --hours 48 --end $end
python apps/desktop/connect.py file $cfg --group g1 --hours 48 --end $end --item 1800000000-12
```

将示例 item 替换为清单返回值。file 的 --offset 是字符偏移，按 next_offset 续读，每次最多 3000 字符，最多预览 30000 字符。只接受窗口内唯一同名、已存在、位于授权目录的文件，大小上限 20 MiB。上游根据名称和时间定位文件，仍可能存在窗口外同名文件误配，目录应仅包含允许查看的内容。支持上游已安装解析依赖的 PDF、DOCX、PPTX、XLSX、TXT、CSV、MD 及部分图片文件的尺寸。普通图片消息仅列出记录，不做 OCR。输出仅用于本地核对，文本过滤不能保证清除所有个人信息。

## Windows 登录补查和定时只读对账

先按本地授权服务说明配置两个 stdio 服务并手动跑通 audit。仅使用本机本人控制的配置与程序。以普通用户在仓库根目录执行以下命令，默认 Plan 仅显示计划。Install 才注册或更新本人专用的 WechatMemory-ReadOnlyAudit 任务。

```powershell
$cfg = Join-Path $HOME 'wechat-memory-local.json'
$job = '.\apps\desktop\schedule.ps1'
& $job -Config $cfg
& $job -Action Install -Config $cfg
& $job -Action Status -Config $cfg
# 如需停用，执行 & $job -Action Remove
```

登录 45 秒后及每 15 分钟触发一次。北京时间 07:00 至 23:00 各刻钟执行，23:00 时段截止 23:15 前，其他时间启动后直接退出。仅登录期间运行，不唤醒电脑。成功群在同一刻钟跳过，失败群保留重试起点。首次回看 72 小时，以后重叠至少一小时。长时间离线每轮最多前进六天，catching_up 表示仍需补查。本地服务对账单段超出 100 页会按秒拆分时间段。只读覆盖范围不能用作写入游标。

配置旁的 .audit.sqlite 保存摘要键、时间、状态和候选统计，Status 按配置顺序列出结果。更改配置文件内容会重新开始 72 小时回看。计划任务退出 0 表示成功或跳过，2 表示部分失败，1 表示失败。不会创建滴答任务或上传统计，不移除原计划任务。

## 本地对账状态页

```powershell
& $job -Action Dashboard -Config $cfg
```

生成并打开配置旁的 .audit.html，重新执行刷新。页面不联网，显示配置中的群代号、最近尝试时间、核对截止时间及候选与待复核统计。请使用不含私人信息的代号。不会打开消息服务或访问滴答。

仅实时对账和预览使用时间分段，搜索、资源清单及离线快照保留原分页限制。每群一次对账最多请求 500 页、保留 30000 条候选，仍受客户端超时限制。同一秒超出单段容量、超时或分段失败时整群报错，不写入部分进度。

## 本地通知复核页

从仓库根目录运行。示例快照含一条同主题任务，应显示 1 条疑似重复。第二条命令需要已授权的两个本机 stdio 服务。

```powershell
python apps/desktop/review.py apps/desktop/example.json --allow demo --html "$HOME/review-example.html"
python apps/desktop/connect.py plan "$HOME/wechat-memory-local.json" --hours 48 --html "$HOME/review-local.html"
```

plan 不指定 --html 时在终端输出 JSON 明细。HTML 含过滤后的通知标题、群代号、时间与匹配原因，保存在本人受保护的本地目录，选用新文件名，不要提交到仓库。离线示例按快照截止时刻判断日期。实时模式查询指定项目未完成及近 365 天已完成任务，任一群读取失败时不生成不完整报告。

相同来源在单次报告内去重。多个来源的同主题消息仍保留，便于核对跨群转发。标题归一化、来源指纹均不作为正式任务身份。取消、改期、多任务匹配等保留人工复核。只读建议不会创建、修改、完成或删除滴答任务，也不会推进同步游标。

## Windows 图形工作台

推荐完整解压后直接双击 WeChatMemory.pyw。使用带 Tcl/Tk、pythonw.exe 和 .pyw 文件关联的 Windows Python 3.12+。无需运行 Install.cmd。选择本人维护的本地 JSON 配置，或点击运行演示。下方终端显示内置命令的输出和最近五条调度状态，不提供任意 Shell 命令。手动查询结果只显示在窗口，后台只记录计数、时间和状态到配置旁的 .events.jsonl，超过 128 KB 轮换一份。

已安装版从当前用户 LocalAppData 下 WeChatMemory 目录的 WeChatMemory.pyw 启动。旧计划任务仍可能指向 python.exe，请用新版工作台的启用静默调度按钮确认更新同名任务。旧校序、其他脚本及第三方服务另行打开的窗口不受此设置控制。关闭工作台不影响已注册的静默任务。Install.cmd 和 Rollback.cmd 仍为一次性命令行维护工具。

## Windows 用户安装包

在 GitHub Actions 的 Offline checks 成功记录中下载 WeChatMemory-Windows，完整解压到本地。需要 Python 3.12 或更高版本，并且命令 python 可用。双击 Install.cmd，工具将核对文件清单并用合成数据试运行，安装到当前用户的 LocalAppData。无需管理员权限。清单用于发现文件损坏，不提供发布者签名。只使用可信构建。

```powershell
$entry = Join-Path $env:LOCALAPPDATA 'WeChatMemory\memory.py'
python -X utf8 $entry demo
python -X utf8 $entry connect preview "$HOME/wechat-memory-local.json"
```

新版本运行 Install.cmd，回退使用 Rollback.cmd。已迁移的后台任务在下轮启动时读取 current.json。升级后重新打开工作台。更早版本不具备新版功能，退回这些版本期间远程轮询会暂停。

### 查看群名与同步记录

在托管工作台点击「同步群名」并确认，仅将已授权群的代号和显示名写入私有云端。群改名或授权范围变化后再次操作。手机登录同一管理页即可看到。群 ID、未授权会话、聊天内容不进入名称表。已授权的消息查询仍按原有权限单独处理。先应用 0007_group_names.sql，再更新桌面端和云端。

同步记录按日期展示各群读取状态、候选和待复核数量。候选可能重复或已完成，不能当成新增的滴答任务。旧记录没有这些统计。操作记录默认收起自动报到，选择「全部记录」查看完整的最近一批事件。时间按浏览器时区显示。

### 从 Windows 一键登录云端

已迁移的默认工作台点击「一键登录云端」，通过当前 Windows 用户已保存的管理员和设备授权打开默认浏览器。设备绑定本身没有管理员权限。缺少管理员凭据或使用其他配置时仍可手动登录。仅在可信的个人电脑上使用，能操作此 Windows 账户的人也能从工作台登录。

一次性登录码有效 60 秒。页面兑换后清除地址片段，登录保留在该浏览器配置文件中 30 天。退出会撤销该浏览器会话，后台设备同步继续运行。管理员令牌变更后需要重新登录，吊销设备也会使该设备的一键登录会话失效。无痕窗口关闭、清除站点数据或切换浏览器配置文件可能需要重新登录。

云端先按序应用 migrations（包括 0006_console_auth.sql），再部署 Worker。登录表仅保存摘要、类型、关联设备 ID 和过期时间。不得打包、提交或通过聊天发送本地凭据和登录链接。

### 已配对 Windows 设备的升级

- 在同一 Windows 用户下原位升级。安装器只切换程序版本。主配置及旁边的 .cloud.json、.audit.sqlite、用户目录中的 .wechat-memory 和 .wechat-cli 不进安装包。DPAPI 凭据不能保证跨用户、换机或系统重装后继续使用。
- 已有自动同步和独立云端轮询两个任务的用户，首次从固定路径迁移时，在已安装版本的 payload 目录运行 .\migrate_jobs.ps1 -WhatIf 核对，再运行 .\migrate_jobs.ps1。脚本沿用现有任务、登录身份、触发器和用户授权。以后的升级不需重复迁移。新装不会自动开通查询或正式写入。
- 工作台退出后，已登录且保持唤醒的设备每 15 分钟检查一次，按北京时间 07:00 至 23:15 前执行。远程查询独立运行。睡眠、注销、关机期间无法实时读取，恢复后同步按上次成功位置继续，远程请求可能过期。
- 云端更新先应用 apps/cloud/migrations/0005_query_policy.sql，再发布 Worker。该迁移可重复执行，保留已有设备策略。远程查询页可按设备关闭或开启三项工具，本地授权仍限制可查范围。

## 首次配置与检查连接

在工作台选择「新建配置」，浏览选择已安装的本机 MCP 服务程序或解释器。若服务由脚本启动，程序栏选择解释器，参数栏第一行填脚本绝对路径，后续参数每行一个。不要填写密码或令牌。群代号和已授权的精确群 ID 每行一对，如 g1=demo@chatroom。滴答程序和项目 ID 可一起留空，此时仅使用消息预览与搜索。保存到个人目录的新文件，不覆盖已有配置，默认文件名会在下次启动时自动加载。

「检查连接」会启动配置中的程序并握手，检查工具列表后关闭进程，不请求聊天记录或任务。握手不代表实际账号、群权限或文件读取已验证。第三方程序自身的启动行为由其实现决定。应用没有捆绑外部服务，也不会自动注册计划任务。

## 选择群聊与消息时间线

新建配置时先指定已授权的本机读取服务，点击「选择群聊」。确认后调用 wechat_list_sessions，按群名查找，按 Ctrl 多选并添加。单次最多列出 100 个匹配会话，重复群自动跳过。上游会话结果可能附带末条消息，选择器仅取群名与 ID。保存配置后才会用于查询。未提供会话列表的服务仍可手填群 ID。

工作台选择群代号后点击「最近消息」，查看最近 72 小时内最新 30 条，上游返回的普通消息不经过任务规则筛选。点击「更早消息」在相同时间范围向前翻页，单页按时间正序。终端仅展示时间、发送人、类型、过滤后的文本及引用摘要。正文最多 600 字符、引用最多 200 字符。图片等非文本消息可能只有占位符。固定时间范围不能消除延迟入库导致的偏移变化。仅本机显示，未写入滴答。

## 消息阅读窗口

工作台点击「消息阅读」。从已授权群中选择一个，选择 24 小时至 365 天的时间窗口及消息类型，留空关键词浏览，填写关键词调用上游群内搜索。浏览每页 30 条，搜索最多显示 30 条命中，受上游扫描上限影响。双击消息读取前后各 10 条上下文，仍按当前时间范围裁剪。选择文件消息后点「文件预览」按段读取，需预先设置授权目录，长时间段可能超过资源检索上限。普通图片显示消息记录，不解码原图。语音按钮请求上游转写最新一页语音，依赖本机上游语音模型。不将任何结果传入滴答或云端。

同一阅读窗口按需启动一个 stdio 服务进程，复用至关闭窗口或服务出错。首次读取会运行配置指定的本地程序。只使用本人信任的配置。服务未提供搜索、上下文等工具时，对应操作会报错。

## 群内查询和跨群检索

工作台「查群成员」按所选群查询，关键词可留空，按显示名过滤，每页 50 人。群成员资料不可用时单独提示。「群消息统计」汇总当前群近 24 小时的总量、类型和上游估算的活跃发送人。上游按分片选取活跃发送人，排名可能不完整。「跨群搜索」按关键词查询配置中的所有授权群，按时间从新到旧显示，每群最多取 30 条匹配记录，每页显示 30 条。部分群失败时返回失败群代号和退出码 2，全部失败为 1。下一页沿用同一时间范围，重新请求服务，消息变动可能影响排序。以上操作不会写入滴答或上传结果。

```powershell
python apps/desktop/connect.py members $cfg --group g1 --keyword 老师
python apps/desktop/connect.py stats $cfg --group g1 --hours 48
python apps/desktop/connect.py search-groups $cfg --keyword 截止 --hours 72
```

## V3 真实环境接管与新增能力

- **上游服务自动发现与单实例保护**（`apps/desktop/service_manager.py`）：新建配置时点击「自动检测」即可自动填入本机 `Sereneoned/wechat-readonly-mcp` 路径与独立 Python 3.12 运行时；工作台启动自动加单实例锁。
- **持久化去重与滴答直连 HTTP MCP**（`apps/desktop/dedup_store.py`, `apps/desktop/dida_client.py`）：补齐查寝、年级大会/班会、短消息改期、补充说明、合并转发子消息与纯文件识别；支持 `https://mcp.dida365.com` 直连 HTTP MCP 与 stdio MCP 双模式，默认只读预览（`dry_run=True`），取消通知强制人工审核。
- **多媒体与扩展查询**（`apps/desktop/multimedia.py`, `apps/desktop/messages.py`, `apps/desktop/resources.py`）：支持发送人过滤、ZIP 安全目录预览、上游图片解密与离线语音转写入口、可选离线 OCR 钩子。
- **云端远程 MCP 与内置管理控制台**（`apps/cloud/src/remote_mcp.js`, `apps/cloud/src/web_ui.js`）：新增 `/mcp`（JSON-RPC 2.0，与同步游标和正式任务完全隔离）及 `/ui`（响应式深色模式管理控制台）。
- 完整路线图、变更记录、架构说明与六级验收矩阵见 [ROADMAP.md](ROADMAP.md)、[CHANGELOG.md](CHANGELOG.md)、[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 与 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)。

