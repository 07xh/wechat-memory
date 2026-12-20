"""Offline only. Accept pre-authorized message pages, never open a live account."""
import json


class WindowFull(ValueError):
    """The provider requires a smaller time range."""


def read_pages(fetch, chat, allowed, start, end, max_pages=100):
    if not isinstance(allowed, (set, frozenset)) or not chat or chat not in allowed:
        raise PermissionError("未授权的群")
    if type(start) is not int or type(end) is not int or not 0 <= start <= end:
        raise ValueError("时间范围无效")
    offset = 0
    seen = {}
    total = None
    for _ in range(max_pages):
        page = fetch(chat, offset, start, end)
        if page["chat_id"] != chat:
            raise PermissionError("群标识不匹配")
        if page.get("offset", offset) != offset or page.get("truncated") is True:
            raise ValueError("页偏移不符或响应被截断")
        rows = page["messages"]
        if not isinstance(rows, list) or len(rows) > 300:
            raise ValueError("分页异常")
        count = page.get("total_matched")
        if count is not None or total is not None:
            if (type(count) is not int or count < offset + len(rows)
                    or (offset and count != total)
                    or page.get("has_more") is not (offset + len(rows) < count)):
                raise ValueError("消息总数变化或分页不完整")
            if count > max_pages * 300:
                raise WindowFull("消息量超过窗口容量")
            total = count
        for row in rows:
            ts, ident = row["timestamp"], row["local_id"]
            if type(ts) is not int or type(ident) is not int or not start <= ts <= end:
                raise ValueError("消息标识或时间异常")
            key = ts, ident
            if key in seen and seen[key] != row:
                raise ValueError("消息身份冲突，停止预览")
            seen[key] = row
        if page.get("has_more") is False or ("has_more" not in page and not rows and not offset):
            if total is not None and len(seen) != total:
                raise ValueError("分页有重叠，无法确认完整性")
            return [seen[k] for k in sorted(seen)]
        if (page.get("has_more") is not True or not rows
                or type(page.get("next_offset")) is not int
                or page["next_offset"] != offset + len(rows)):
            raise ValueError("分页不连续")
        offset += len(rows)
    raise WindowFull("超过预览页数上限")


def search(rows, keyword, limit=20):
    if not keyword.strip() or not 1 <= limit <= 50:
        raise ValueError("关键词或数量无效")
    from rules import redact_message
    return [redact_message(r["text"], 160) for r in rows if keyword in r["text"]][:limit]


def preview(rows):
    from rules import classify
    return [{"time": row["timestamp"], "title": candidate["title"]} for row in rows
            if (candidate := classify(row["text"], row["timestamp"]))]


if __name__ == "__main__":
    demo = {"chat_id": "demo", "messages": [
        {"local_id": 1, "timestamp": 10, "text": "周五提交实验报告"}], "has_more": False}
    rows = read_pages(lambda *_: demo, "demo", {"demo"}, 0, 20)
    print(json.dumps({"查询": search(rows, "报告"), "候选": preview(rows)}, ensure_ascii=False))
