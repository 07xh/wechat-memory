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

## 历史仓库

`07xh/wechat-cloud` 是早期独立云端项目的历史来源。后续云端变更和部署配置均维护在本仓库 `apps/cloud`，避免旧代码覆盖正式服务。
