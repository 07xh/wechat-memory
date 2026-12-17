# ROADMAP — WeChat Memory V3

## Phase 1 (P0): 真实本机环境接管与上游服务集成
- [x] 本机 Windows 环境审查（Python 3.12/3.15、Tkinter、旧计划任务、`.wechat-cli`、上游依赖）
- [x] 独立 Python 3.12 虚拟环境与 `Sereneoned/wechat-readonly-mcp` (v1.3.0 / `cebb358`) 集成
- [x] 服务发现、依赖检查、版本锁定、单实例保护与一键自动检测 (`apps/desktop/service_manager.py`, `setup_ui.py`)
- [x] 真实 Windows 本机微信 4.x 只读验收（20 库解锁、47 群列表、时间线、分页、中文搜索、跨群搜索、资源清单、群成员、群统计、重启恢复）

## Phase 2 (P0): 完整自动同步与历史漏读修复
- [x] 默认调度（07:00-23:00、15 分钟间隔、登录后 45 秒补查、72 小时回看、6 天补追、单群失败隔离）
- [x] 14 类核心通知规则补齐（含查寝通知、年级大会/班会、短消息改期/取消、补充说明、引用回复、合并转发子消息、纯文件提交）
- [x] 持久化 SQLite 去重库与失败补偿队列 (`apps/desktop/dedup_store.py`)
- [ ] 休眠唤醒后桌面常驻自动补查（需桌面常驻托盘进程实机验证）

## Phase 3 (P0): 滴答清单完整接入
- [x] 直连滴答 HTTP MCP (`https://mcp.dida365.com`) 与 stdio MCP 双模式支持 (`apps/desktop/dida_client.py`)
- [x] 历史任务标记匹配、已完成任务防重复创建、改期更新、取消通知人工审核、写入后回读确认、本地操作审计与失败重试
- [ ] 生产写入端切换（**严格默认只读预览**，等待用户明确确认并停用旧写入端后再切换）

## Phase 4 (P1): 完整消息查询与多媒体
- [x] 授权群历史消息、时间/类型/关键词/发送人过滤、跨群检索、上下文展开、引用展示、群成员、统计
- [x] 复用上游文档解析（PDF/DOCX/XLSX/PPTX/TXT/CSV/MD/ZIP）、V2/WXGF 图片解密与离线语音转写入口 (`apps/desktop/multimedia.py`)
- [x] 可选离线 OCR 钩子（RapidOCR / Tesseract，未安装时优雅降级）

## Phase 5 (P1) & Phase 7 (P2): 远程 MCP、云端与管理网站
- [x] 云端 `/mcp` JSON-RPC 2.0 远程只读接口（兼容 ChatGPT / Gemini / Claude / Antigravity）
- [x] 独立远程查询中继队列 (`migrations/0004_remote_queries.sql`)，与同步游标和正式任务完全隔离
- [x] 内置统一管理控制台 (`GET /ui`)，支持设备状态、同步监控、失败统计、配对码、审计日志、移动端适配与深色模式
- [ ] Cloudflare 生产 Worker 部署与 D1 迁移执行（需生产凭证与用户确认）

## Phase 6 (P1): Windows 本地桌面应用
- [x] 单实例锁、静默子进程、内置终端与日志搜索、一键自动检测上游服务
- [ ] 独立 EXE 打包（PyInstaller）与系统托盘常驻增强
