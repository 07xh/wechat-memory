# 微信记忆 · WeChat Memory

独立单仓，Windows 本地业务与 Cloudflare 控制面分开运行。当前是离线开发版。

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

## 接入顺序

先验证稳定消息身份、引用关联和旧任务去重，再接入只读对账。迁移期间旧系统是唯一任务写入端。历史查询不得推进同步游标。远程查询默认关闭，控制面只处理设备、策略及运行元数据。管理网页、真实滴答同步及远程 MCP 尚未接入。

## 离线对账

```sh
python apps/desktop/audit.py apps/desktop/example.json --allow demo
```

示例应得到 1 条候选、1 条待核对。输入为合成的 MCP 工具结果页和任务列表，格式见 example.json。实际快照仅保存在忽略目录 local/，禁止提交。群授权由调用方单独指定。命令只输出统计，不连接微信或滴答，不写游标。

分类、日期、脱敏和标题归一化来自 07xh/Academic-OS 的 3cd8b7f 版本。相同标题仅提示核对，无法证明是同一任务。引用、取消及改期进入审核。缺少稳定来源身份时禁止自动写入。输入方需保证所有页面来自同一快照。
