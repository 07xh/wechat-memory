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


def timeline(client, chat, start, end, offset, *, keyword=None):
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
    if page.get("truncated") is True:
        raise ValueError("上游消息页被截断")
    total = page.get("total_matched", -1)
    if type(total) is not int or (total != -1 and (
            total < offset + len(rows) or page.get("has_more") is not (total > offset + len(rows)))):
        raise ValueError("分页总数不一致")
    out = []
    for row in rows:
        ts = row["timestamp"]
        if type(ts) is not int or not start <= ts <= end:
            raise ValueError
        if keyword is not None:
            text = row["text"]
            if keyword.casefold() in text.casefold():
                out.append(dict(ts=ts, type=str(row.get("type", ""))[:30],
                                sender=redact_message(str(row.get("sender") or "未知"), 60),
                                text=redact_message(text, 200)))
            else:
                out.append(None)
            continue
        item = {"时间":datetime.fromtimestamp(ts).strftime("%m-%d %H:%M:%S"),
                "发送人":redact_message(str(row.get("sender") or "未知"), 60),
                "类型":str(row.get("type","unknown"))[:32],
                "内容":redact_message(row["text"], 600)}
        quote = row.get("quoted")
        if quote:
            item["引用"] = redact_message(quote.get("text",""), 200)
        out.append(item)
    more = page.get("has_more")
    if type(more) is not bool or (more and (not rows or page.get("next_offset") != offset+len(rows))):
        raise ValueError
    return {"total":total, "截止时间戳":end, "更早偏移":offset+len(rows) if more else None, "消息":out}


TYPES = {"全部":"", "文字":"text", "图片":"image", "语音":"voice", "视频":"video",
         "文件":"file", "链接":"link", "引用":"quote", "合并转发":"forward",
         "表情":"emoji", "位置":"location", "通话":"call", "系统":"system"}


def browse(client, chat, start, end, kind="", query="", offset=0, anchor=None, voice=False, sender=""):
    if not chat or chat not in client.allowed or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", chat):
        raise PermissionError
    if kind not in TYPES.values() or not 0 <= start <= end or offset < 0 or len(query)>128 or len(sender)>80:
        raise ValueError
    fmt = "%Y-%m-%d %H:%M:%S"
    args = dict(chat=chat, start_time=datetime.fromtimestamp(start).strftime(fmt),
                end_time=datetime.fromtimestamp(end).strftime(fmt), msg_type=kind, limit=30)
    if anchor is not None:
        tool = "wechat_get_context"
        args = dict(chat=chat, local_id=anchor[0], before=10, after=10)
    elif query:
        tool = "wechat_search_messages"
        args["keyword"] = query
    else:
        tool = "wechat_get_messages"
        args.update(offset=offset, include_media=False, transcribe_voice=voice and kind=="voice")
    if tool not in client.tools:
        raise ProviderError("当前服务未提供该功能")
    with client.lock:
        client.deadline = time.monotonic()+client.timeout
        data = decode(client._rpc("tools/call", {"name":tool,"arguments":args}))
    following = None
    if tool == "wechat_search_messages":
        rows = data["matches"]
        if any(r.get("chat_id") != chat for r in rows):
            raise PermissionError
    else:
        if data["chat_id"] != chat:
            raise PermissionError
        rows = data["messages"]
        if anchor is not None:
            if data.get("anchor_local_id") != anchor[0] or sum(
                    (r["local_id"], r["timestamp"]) == anchor for r in rows) != 1:
                raise ValueError("引用位置不一致")
        elif data.get("has_more"):
            following = data["next_offset"]
            if not rows or type(following) is not int or following != offset+len(rows):
                raise ValueError
    if not isinstance(rows, list) or len(rows)>30:
        raise ValueError
    items = []
    for row in rows:
        ts, ident = row["timestamp"], row["local_id"]
        if type(ts) is not int or type(ident) is not int:
            raise ValueError
        if not start <= ts <= end:
            if anchor is not None:
                continue
            raise ValueError
        text = row.get("voice_text") if voice and kind=="voice" else None
        text = text or row["text"]
        quoted = (row.get("quoted") or {}).get("text")
        if quoted:
            text += "\n↳ " + quoted
        if row.get("description"):
            text += "\n" + row["description"][:600]
        for part in (row.get("forwarded_messages") or [])[:50]:
            text += "\n" + str(part.get("sender",""))[:60] + " · " + str(part.get("text",""))[:500]
        sender_text = redact_message(str(row.get("sender") or "未知"), 60)
        if sender and sender.strip().casefold() not in sender_text.casefold():
            continue
        items.append((ts, ident, str(row.get("type",""))[:30],
                      sender_text, redact_message(text,2000)))
    return sorted(items,reverse=True), following
