# Beeper 接入评估（2026-12-20）

仅查阅公开文档，未绑定账号。保留本地只读方案，不启用 Beeper。

- [Beeper 官方发布说明](https://blog.beeper.com/2026/11/03/october-wrap-up/)列出微信扫码和两种连接模式。支持扫码不能证明微信平台授权，暂无可靠封号概率。
- [数据路径说明](https://help.beeper.com/en_US/troubleshooting/beeper-on-device-vs-beeper-cloud-what-goes-to-beeper-servers)指出设备端聊天记录不会经 Beeper 同步至其他设备，不能假定云端 Worker 能读取设备端消息。云模式消息经过 Beeper 服务，与现有正文零上传要求冲突。
- [wechat-link](https://github.com/zaidiqiu/wechat-link/tree/4a08ec4adb4a12a078ab504e95c35913e1ccb7cd) 使用云端 Matrix 设备，关闭发送仍需处理云端消息。未确认腾讯授权、微信历史可见范围和撤销后的数据保留期。以上问题未解决前不接入。

## 本轮恢复机制的验收边界

Windows 交互式登录环境中，独立远程查询与只读对账是两个任务。新安装的对账任务失败后每两分钟重试，最多两次。已有任务需更新注册才生效。工作台显示心跳与本轮候选计数，计数包含回看窗口，不能当作新增待办数。远程查询空闲十轮后间隔为十秒。它不提供微信消息实时推送。

实机验收时用模拟源与模拟任务端，关闭窗口后确认心跳继续，断网恢复后核对分群游标及重复任务数。比较空闲十分钟的进程树 CPU、内存、I/O 和请求数。设备休眠期间无实时保证。
