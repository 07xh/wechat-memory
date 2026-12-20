"""Opt-in cloud bridge. Never include message data in sync reports."""
import json
import os
from pathlib import Path
import threading
import urllib.error
from uuid import UUID

from remote_worker import ALLOWED_TOOLS, _http_json, poll_once, poll_delay

BASE = "https://wechat.0701000.xyz"
RUNS = BASE + "/v1/devices/me/sync-runs"
TOOLS = ALLOWED_TOOLS


def settings(path):
    path = Path(path)
    side = path.with_suffix(path.suffix + ".cloud.json")
    try:
        if side.is_symlink():
            return {}
        options = json.loads(side.read_text(encoding="utf-8-sig"))
        return options if isinstance(options, dict) else {}
    except (ValueError, OSError):
        return {}


DEFAULT_CFG = Path.home() / "wechat-memory-local.json"


def poll_health(root, now):
    """Read only the local heartbeat. Never render untrusted status text."""
    try:
        data = json.loads((root / "poll.json").read_bytes())
        if not isinstance(data, dict) or type(data.get("ts")) is not int or not 0 <= now - data["ts"] <= 150:
            return "心跳过期"
        return {"idle": "已连接", "completed": "已连接", "starting": "启动中",
                "offline": "断线，正在重试", "version_unavailable": "版本配置暂不可用",
                "missing_token": "缺少配对信息", "unauthorized": "配对失效",
                "paused": "已暂停", "failed": "查询失败", "rejected": "查询被拒绝",
                "stopped": "已停止"}.get(data.get("status"), "状态未知")
    except (OSError, ValueError, TypeError):
        return "暂无有效心跳"


def managed(path):
    root = Path(__file__).resolve().parents[3]
    return (Path(path) == DEFAULT_CFG and not DEFAULT_CFG.is_symlink()
            and (root / "managed-cloud").is_file()
            and root == Path(os.environ.get("LOCALAPPDATA", "")) / "WeChatMemory")


def token(path):
    override = os.environ.get("WECHAT_CLOUD_DEVICE_TOKEN", "").strip()
    if override or not managed(path):
        return override
    import base64
    from dida_client import _unprotect_dpapi_b64
    try:
        key = Path.home() / ".wechat-memory" / "keys" / "device-token.dpapi"
        if key.is_symlink():
            return ""
        return _unprotect_dpapi_b64(base64.b64encode(key.read_bytes()).decode())
    except (OSError, ValueError):
        return ""


class SyncReport:
    def __init__(self, path):
        self.path = path
        self.url = self.key = None
        self.state = None
        self.groups = []

    def begin(self):
        if settings(self.path).get("reportSync") is not True:
            return
        self.key = token(self.path)
        self.state = "missing_token" if not self.key else "unavailable"
        if not self.key:
            return
        try:
            response = _http_json(RUNS, self.key, {"clientVersion": "desktop-dev"}, timeout=4)
            self.url = RUNS + "/" + str(UUID(response["syncRun"]["id"]))
        except Exception:
            # Reporting must never interrupt local scheduling.
            return

    def finish(self, outcome):
        if not self.url:
            return
        body = {"status": "success"}
        if self.groups:
            body["groups"] = self.groups
        if outcome in ("partial", "failed", "error"):
            body = {"status": "failed", "errorCode": "local_" + outcome}
        try:
            try:
                response = _http_json(self.url, self.key, body, timeout=4, method="PATCH")
            except urllib.error.HTTPError as exc:
                if exc.code not in (400, 422) or "groups" not in body:
                    raise
                # Older control planes only accept aggregate status.
                response = _http_json(self.url, self.key, {"status": body["status"]}, timeout=4, method="PATCH")
            if response.get("ok") is True:
                self.state = "reported"
        except Exception:
            return


def scope(path):
    options = settings(path)
    if options.get("remoteQueries") is not True:
        return None
    groups = options.get("groups")
    tools = options.get("tools")
    if not isinstance(groups, dict) or not groups or not isinstance(tools, list) or not tools:
        return None
    if not all(isinstance(tool, str) and tool in TOOLS for tool in tools):
        return None
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if not all(alias and isinstance(chat, str) and chat.endswith("@chatroom")
                   and config["groups"][alias] == chat for alias, chat in groups.items()):
            return None
        return {"groups": groups, "reader": config["reader"], "remoteTools": tools,
                "allowRemoteContent": options.get("allowRemoteContent") is True}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def start_remote(path, notify):
    stop = threading.Event()
    if managed(path):
        notify("远程查询由独立后台任务负责，请通过 Background-Status.cmd 核对状态。")
        return stop
    if settings(path).get("remoteQueries") is not True:
        return stop
    config = scope(path)
    key = token(path)
    if not config or not key:
        notify("远程查询未启动，请检查设备令牌、群授权和工具列表。")
        return stop

    def active():
        return not stop.is_set() and scope(path) == config and key == token(path)

    def consume():
        delay = 5
        last = None
        while active():
            try:
                result = poll_once(BASE, key, config, timeout=8, active=active)
                status = result.get("status", "idle")
            except Exception:
                status = "offline"
            delay = poll_delay(status, delay, 5)
            if status != last and not stop.is_set():
                notify("远程查询：" + status)
                last = status
            if stop.wait(delay):
                return
        if not stop.is_set():
            notify("远程授权或读取配置已变更，轮询已停止。")

    threading.Thread(target=consume, name="remote-queries", daemon=True).start()
    return stop
