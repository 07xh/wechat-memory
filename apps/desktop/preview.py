"""Offline only. Accept pre-authorized message pages, never open a live account."""
import json


class WindowFull(ValueError):
    """The provider requires a smaller time range."""


def validate_page(page, chat, offset, limit, *, allow_empty=False, capacity=None):
    """Check provider metadata before a caller consumes rows or advances."""
    if page["chat_id"] != chat:
        raise PermissionError("群标识不匹配")
    actual = page.get("offset", offset)
    if type(actual) is not int or actual != offset or page.get("truncated") is True:
        raise ValueError("页偏移不符或响应被截断")
    rows = page["messages"]
    if not isinstance(rows, list) or len(rows) > limit:
        raise ValueError("分页异常")
    end = offset + len(rows)
    total = page.get("total_matched")
    more = page.get("has_more")
    if total is not None and (type(total) is not int or total < end or more is not (end < total)):
        raise ValueError("分页总数不一致")
    # Oversized windows must be split before requesting a continuation.
    if capacity is not None and total is not None and total > capacity:
        raise WindowFull("消息量超过窗口容量")
    if allow_empty and not end and "has_more" not in page and page.get("next_offset") is None:
        more = False
    following = page.get("next_offset")
    if type(more) is not bool or (more and (
            not rows or type(following) is not int or following != end)):
        raise ValueError("分页不连续")
    return rows, end if more else None, total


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
        # Offsets count raw rows. Never jump over an empty intermediate page.
        if (isinstance(page, dict) and page.get("chat_id") == chat
                and page.get("offset", offset) == offset and page.get("messages") == []
                and page.get("has_more") is True and not page.get("truncated")):
            page = fetch(chat, offset, start, end)
        rows, following, count = validate_page(
            page, chat, offset, 300, allow_empty=True, capacity=max_pages * 300)
        if offset and count != total:
            raise ValueError("消息总数变化或分页不完整")
        total = count
        for row in rows:
            ts, ident = row["timestamp"], row["local_id"]
            if type(ts) is not int or type(ident) is not int or not start <= ts <= end:
                raise ValueError("消息标识或时间异常")
            key = ts, ident
            if key in seen and seen[key] != row:
                raise ValueError("消息身份冲突，停止预览")
            seen[key] = row
        if following is None:
            if total is not None and len(seen) != total:
                raise ValueError("分页有重叠，无法确认完整性")
            return [seen[k] for k in sorted(seen)]
        offset = following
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
