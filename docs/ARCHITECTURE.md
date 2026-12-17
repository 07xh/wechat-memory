# WeChat Memory 架构说明

## 总体架构

单仓多应用架构（`apps/desktop` + `apps/cloud`），坚持**本机优先、微信严格只读、原始数据不出本机、滴答清单为唯一正式任务端**。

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
    I --> J["远程 MCP (/mcp: ChatGPT / Gemini / Claude / Antigravity)"]
    I --> K["统一管理网站 (/ui)"]
```

## 安全与隔离边界

1. **微信只读边界**：所有微信数据访问经由 `Sereneoned/wechat-readonly-mcp` 的只读 SQLite URI 与只读内存/文件接口，绝不发送消息或修改原始库。
2. **远程查询隔离**：云端 `/mcp` 与 `remote_queries` 队列仅在用户授权范围内请求最小化结果，**绝不推进自动同步游标、绝不修改滴答任务、绝不扩大本机授权群列表**。
3. **滴答写入安全**：`dida_client.sync_candidates()` 默认 `dry_run=True`；取消通知强制进入人工审核（绝不自动删除已有任务）；正式写入前必须确认旧系统写入端已停用。
4. **隐私保护**：密钥、令牌与聊天正文禁止写入日志、云端元数据或版本库。
