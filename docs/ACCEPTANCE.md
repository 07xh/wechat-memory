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
| 指定群历史消息与最新消息时间 (`timeline`) | **已通过真实 Windows 环境测试** | 实机返回近 7 天最新 30 条与准确截止时间戳 |
| 消息分页 (`browse` + `next_offset`) | **已通过真实 Windows 环境测试** | 实机验证第 1 页 (30 条) -> 第 2 页 (30 条) 连续翻页 |
| 中文关键词搜索 (`browse` / `lookup` / `search_groups`) | **已通过真实 Windows 环境测试** | 实机单群与跨群中文搜索均返回真实命中，0 失败 |
| 引用回复与资源清单 (`quote` / `resources`) | **已通过真实 Windows 环境测试** | 实机 30 天窗口扫描 844 条媒体资源 |
| 群成员查询与群消息统计 (`members` / `stats`) | **已通过真实 Windows 环境测试** | 实机验证 198 成员与 401 条 7 天统计 |
| 服务重启后的状态恢复 | **已通过真实 Windows 环境测试** | 关闭并重启上游 stdio 进程后重新读取成功 |
| 14 类通知分类、合并转发子消息、纯文件通知 | **已通过单元测试** | `test_phase2_3.py` 覆盖查寝、年级大会、短消息改期、补充说明、合并转发、文件 |
| 持久化去重库与补偿队列 (`dedup_store.py`) | **已通过单元测试** | SQLite 去重、已完成保护、指数退避重试均通过 |
| 滴答清单 HTTP MCP 与写入安全引擎 (`dida_client.py`) | **已通过模拟集成测试** | 覆盖已完成防重、改期更新、取消转人工审核、写入回读确认、默认 `dry_run=True`；**未切换生产写入端** |
| 多媒体工具 (`multimedia.py` / ZIP 预览 / OCR 降级) | **已通过单元测试** | ZIP 路径穿越拦截与可选 OCR 探测通过；真实 V2/WXGF 原图解密依赖上游 `PyAV` 已就绪 |
| 云端 `/mcp` 远程只读接口与查询中继 (`apps/cloud`) | **已通过模拟集成测试** | 22/22 Node 测试通过，覆盖 `initialize` / `tools/list` / `submit` / 设备 `claim` & `complete` |
| 统一管理网站 (`GET /ui`) | **已通过模拟集成测试** | Worker 响应 200 HTML、暗色模式与移动端适配通过 |
| Windows 图形工作台（单实例锁、自动检测、日志搜索） | **已通过单元测试** | 78/78 Python 单元测试通过；独立 EXE 打包尚未构建 |
| 云端生产部署与滴答生产写入切换 | **未部署生产** | 需用户确认生产令牌、D1 迁移窗口及旧写入端停用时机 |
