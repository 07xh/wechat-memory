import json, time, urllib.request, urllib.error
from pathlib import Path
import cloud_link, remote_worker, dida_client

INSTALL_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CFG = Path.home() / "wechat-memory-local.json"


MAX_HTTP_BYTES = 262_144


def _read_json_limited(response, limit=MAX_HTTP_BYTES):
    raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("HTTP response too large")
    return json.loads(raw.decode("utf-8"))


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
            data = _read_json_limited(res)
        if not data.get("ok") or not data.get("device"):
            raise ValueError
        scope = cloud_link.scope(DEFAULT_CFG) or {}
        effective = set(data["tools"]) & set(scope.get("remoteTools", []))
        if scope.get("allowRemoteContent") is not True:
            effective.intersection_update({"group_stats"})
        count = len(effective)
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


def open_console(config):
    """Redeem a one-use handoff in the default browser. Never log the URL."""
    import base64
    import re
    import webbrowser

    if not cloud_link.managed(config):
        return webbrowser.open(cloud_link.BASE + "/ui")
    path = Path.home() / ".wechat-memory" / "keys" / "admin-token.dpapi"
    if path.is_symlink() or not path.is_file():
        return webbrowser.open(cloud_link.BASE + "/ui")
    device = cloud_link.token(config)
    admin = dida_client._unprotect_dpapi_b64(
        base64.b64encode(path.read_bytes()).decode()
    )
    if not admin or not device:
        return webbrowser.open(cloud_link.BASE + "/ui")
    request = urllib.request.Request(
        cloud_link.BASE + "/v1/console/ticket",
        data=b"{}",
        headers={
            "Authorization": "Bearer " + admin,
            "X-WM-Device": device,
            "Content-Type": "application/json",
            "User-Agent": "WeChatMemory-RemoteWorker/0.4",
        },
    )
    with urllib.request.build_opener(remote_worker.NoRedirect()).open(
        request, timeout=12
    ) as response:
        ticket = _read_json_limited(response)["ticket"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", ticket):
        raise ValueError("Invalid handoff")
    return webbrowser.open(cloud_link.BASE + "/ui#ticket=" + ticket)
