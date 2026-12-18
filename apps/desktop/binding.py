import json, time, urllib.request, urllib.error
from pathlib import Path
import cloud_link, remote_worker, dida_client

INSTALL_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CFG = Path.home() / "wechat-memory-local.json"


def cloud_status():
    try:
        key = cloud_link.token(DEFAULT_CFG)
        if not key:
            return "Cloudflare 未取得设备授权"
        req = urllib.request.Request(
            cloud_link.BASE + "/v1/devices/me/query-policy",
            headers={
                "Authorization": "Bearer " + key,
                "User-Agent": "WeChatMemory-RemoteWorker/0.4",
            },
        )
        with urllib.request.build_opener(remote_worker.NoRedirect()).open(
            req, timeout=10
        ) as res:
            data = json.load(res)
        if not data.get("ok") or not data.get("device"):
            raise ValueError
        scope = cloud_link.scope(DEFAULT_CFG) or {}
        count = len(set(data["tools"]) & set(scope.get("remoteTools", [])))
        try:
            rec = json.loads((INSTALL_ROOT / "poll.json").read_bytes())
            online = 0 <= time.time() - rec["ts"] < 135 and rec["status"] in (
                "idle",
                "completed",
                "failed",
                "rejected",
            )
        except Exception:
            online = False
        return (
            "Cloudflare 已绑定 · "
            + str(len(scope.get("groups", {})))
            + " 群 · "
            + str(count)
            + " 项权限 · "
            + ("轮询正常" if online else "轮询待检查")
        )
    except urllib.error.HTTPError as exc:
        return (
            "设备授权失效"
            if exc.code == 401
            else "Cloudflare 连接失败 " + str(exc.code)
        )
    except Exception:
        return "Cloudflare 暂时无法验证"


def dida_status(c):
    if c.get("ticktick"):
        return "滴答 · 本地服务模式"
    try:
        key = dida_client.load_dida_token(c)
        if not key or not c.get("projects"):
            return "滴答未配置"
        client = dida_client.DidaHttpClient(key, timeout=10)
        client.initialize()
        tasks = client.load_tasks(c["projects"], int(time.time()))
        return "滴答已连接 · " + str(len(tasks)) + " 条任务"
    except Exception:
        return "滴答暂时无法验证"
