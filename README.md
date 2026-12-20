<div align="center">

# 微信记忆 · WeChat Memory

**本机优先、微信严格只读的个人微信通知对账、历史检索与远程控制平台**

<p>
  <a href="https://github.com/07xh/wechat-memory/actions/workflows/check.yml">
    <img src="https://github.com/07xh/wechat-memory/actions/workflows/check.yml/badge.svg" alt="Offline checks" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/Node.js-24-339933?logo=nodedotjs&logoColor=white" alt="Node.js 24" />
  <img src="https://img.shields.io/badge/Cloudflare-Workers%20%2B%20D1-F38020?logo=cloudflare&logoColor=white" alt="Cloudflare Workers + D1" />
</p>

<p>
  <a href="#项目简介">项目简介</a> ·
  <a href="#核心特性">核心特性</a> ·
  <a href="#技术架构与目录结构">技术架构</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#日常使用与工作流">日常使用</a> ·
  <a href="#隐私与安全边界">安全边界</a> ·
  <a href="#相关文档">相关文档</a>
</p>

</div>

---

## 项目简介

**WeChat Memory（微信记忆）** 是一个采用 Monorepo 结构的独立个人工具，将 **Windows 本地桌面业务（`apps/desktop`）** 与 **Cloudflare Workers 控制面（`apps/cloud`）** 清晰解耦。

系统坚持**本机优先、微信严格只读、原始数据不出本机、滴答清单为唯一正式任务端**原则。当前为开发版，云端连接、远程查询与正式写入均默认关闭，用户可按需逐步启用只读预览、离线对账、定时补查、图形工作台和私有云端控制能力。

> **说明**：`upstream.lock` 仅记录上游接口参考版本，本仓库不捆绑也不自动启动外部微信读取服务；`apps/cloud` 迁入自 [`07xh/wechat-cloud`](https://github.com/07xh/wechat-cloud/tree/b4df561d2217e56d8d14771ef5cc93b0b2ca9b05)，未包含生产部署绑定，切勿对已有 D1 数据库重放历史迁移。

---

## 本地诊断与多媒体

- 用 `python memory.py connect resources local.json --group g1` 列出授权群最近 24 小时的资源。选择返回的 `item`，将命令中的 `resources` 换成 `ocr`、`zip-list` 或 `transcribe`，追加 `--item 时间戳-本地编号`。图片与 ZIP 需要在 `attachmentRoot` 下有可读的本地文件。语音需要上游提供 `wechat_get_voice`。
- 本地 OCR 优先使用 RapidOCR，也支持 PATH 中的 Tesseract。中文需要 chi_sim 语言包。按需预览不会自动上传或创建任务。对账可使用上游已附带的 `ocr_text`、`voice_text` 或 `file_text`，识别出的媒体通知进入复核。
- 安装版后台轮询更新 `poll.json`，计划任务更新配置旁的 `.events.jsonl`。本地 `performance` 记录采样区间、CPU 毫秒和单核占比。Windows 还记录工作集、峰值和进程累计 I/O 字节，I/O 含管道等操作。统计只覆盖当前 Python 进程，未汇总上游服务、微信或浏览器。
- 云端更改查询策略后会取消对应设备已停用的待处理查询，并清除尚未取走的相应结果。结果只允许成功取走一次。

## 同步恢复与升级

- 本项目的云端变更统一维护在 `apps/cloud`，独立仓库保留为迁入来源。部署绑定与线上版本单独核对。
- 首次升级请沿用原配置运行一次，以便按旧键迁移进度。此后格式化配置或更改群别名不会重置进度。不同账号共用配置路径时，为各账号分别设置稳定的 `accountId`。预览和正式写入分别记录覆盖范围。
- `sync_policy.py` 负责同步决策。改期、取消、引用和不完整转发进入复核。转发超过 50 条、单条超过 500 字或合并内容超过 20000 字时进入复核。扩展检索最多检查 256 条、每条 4000 字、累计 64000 字，仅提取候选线索，请核对本机原消息。
- 写入中断后，下次补查按消息标记核对滴答。15 分钟内未确认时保留进度，超时仍无法确认则进入本地人工复核，不自动重发。可在 `scheduled.py 配置路径 --status` 查看各群最近尝试状态和复核原因计数。
- 正式写入仍需显式确认。仅在本地保存发送人用于名单匹配，云端同步状态不含发送人。

## 核心特性

### 1. 本地桌面端（`apps/desktop`）

- **上游服务接入与自动发现**：通过 `local_client.py` 与 `service_manager.py` 对接本机已授权的 stdio MCP 服务（协议版本 `2025-03-26`），支持自动发现本机 `Sereneoned/wechat-readonly-mcp` 与独立 Python 3.12 运行时；工作台启动自带单实例锁。
- **只读通知对账与持久化去重**：`audit.py`、`review.py`、`dedup_store.py` 覆盖查寝、年级大会/班会、短消息改期、补充说明、合并转发子消息与纯文件识别；支持离线快照对账、多群缓存增量核对（`snapshot_run.py`）与本地 HTML 复核页（`review.py` / `dashboard.py`）。
- **滴答清单双模式接入**：`dida_client.py` 支持直连 `https://mcp.dida365.com` HTTP MCP 与 stdio MCP 双模式，默认只读预览（`dry_run=True`）；引用、取消及改期消息强制进入人工复核，绝不自动删除已有任务。
- **历史消息阅读与跨群检索**：支持按授权群浏览消息时间线、关键词搜索、上下文回溯（前后各 10 条）、群成员查询、近 24/48 小时消息统计及跨群搜索（`messages.py`、`group_queries.py`、`reader_ui.py`）。
- **多媒体与资源预览**：支持在本人授权目录（`attachmentRoot`）下按段预览 PDF、DOCX、PPTX、XLSX、TXT、CSV、MD、ZIP 目录及图片尺寸，提供上游图片解密、离线语音转写入口与可选离线 OCR 钩子（`resources.py`、`multimedia.py`）。
- **Windows 图形工作台与静默调度**：基于 Tcl/Tk 提供免安装运行（`WeChatMemory.pyw`）与用户级 LocalAppData 安装包（`package_windows.py` / `install.py`），内置配置向导、连接检测、会话选择器、定时只读补查（`schedule.ps1` / `scheduled.py`）和一键登录云端。

### 2. 云端控制面（`apps/cloud`）

- **设备配对与策略下发**：基于 Cloudflare Workers + D1 管理设备配对、状态上报（`sync_preview` / `audit_summary`）、群显示名同步与设备级工具权限策略。
- **远程 MCP 端点（`/mcp`）**：提供 JSON-RPC 2.0 远程查询入口（`src/remote_mcp.js`），与本地同步游标和正式滴答任务完全隔离；按设备粒度开关 `group_stats`、`search_messages`、`recent_messages`。
- **内置管理控制台（`/ui`）**：响应式深色模式管理页（`src/web_ui.js`），支持查看各群按日同步统计、操作记录与从 Windows 工作台通过 60 秒一次性登录码一键登录。

---

## 技术架构与目录结构

```mermaid
flowchart TD
    A["本机授权微信 4.x 数据源"] --> B["上游只读 MCP (wechat-readonly-mcp)"]
    B --> C["统一本地访问层 (local_client / service_manager)"]
    C --> D["自动同步与去重 (scheduled / rules / audit / dedup_store)"]
    C --> E["历史消息与跨群查询 (messages / group_queries)"]
    C --> F["多媒体处理 (resources / multimedia)"]
    D --> G["滴答清单接入 (dida_client: 默认只读对账)"]
    E --> H["本地桌面工作台 (window / setup_ui / reader_ui)"]
    F --> H
    C <--> I["Cloudflare Worker (apps/cloud)"]
    I --> J["远程 MCP (/mcp)"]
    I --> K["内置管理控制台 (/ui)"]
```

```text
wechat-memory/
├── .github/workflows/
│   └── check.yml               # Linux/Windows 桌面测试、云端测试与 Windows 打包 CI
├── apps/
│   ├── desktop/                # Python 3.12+ 桌面客户端、对账引擎、调度脚本与测试
│   │   ├── connect.py          # 本地授权 stdio MCP 命令行入口 (search/preview/audit/plan/resources/file)
│   │   ├── audit.py            # 离线快照对账
│   │   ├── demo.py             # 301 条合成消息双流程演示
│   │   ├── snapshot_run.py     # 多群快照增量核对与 SQLite 缓存
│   │   ├── review.py           # 本地通知复核 HTML 报告生成
│   │   ├── schedule.ps1        # Windows 定时只读对账计划任务管理
│   │   ├── window.py           # Windows 图形工作台主界面
│   │   ├── dida_client.py      # 滴答清单 HTTP/stdio MCP 接入
│   │   ├── dedup_store.py      # 持久化去重存储
│   │   ├── multimedia.py       # 多媒体解密、语音转写与可选 OCR 钩子
│   │   └── package_windows.py  # Windows 用户安装包构建脚本
│   └── cloud/                  # Cloudflare Worker 控制面、D1 迁移与测试
│       ├── migrations/         # 0001_init.sql ~ 0007_group_names.sql
│       ├── src/
│       │   ├── index.js        # Worker 主入口与路由
│       │   ├── control.js      # 设备配对、控制策略与同步状态
│       │   ├── remote_mcp.js   # /mcp JSON-RPC 2.0 远程查询服务
│       │   └── web_ui.js       # /ui 内置管理控制台
│       ├── tests/              # 自动化单元测试与契约测试
│       └── docs/api.md         # 云端 HTTP 接口文档
├── docs/
│   ├── ARCHITECTURE.md         # 总体架构与安全隔离说明
│   └── ACCEPTANCE.md           # 六级验收矩阵
├── CHANGELOG.md                # 版本变更记录
├── ROADMAP.md                  # 迭代路线图
├── upstream.lock               # 上游接口参考版本锁定
└── LICENSE                     # MIT 开源协议
```

---

## 快速开始

### 环境要求

- **Python 3.12+**（图形工作台需包含 Tcl/Tk、`pythonw.exe` 及 `.pyw` 关联）
- **Node.js 24**（用于运行 `apps/cloud` 测试与 Worker 检查）

### 1. 本地离线验证（无需真实微信或生产配置）

在仓库根目录执行：

```bash
# 合成消息通知预览
python apps/desktop/preview.py

# 桌面端全部单元测试
python -m unittest discover -s apps/desktop

# 301 条合成消息双流程演示（不连网、不读真实账号）
python apps/desktop/demo.py

# 单群离线快照对账示例（预期 1 条候选、1 条待核对）
python apps/desktop/audit.py apps/desktop/example.json --allow demo

# 云端 Worker 测试（含跨语言集成测试，需要 Python 环境）
cd apps/cloud
npm test
```

### 2. 多群快照批量对账与汇总（Windows PowerShell）

```powershell
$dir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
Set-Content -LiteralPath (Join-Path $dir.FullName 'groups.json') -Value '{"g1":"demo"}' -Encoding Ascii
Copy-Item apps/desktop/example.json (Join-Path $dir.FullName 'g1.json')

# 首次返回 ok，二次未变更返回 cached（支持 --force 强制重算）
python apps/desktop/snapshot_run.py $dir.FullName
python apps/desktop/snapshot_run.py $dir.FullName

# 生成本地对账统计汇总（不联网）
python apps/desktop/receipt.py $dir.FullName
```

### 3. 连接本机授权 MCP 服务

在仓库**外部**保存本地配置文件（例如 `$HOME/wechat-memory-local.json`），所有程序路径使用绝对路径，群代号仅使用不含敏感信息的本地别名：

```json
{
  "reader": ["C:/LocalServices/reader.exe"],
  "groups": {"g1": "demo@chatroom"},
  "ticktick": ["C:/LocalServices/tasks.exe"],
  "projects": ["example-project"]
}
```

常用命令行操作（Windows PowerShell）：

```powershell
$cfg = Join-Path $HOME 'wechat-memory-local.json'

# 按群关键词检索 / 候选预览 / 只读对账
python apps/desktop/connect.py search $cfg --group g1 --keyword 报告 --hours 48
python apps/desktop/connect.py preview $cfg --hours 24
python apps/desktop/connect.py audit $cfg --hours 24

# 群成员、消息统计与跨群搜索
python apps/desktop/connect.py members $cfg --group g1 --keyword 老师
python apps/desktop/connect.py stats $cfg --group g1 --hours 48
python apps/desktop/connect.py search-groups $cfg --keyword 截止 --hours 72

# 生成本地通知复核 HTML 页
python apps/desktop/review.py apps/desktop/example.json --allow demo --html "$HOME/review-example.html"
python apps/desktop/connect.py plan $cfg --hours 48 --html "$HOME/review-local.html"
```

> 若在配置中设置 `attachmentRoot`（本人授权的专用收件目录绝对路径），可使用 `resources` 与 `file` 子命令按页浏览和分段预览文件（单文件上限 20 MiB，每次最多 3,000 字符，累计最多 30,000 字符）。

---

## 日常使用与工作流

### Windows 图形工作台与安装包

- **直接运行**：从 GitHub Actions 的 `Offline checks` 成功记录下载 `WeChatMemory-Windows` 压缩包，完整解压后双击 `WeChatMemory.pyw` 即可启动工作台，支持「新建配置」「自动检测」「检查连接」「选择群聊」「最近消息」「消息阅读」和「同步群名」等功能。
- **安装到 LocalAppData**：双击 `Install.cmd`（无需管理员权限，自动校验文件清单并用合成数据试运行），回退使用 `Rollback.cmd`。安装后可通过命令行调用：
  ```powershell
  $entry = Join-Path $env:LOCALAPPDATA 'WeChatMemory\memory.py'
  python -X utf8 $entry demo
  python -X utf8 $entry connect preview "$HOME/wechat-memory-local.json"
  ```

### Windows 定时只读补查与状态页

手动跑通 `connect.py audit` 后，可注册本人专用的 `WechatMemory-ReadOnlyAudit` 计划任务（默认 `Plan` 仅预览，不修改系统）：

```powershell
$cfg = Join-Path $HOME 'wechat-memory-local.json'
$job = '.\apps\desktop\schedule.ps1'

& $job -Config $cfg                          # 预览执行计划
& $job -Action Install -Config $cfg          # 注册或更新计划任务
& $job -Action Status -Config $cfg           # 查看各群执行状态
& $job -Action Dashboard -Config $cfg        # 生成并打开本地 .audit.html 状态页
# & $job -Action Remove                      # 如需停用
```

- 触发机制：登录后 45 秒及每 15 分钟检查一次，仅在北京时间 `07:00` 至 `23:15` 前执行；首次回看 72 小时，后续至少重叠 1 小时，长时间离线每轮最多前进 6 天。
- 退出码约定：`0` 全部成功或跳过，`2` 部分群失败，`1` 全部失败或配置错误。

### 桌面端连接开发云端（可选）

状态上报与远程查询默认关闭。如需连接开发版控制面（`https://wechat-cloud-dev.3267597860.workers.dev`），在主配置 `local.json` 同目录新建 `local.json.cloud.json`：

```json
{
  "reportSync": true,
  "remoteQueries": false,
  "allowRemoteContent": false,
  "groups": {"demo": "demo@chatroom"},
  "tools": ["group_stats"]
}
```

- 已迁移默认配置使用当前 Windows 用户的 DPAPI 凭据；其他配置可通过环境变量 `WECHAT_CLOUD_DEVICE_TOKEN` 传入，**切勿将令牌写入仓库**。
- 云端升级请按序先应用 `apps/cloud/migrations/`（包含 `0005_query_policy.sql`、`0006_console_auth.sql`、`0007_group_names.sql`），再部署 Worker。
- 已有旧固定路径计划任务的用户升级时，先运行 `.\migrate_jobs.ps1 -WhatIf` 核对，再执行 `.\migrate_jobs.ps1`。

---

## 隐私与安全边界

1. **微信只读原则**：所有读取均经由受信任的本机只读 MCP 服务，不发送消息、不自动回复、不修改原始微信数据库。
2. **数据留存控制**：要求聊天数据完全留在本机时，请保持 `reportSync` 与 `remoteQueries` 均为 `false`。启用 `group_stats` 仅回传总数和类型分布；`search_messages` 和 `recent_messages` 还需要在本地远程配置中显式设置 `allowRemoteContent` 为 `true`。即使旧工具列表已包含正文查询，升级后也默认拒绝回传片段。开启后，云端会暂存查询参数、消息片段和发送人信息。正式创建滴答任务会发送任务标题、截止时间和去重标记。
3. **任务写入保护**：离线对账、预览键、标题归一化与只读覆盖范围均不能替代正式写入游标；迁移期间保持旧写入端唯一，默认 `dry_run=True`，取消/改期/多任务匹配强制人工复核。
4. **本地凭据安全**：真实配置文件、快照（`local/`）、`.audit.sqlite`、`.events.jsonl`、DPAPI 凭据与一次性登录链接均不得提交、打包或通过聊天转发；切勿运行来源不明的配置文件（`connect.py` 会直接执行配置中指定的本机程序）。
5. **规则溯源说明**：分类、日期、脱敏与标题归一化规则源自 `07xh/Academic-OS` 的 `3cd8b7f` 版本。

---

## 相关文档

- [架构说明](docs/ARCHITECTURE.md)
- [六级验收矩阵](docs/ACCEPTANCE.md)
- [云端 API 文档](apps/cloud/docs/api.md)
- [迭代路线图](ROADMAP.md)
- [变更记录](CHANGELOG.md)

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
