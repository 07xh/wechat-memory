# WeChat Memory 验收矩阵 (ACCEPTANCE)

> 严格区分六级验证状态：**已编写代码** / **已通过单元测试** / **已通过模拟集成测试** / **已通过真实 Windows 环境测试** / **已通过真实业务验收** / **已部署生产**。

## 一、本机环境审查摘要（2026-12-17）

- **操作系统**：Windows 11 (`Microsoft Windows NT 10.0.26300.0`)
- **Python 运行时**：系统默认 Python 3.15.0 + CPython 3.12.15（Tkinter 均正常）；已创建独立隔离环境 `C:\Users\32675\.wechat-memory\venv`（Python 3.12.15，已安装 `pycryptodome`, `zstandard`, `pypdf`, `PyMuPDF`, `python-docx`, `openpyxl`, `python-pptx`, `pillow`, `av`, `psutil`）。
- **上游服务**：`Sereneoned/wechat-readonly-mcp` v1.3.0 (`cebb358dd78c089e8a392f449844f28eafcce363`) 已部署至 `C:\Users\32675\.wechat-memory\upstream\wechat-readonly-mcp`。
- **中文 Windows 实机阻塞与修复**：发现上游 `crypto_engine.py` 的 `_get_weixin_pids()` 在 `Weixin.exe` 未运行时调用 `tasklist` 输出 GBK 中文导致 UTF-8 解码异常（`AttributeError: 'NoneType' object has no attribute 'strip'`）。已在本地上游副本补齐 `errors="replace"` 并验收通过。
- **旧系统保留状态**：`C:\Users\32675\dorm-os\integrations\wechat` 及计划任务 `Xiaoxu WeChat Personal Tasks` 完整保留未改动，保障零风险回退。

## 二、分模块验收状态

| 模块 / 功能 | 最高已达验证级别 | 说明与证据 |
| :--- | :--- | :--- |
| 上游 `wechat-readonly-mcp` 握手与 16 工具发现 | **已通过真实 Windows 环境测试** | 实机解锁 20 个数据库、检测到 207 个本地文件、`voice_db_unlocked=true` |
| 群聊列表 (`discover`) | **已通过真实 Windows 环境测试** | 实机读取 47 个真实群聊 |
| 指定群历史消息、分页、中文单群/跨群搜索 | **已通过真实 Windows 环境测试** | 实机连续分页 30+30 条、单群与跨群中文搜索 0 失败 |
| 引用回复、资源清单、群成员、群统计、重启恢复 | **已通过真实 Windows 环境测试** | 实机 30 天资源 844 项、群成员 198 人、7 天统计 401 条、重启恢复通过 |
| 真实文档与压缩包解析 (`.pdf`/`.docx`/`.xlsx`/`.pptx`/`.txt`/`.csv`/`.zip`) | **已通过真实 Windows 环境测试** | 7 种真实本地微信接收文件全部成功提取正文；`.zip` 安全目录预览实机列出 48 项无路径穿越 |
| 真实 V2/WXGF 图片解密 (`wechat_get_image`) | **已编写代码（本机未完成真实解锁）** | 实机调用接口返回 `count=0`，原因：当前 `Weixin.exe` 未登录且 `v2_image_key_cached=false`；需微信在线时刷新图片密钥后复测 |
| 离线语音转写 (`wechat_get_voice`) 与离线 OCR (`multimedia.py`) | **已编写代码（可选模型未下载）** | `voice_db_unlocked=true`，但按需加载策略下 `SenseVoiceSmall` (~160 MB) 与 `rapidocr-onnxruntime` 尚未安装，优雅降级正常 |
| Windows 打包与隔离 GUI 启动 (`package_windows.py` / `test_install.py`) | **已通过真实 Windows 环境测试** | 已补齐 5 个新增核心模块至打包清单；`python -I` 隔离环境直接从 `payload/` 启动 `window.Console` 通过 |
| 14 类通知分类、合并转发子消息、纯文件通知、持久化去重 (`dedup_store.py`) | **已通过单元测试** | `test_phase2_3.py` 覆盖查寝、年级大会、短消息改期、补充说明、合并转发、文件与 SQLite 补偿队列 |
| 滴答清单业务接线与写入安全 (`dida_client.py` / `connect.py` / `scheduled.py`) | **已通过模拟集成测试** | 已接线 `connect.py sync` 与 `scheduled.py` (`syncMode`)；默认 `audit`，仅在 `syncMode=sync_live` 且 `confirmProductionWrite=true` 双重确认下才允许写入 |
| 远程 MCP 全链路 (`Cloud /mcp` -> 队列 -> Windows `remote_worker.py` -> 结果回传) | **已通过模拟集成测试** | 跨语言 E2E（Node Worker HTTP + Python `remote_worker.py` + stdio MCP）通过，授权群返回最小结果，越权群返回 `group_not_authorized` |
| 统一管理网站 (`GET /ui`) | **已通过模拟集成测试** | Worker 响应 200 HTML、移动端适配与暗色模式通过 |
| 云端生产部署（D1 `0004` 迁移）与滴答生产写入切换 | **未部署生产** | 需用户确认生产凭证、迁移窗口及旧写入端停用时机 |
