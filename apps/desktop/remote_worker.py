"""Windows local consumer for Cloud Worker remote MCP read-only queries.

Polls /v1/devices/me/queries/claim, executes strictly bounded read-only queries
against locally authorized groups via LocalClient, and posts minimal redacted
results to /v1/devices/me/queries/{id}/complete. Never advances sync cursors,
never modifies Dida365 tasks, and never widens local group authorization.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

from connect import start
from group_queries import stats
from local_client import LocalClient, ProviderError
from messages import browse, timeline
from resources import resources

MAX_RESULT_BYTES = 7 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _http_json(url: str, token: str, payload: dict | None = None, timeout: int = 20, *, method="POST") -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b"{}"
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "User-Agent": "WeChatMemory-RemoteWorker/0.4",
        },
        method=method,
    )
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as resp:
        raw = resp.read(256 * 1024)
        return json.loads(raw.decode("utf-8"))


def _trim_result(result: dict) -> dict:
    raw = json.dumps(result, ensure_ascii=False).encode("utf-8")
    if len(raw) <= MAX_RESULT_BYTES:
        return result
    if "items" in result and isinstance(result["items"], list):
        items = list(result["items"])
        while items:
            items.pop()
            trimmed = dict(result, items=items, truncated=True)
            if len(json.dumps(trimmed, ensure_ascii=False).encode()) <= MAX_RESULT_BYTES:
                return trimmed
    return {"truncated": True}


def execute_remote_query(config: dict, query: dict, *, now: int | None = None) -> dict:
    """Execute one bounded read-only query against locally authorized groups only."""
    groups = config.get("groups") or {}
    params = query.get("params") or {}
    alias = str(params.get("group_alias") or "").strip()
    if alias not in groups:
        raise PermissionError("group_not_authorized")
    chat_id = groups[alias]
    tool = str(query.get("tool") or "")
    hours = min(168, max(1, int(params.get("hours") or 24)))
    end = int(time.time()) if now is None else int(now)
    begin = end - hours * 3600
    keyword = str(params.get("keyword") or "").strip()[:128]

    with LocalClient(start(config["reader"]), {chat_id}, 60) as client:
        if tool == "group_stats":
            summary = stats(client, chat_id, begin, end)
            summary.pop("活跃发送人参考", None)
            return _trim_result(summary)
        if tool == "recent_messages":
            tl = timeline(client, chat_id, begin, end, 0)
            return _trim_result({"group": alias, "count": len(tl["消息"]), "items": tl["消息"][-15:]})
        if tool == "search_messages":
            if not keyword:
                raise ValueError("keyword_required")
            rows, _ = browse(client, chat_id, begin, end, query=keyword)
            items = [{"ts": ts, "type": kind, "sender": sender, "text": text[:200]} for ts, _, kind, sender, text in rows[:15]]
            return _trim_result({"group": alias, "count": len(rows), "items": items})
        if tool == "list_resources":
            res = resources(client, chat_id, begin, end, "resources", None, None, 0)
            return _trim_result({"group": alias, "total": res["total"], "items": res["items"][:20]})
        raise ValueError("unsupported_tool")


def poll_once(base_url: str, device_token: str, config: dict, *, now: int | None = None, timeout: int = 20, active=lambda: True) -> dict:
    base = base_url.rstrip("/")
    claimed = _http_json(f"{base}/v1/devices/me/queries/claim", device_token, {}, timeout=timeout)
    query = claimed.get("query")
    if not query:
        return {"claimed": False}
    if not active():
        return {"claimed": True, "status": "stopped"}
    qid = query["id"]
    try:
        if "remoteTools" in config and query.get("tool") not in config["remoteTools"]:
            raise ValueError("tool_not_authorized")
        result = execute_remote_query(config, query, now=now)
        if not active():
            return {"claimed": True, "status": "stopped"}
        comp = _http_json(
            f"{base}/v1/devices/me/queries/{qid}/complete",
            device_token,
            {"ok": True, "result": result},
            timeout=timeout,
        )
        return {"claimed": True, "query_id": qid, "status": "completed" if comp.get("ok") is True and comp.get("status") == "completed" else "rejected"}
    except PermissionError:
        if not active():
            return {"claimed": True, "status": "stopped"}
        _http_json(
            f"{base}/v1/devices/me/queries/{qid}/complete",
            device_token,
            {"ok": False, "errorCode": "group_not_authorized"},
            timeout=timeout,
        )
        return {"claimed": True, "query_id": qid, "status": "failed", "error": "group_not_authorized"}
    except (ValueError, ProviderError, OSError, KeyError) as exc:
        code = type(exc).__name__[:64]
        if not active():
            return {"claimed": True, "status": "stopped"}
        _http_json(
            f"{base}/v1/devices/me/queries/{qid}/complete",
            device_token,
            {"ok": False, "errorCode": code},
            timeout=timeout,
        )
        return {"claimed": True, "query_id": qid, "status": "failed", "error": code}


def main():
    parser = argparse.ArgumentParser(description="WeChat Memory remote read-only query consumer")
    parser.add_argument("config", type=Path)
    parser.add_argument("--cloud-url", required=True)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=int, default=5)
    args = parser.parse_args()
    token = os.environ.get("WECHAT_CLOUD_DEVICE_TOKEN", "").strip()
    if not token:
        sys.exit("缺少环境变量 WECHAT_CLOUD_DEVICE_TOKEN")
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    if args.once:
        print(json.dumps(poll_once(args.cloud_url, token, config), ensure_ascii=False))
        return
    while True:
        try:
            poll_once(args.cloud_url, token, config)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            pass
        time.sleep(max(2, args.interval))


if __name__ == "__main__":
    main()
