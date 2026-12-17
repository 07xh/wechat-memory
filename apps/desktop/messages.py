"""Explicit local group selection and bounded chronological message pages."""
from datetime import datetime
import re
import time

from audit import decode
from local_client import ProviderError
from rules import redact_message


def discover(client, query=""):
    if "wechat_list_sessions" not in client.tools:
        raise ProviderError("服务未提供群列表")
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        result = decode(client._rpc("tools/call", {"name":"wechat_list_sessions",
            "arguments":{"limit": 100, "query":query, "groups_only":True, "unread_only":False}}))
    groups = {}
    for row in result["sessions"]:
        key = row.get("chat_id")
        if (row.get("is_group") is True and isinstance(key, str)
                and re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", key)):
            groups[key] = str(row.get("name") or "未命名群")[:100]
    return list(groups.items())[:100]


def timeline(client, chat, start, end, offset):
    if chat not in client.allowed:
        raise PermissionError
    if type(offset) is not int or offset < 0 or not 0 <= start <= end:
        raise ValueError
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        page = decode(client._page(chat, offset, start, end, limit=30))
    if page["chat_id"] != chat or page.get("offset", offset) != offset:
        raise PermissionError
    rows = page["messages"]
    if not isinstance(rows, list) or len(rows) > 30:
        raise ValueError
    out = []
    for row in rows:
        ts = row["timestamp"]
        if type(ts) is not int or not start <= ts <= end:
            raise ValueError
        item = {"时间":datetime.fromtimestamp(ts).strftime("%m-%d %H:%M:%S"),
                "发送人":redact_message(str(row.get("sender") or "未知"), 60),
                "类型":str(row.get("type","unknown"))[:32],
                "内容":redact_message(row["text"], 600)}
        quote = row.get("quoted")
        if quote:
            item["引用"] = redact_message(quote.get("text",""), 200)
        out.append(item)
    more = page.get("has_more", False)
    if type(more) is not bool or (more and (not rows or page.get("next_offset") != offset+len(rows))):
        raise ValueError
    return {"截止时间戳":end, "更早偏移":offset+len(rows) if more else None, "消息":out}
