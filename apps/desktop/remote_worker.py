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
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from connect import start
from group_queries import stats
from local_client import LocalClient, ProviderError
from messages import timeline

MAX_RESULT_BYTES = 7 * 1024
ALLOWED_TOOLS = frozenset({"group_stats", "recent_messages", "search_messages"})
_QID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_cloud_url(url: str) -> str:
    """Validate cloud worker URL: require HTTPS, allowing HTTP only for local loopback tests."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("invalid_cloud_url")
    cleaned = url.strip().rstrip("/")
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise ValueError("invalid_cloud_url")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("invalid_cloud_url")
    if parsed.scheme == "http" and parsed.hostname.lower() not in _LOOPBACK_HOSTS:
        raise ValueError("cloud_url_must_use_https")
    return cleaned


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


def message_page(client, chat, alias, hours, now, cursor, keyword):
    # Keep the provider page intact. Its rows may be chronological within
    # a newest-first page, so advancing offset by returned count loses rows.
    end, offset, skip, expected = now, 0, 0, -1
    if cursor is not None:
        if not isinstance(cursor, str) or not re.fullmatch(
                r"[0-9]{1,12}\.[0-9]{1,10}\.[0-9]{1,2}\.(-1|[0-9]{1,10})", cursor):
            raise ValueError("invalid_cursor")
        end, offset, skip, expected = map(int, cursor.split("."))
        if not now - 86400 <= end <= now or skip >= 30:
            raise ValueError("expired_cursor")
    items = []
    for _ in range(8):
        page = timeline(client, chat, end - hours * 3600, end, offset, keyword=keyword)
        rows, following, total = page["消息"], page["更早偏移"], page["total"]
        if (expected != -1 and expected != total) or (skip and skip >= len(rows)):
            raise ValueError("window_changed")
        expected = total
        for i in range(skip, len(rows)):
            item = rows[i]
            if item is None:
                continue
            items.append(item)
            if len(items) > 15 or len(json.dumps(items, ensure_ascii=False).encode()) > MAX_RESULT_BYTES - 512:
                items.pop()
                if not items:
                    raise ValueError("item_too_large")
                following_cursor = f"{end}.{offset}.{i}.{total}"
                break
        else:
            following_cursor = None if following is None else f"{end}.{following}.0.{total}"
            if following is not None and not items:
                offset, skip = following, 0
                continue
        break
    result = dict(group=alias, count=len(items), items=items, next_cursor=following_cursor,
                  has_more=following_cursor is not None, window_end=end)
    if len(json.dumps(result, ensure_ascii=False).encode()) > MAX_RESULT_BYTES:
        raise ValueError("page_too_large")
    return result


def execute_remote_query(config: dict, query: dict, *, now: int | None = None) -> dict:
    """Execute one bounded read-only query against locally authorized groups only."""
    if not isinstance(config, dict) or not isinstance(query, dict):
        raise ValueError("invalid_query")
    groups = config.get("groups") or {}
    if not isinstance(groups, dict):
        raise ValueError("invalid_groups")
    raw_params = query.get("params")
    if raw_params is None:
        params = {}
    elif isinstance(raw_params, dict):
        params = raw_params
    else:
        raise ValueError("invalid_params")
    alias = str(params.get("group_alias") or "").strip()
    if alias not in groups:
        raise PermissionError("group_not_authorized")
    chat_id = groups[alias]
    tool = str(query.get("tool") or "")
    raw_hours = params.get("hours", 24)
    if raw_hours is None:
        raw_hours = 24
    if isinstance(raw_hours, bool) or not isinstance(raw_hours, (int, float)):
        raise ValueError("invalid_hours")
    if isinstance(raw_hours, float) and (raw_hours != raw_hours or raw_hours in (float("inf"), float("-inf"))):
        raise ValueError("invalid_hours")
    hours = min(168, max(1, int(raw_hours)))
    end = int(time.time()) if now is None else int(now)
    begin = end - hours * 3600
    keyword = str(params.get("keyword") or "").strip()[:128]

    with LocalClient(start(config["reader"]), {chat_id}, 60) as client:
        if tool == "group_stats":
            summary = stats(client, chat_id, begin, end)
            summary.pop("活跃发送人参考", None)
            return _trim_result(summary)
        if tool in ("recent_messages", "search_messages"):
            if tool == "search_messages" and not keyword:
                raise ValueError("keyword_required")
            return message_page(client, chat_id, alias, hours, end, params.get("cursor"),
                                keyword if tool == "search_messages" else None)
        raise ValueError("unsupported_tool")


def poll_delay(status, previous, idle=6):
    """Drain bursts promptly, then back off without extending the idle interval."""
    if status in ("completed", "failed", "rejected"):
        return 0.5
    if status == "offline":
        return min(90, max(6, previous * 2))
    if status == "paused":
        return 15
    return min(idle, previous * 2)


def poll_once(base_url: str, device_token: str, config: dict, *, now: int | None = None, timeout: int = 20, active=lambda: True) -> dict:
    base = validate_cloud_url(base_url)
    claimed = _http_json(f"{base}/v1/devices/me/queries/claim", device_token, {}, timeout=timeout)
    if not isinstance(claimed, dict):
        return {"claimed": False}
    query = claimed.get("query")
    if not query:
        return {"claimed": False}
    if not active():
        return {"claimed": True, "status": "stopped"}
    if not isinstance(query, dict):
        return {"claimed": True, "status": "rejected", "error": "invalid_query"}
    qid = query.get("id")
    if not isinstance(qid, str) or not _QID_RE.fullmatch(qid):
        return {"claimed": True, "status": "rejected", "error": "invalid_query_id"}
    safe_qid = urllib.parse.quote(qid, safe="")
    try:
        allowed_tools = config.get("remoteTools") if isinstance(config, dict) else None
        if (not isinstance(allowed_tools, (list, tuple, set, frozenset))
                or not allowed_tools
                or not all(isinstance(t, str) and t in ALLOWED_TOOLS for t in allowed_tools)):
            raise ValueError("remote_tools_not_configured")
        if query.get("tool") not in allowed_tools:
            raise ValueError("tool_not_authorized")
        if query.get("tool") != "group_stats" and config.get("allowRemoteContent") is not True:
            raise ValueError("remote_content_disabled")
        result = execute_remote_query(config, query, now=now)
        if not active():
            return {"claimed": True, "status": "stopped"}
        comp = _http_json(
            f"{base}/v1/devices/me/queries/{safe_qid}/complete",
            device_token,
            {"ok": True, "result": result},
            timeout=timeout,
        )
        return {"claimed": True, "query_id": qid, "status": "completed" if isinstance(comp, dict) and comp.get("ok") is True and comp.get("status") == "completed" else "rejected"}
    except PermissionError:
        if not active():
            return {"claimed": True, "status": "stopped"}
        _http_json(
            f"{base}/v1/devices/me/queries/{safe_qid}/complete",
            device_token,
            {"ok": False, "errorCode": "group_not_authorized"},
            timeout=timeout,
        )
        return {"claimed": True, "query_id": qid, "status": "failed", "error": "group_not_authorized"}
    except (ValueError, TypeError, ProviderError, OSError, KeyError) as exc:
        code = type(exc).__name__[:64]
        if not active():
            return {"claimed": True, "status": "stopped"}
        _http_json(
            f"{base}/v1/devices/me/queries/{safe_qid}/complete",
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
    try:
        cloud_url = validate_cloud_url(args.cloud_url)
    except ValueError:
        sys.exit("云端地址必须使用 HTTPS（仅本地环回允许 HTTP）")
    token = os.environ.get("WECHAT_CLOUD_DEVICE_TOKEN", "").strip()
    if not token:
        sys.exit("缺少环境变量 WECHAT_CLOUD_DEVICE_TOKEN")
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or not config.get("remoteTools"):
        from cloud_link import scope
        scoped = scope(args.config)
        if not scoped:
            sys.exit("缺少非空 remoteTools 白名单，且未启用 .cloud.json 远程查询授权")
        config = scoped
    if args.once:
        print(json.dumps(poll_once(cloud_url, token, config), ensure_ascii=False))
        return
    idle = delay = max(2, args.interval)
    while True:
        try:
            status = poll_once(cloud_url, token, config).get("status", "idle")
        except (OSError, ValueError):
            status = "offline"
        delay = poll_delay(status, delay, idle)
        time.sleep(delay)


if __name__ == "__main__":
    main()
