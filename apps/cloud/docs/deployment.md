# 微信记忆 Cloudflare 部署

此仓库是 Windows 客户端与云端控制面的唯一维护入口。

- Worker：`wechat-mcp`。
- 正式 URL：`https://wechat.0701000.xyz`。
- D1：继续使用现有 `wechat-cloud-dev` 数据库；名称暂时保留，数据库 ID 不变。
- Cron：每小时一次，不在兼容入口重复注册。
- 原 workers.dev 地址由已有兼容 Worker 转发，存量客户端可继续使用。新版桌面客户端默认使用正式域名。

## 发布

在 `apps/cloud` 目录执行：

```sh
npm ci
npm run check
npm test
npx wrangler@4 deploy --config wrangler.production.json --dry-run
```

检查目标、绑定、路由、定时器与待发布代码，确认后使用已授权账号执行：

```sh
npx wrangler@4 deploy --config wrangler.production.json
```

生产配置匹配当前 Worker 的兼容日期、D1 绑定、域名、Cron 和普通变量（包括现有的 ENVIRONMENT 值）。原有 Worker Secrets 不进入仓库，发布前应确认绑定仍存在：`ADMIN_API_TOKEN`、`MCP_API_TOKEN`、`ATTACHMENTS_PREVIEW_TOKEN`。

发布与数据库迁移分开。生产数据库已有历史表及查询策略、控制台授权、群名数据。不能仅根据迁移文件名判断执行状态。核对实际 schema 和迁移记录，备份已有数据库，只应用确认缺失的新迁移。不创建替代数据库，也不对现有数据库重放初始化脚本。

## 统一 MCP 授权

正式域名的 `/mcp` 使用通用 OAuth：授权码、PKCE S256、动态客户端注册与客户端元数据文档，需本人在服务授权页输入限时配对码。客户端不受品牌限制。

- 原设备与直接 Bearer 凭据继续使用现有授权。OAuth 仅用于原有只读 MCP 路径，不提供管理权限。
- `UNIFIED_OAUTH_KV` 是独立授权存储，D1 与 Cron 维持原配置。
- 新配对默认关闭。按需在 Worker 设置中配置配对校验值 `MCP_PAIR_SHA256`（Secret）和过期 Unix 秒 `MCP_PAIR_UNTIL`（普通变量）。勿将配对码或令牌提交到仓库。
- `src/shared-oauth/entry.mjs` 由 [MCP Hub 公共授权源码](https://github.com/07xh/mcp-hub/tree/main/projects/campus-connect/shared-oauth) 同步。不要独立修改授权逻辑；上游改动须同步并回归测试。

## 历史仓库

`07xh/wechat-cloud` 是早期独立云端项目的历史来源。后续云端变更和部署配置均维护在本仓库 `apps/cloud`，避免旧代码覆盖正式服务。
