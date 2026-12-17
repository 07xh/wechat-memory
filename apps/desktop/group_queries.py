"""Read-only queries against explicitly selected group IDs."""
from datetime import datetime
import re
import time

from audit import decode
from local_client import ProviderError
from messages import browse
from rules import redact_message


def _group_call(client, chat, tool, **arguments):
    if chat not in client.allowed or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", chat):
        raise PermissionError
    if tool not in client.tools:
        raise ProviderError("服务未提供查询工具")
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        data = decode(client._rpc("tools/call", {"name":tool, "arguments":dict(chat=chat, **arguments)}))
    if data.get("chat_id") != chat:
        raise PermissionError
    return data


def display(value):
    if not isinstance(value, str) or not value.strip() or value.startswith("wxid_"):
        return "未设置昵称"
    return redact_message(value, 60)


def members(client, chat, keyword="", offset=0):
    if type(offset) is not int or offset < 0:
        raise ValueError
    data = _group_call(client, chat, "wechat_get_group_members")
    rows = data["members"]
    if rows == [] and "member_count" not in data:
        return {"状态":"未取得成员数据","成员":[],"下一页":None}
    if not isinstance(rows, list) or data.get("member_count") != len(rows):
        raise ValueError("群成员数据不完整")
    query = keyword.strip().casefold()
    names = []
    for row in rows:
        name = row.get("display_name") or row.get("nick_name")
        if name == row.get("username"):
            name = row.get("nick_name")
        name = display(name)
        if query in name.casefold():
            names.append({"显示名":name,"群主":row.get("is_owner") is True})
    return {"成员总数":len(rows), "匹配":len(names), "成员":names[offset:offset+50],
            "下一页":offset+50 if len(names)>offset+50 else None}


def stats(client, chat, begin, end):
    if not 0 <= begin <= end:
        raise ValueError
    fmt = "%Y-%m-%d %H:%M:%S"
    data = _group_call(client,chat,"wechat_get_stats",
                       start_time=datetime.fromtimestamp(begin).strftime(fmt),
                       end_time=datetime.fromtimestamp(end).strftime(fmt))
    total, types = data["total_messages"], data["type_breakdown"]
    if (type(total) is not int or not isinstance(types,dict)
            or any(type(n) is not int or n < 0 for n in types.values()) or sum(types.values()) != total):
        raise ValueError("统计不一致")
    senders = []
    for item in data["top_senders"][:12]:
        count = item["count"]
        if type(count) is not int or not 0 <= count <= total:
            raise ValueError
        senders.append({"显示名":display(item["sender"]), "条数":count})
    return {"消息总数":total,"类型分布":types,"活跃发送人参考":senders}


def search_groups(client, groups, begin, end, keyword, offset=0):
    query = keyword.strip()
    if not 1 <= len(query) <= 128 or offset < 0 or not groups:
        raise ValueError
    hits, failed = [], []
    for alias, chat in groups.items():
        try:
            rows, _ = browse(client, chat, begin, end, query=query)
            hits.extend((ts, alias, sender, kind, text[:240]) for ts, _, kind, sender, text in rows)
        except (ProviderError, ValueError, KeyError, OSError, TypeError, AttributeError, OverflowError):
            failed.append(alias)
    hits.sort(key=lambda hit:hit[0], reverse=True)
    result = [{"群":alias,"时间":datetime.fromtimestamp(ts).strftime("%m-%d %H:%M:%S"),
               "发送人":sender,"类型":kind,"内容":text}
              for ts,alias,sender,kind,text in hits[offset:offset+30]]
    return {"返回总数":len(hits), "失败群":failed,"结果":result,
            "下一页":offset+30 if offset+30<len(hits) else None}, (
        1 if len(failed)==len(groups) else 2 if failed else 0)
