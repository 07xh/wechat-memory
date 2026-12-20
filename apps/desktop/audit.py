"""Pure local reconciliation. No remote writes or cursor mutation."""
import json
import hashlib
from preview import read_pages
from rules import classify
from task_subject import normalize_task_subject


def decode(result):
    if result.get("isError", False) is not False:
        raise ValueError("上游工具失败")
    blocks = result["content"]
    if len(blocks) != 1 or blocks[0]["type"] != "text":
        raise ValueError("上游返回格式异常")
    raw = blocks[0]["text"]
    if not isinstance(raw, str) or len(raw) > 2_000_000:
        raise ValueError("响应异常或超限")
    page = json.loads(raw)["data"]
    if not isinstance(page, dict):
        raise ValueError("缺少消息页")
    return page


def audit(fetch, chat, allowed, start, end, tasks, *, counts=None):
    """fetch supplies preauthorized, fixed-window MCP tool results."""
    rows = read_pages(lambda *args: decode(fetch(*args)), chat, allowed, start, end)
    if counts is not None:
        # Count only validated, deduplicated rows in fully read subwindows.
        counts["messages"] += len(rows)
        for row in rows:
            kind = row.get("type")
            if kind in ("image", "file", "voice"):
                counts[kind] += 1
            if kind == "voice" and row.get("voice_text"):
                counts["transcribed"] += 1
    index = {}
    for task in tasks:
        key = normalize_task_subject(task["title"], strip_review_prefix=True)
        if key:
            index.setdefault(key, set()).add(task["id"])
    output = []
    for row in rows:
        text = row["text"]
        if not isinstance(text, str) or len(text) > 20000:
            raise ValueError("消息格式或长度异常")
        quote = (row.get("quoted") or {}).get("text", "")
        kind = row.get("type")
        details = row.get("description", "") if kind in ("link", "merged_forward", "forward") else ""
        if kind == "voice" and row.get("voice_text"):
            text = row["voice_text"]
        if kind == "image" and isinstance(row.get("ocr_text"), str):
            text = (text + " " + row["ocr_text"]).strip()
        if kind == "file":
            fname = str(row.get("file_name") or "").strip()
            if isinstance(row.get("file_text"), str):
                text = (text + " " + row["file_text"]).strip()
            if fname and fname not in text:
                text = (text + " " + fname).strip()
        incomplete = False
        forwarded = None
        if kind in ("merged_forward", "forward"):
            children = row.get("forwarded_messages") or []
            incomplete = len(children) > 50
            parts = []
            # Search beyond the display excerpt, with a per-message work cap.
            remaining = 64000
            for i, child in enumerate(children[:256]):
                if remaining <= 0:
                    incomplete = True
                    break
                if isinstance(child, dict):
                    ctext = str(child.get("text") or "").strip()
                    if ctext:
                        incomplete |= len(ctext) > 500
                        excerpt = ctext[:min(remaining, 4000)]
                        remaining -= len(excerpt)
                        if i < 50:
                            parts.append(excerpt[:500])
                        if forwarded is None and incomplete:
                            hit = classify(excerpt, row["timestamp"])
                            if hit:
                                forwarded = hit
            if parts:
                joined = " ".join(parts)
                if joined not in text:
                    text = (text + " " + joined).strip()
        if details and details not in text:
            text += " " + details
        if len(text) > 20000:
            incomplete = True
            text = text[:20000]
        if len(quote) > 20000:
            raise ValueError("消息上下文超限")
        candidate = classify(text, row["timestamp"]) or forwarded
        if quote and (candidate or any(w in text for w in
                ("改到", "改为", "改成", "改期", "取消", "作废", "延期", "推迟", "延后", "顺延",
                 "提前", "更正", "修正", "补充", "补交", "催交", "截止", "查寝", "地点", "时间"))):
            combined = classify(text + " 引用：" + quote, row["timestamp"])
            if combined:
                candidate = combined
        if not candidate and (incomplete or (kind in ("file", "link", "merged_forward", "forward") and text.strip())):
            from rules import redact_message
            candidate = dict(kind="resource", action="review", title=redact_message(text, 120) or "转发内容不完整，请查看原消息",
                             deadline={"precision": "unknown"}, manualReview=True)
        if not candidate:
            continue
        key = normalize_task_subject(candidate["title"])
        matches = index.get(key, set())
        # One primary reason per candidate so totals reconcile with review counts.
        reason = next((label for condition, label in (
            (incomplete, "truncated_forward"),
            (len(matches) > 1, "multiple_matches"),
            (matches, "title_match"),
            (row.get("quoted"), "quoted"),
            (kind in ("file", "link", "merged_forward", "forward", "voice", "image"), "media_or_link"),
            (candidate["action"] != "create", "non_create"),
            (not key, "empty_subject"),
            (candidate.get("manualReview"), "manual_rule"),
        ) if condition), None)
        evidence = json.dumps([chat, row["timestamp"], row["local_id"], text, quote],
                              ensure_ascii=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(evidence.encode()).hexdigest()
        output.append({"source": fingerprint, "sender": str(row.get("sender") or "").strip(), "sent": row["timestamp"], "chat_id": chat, "local_id": row["local_id"]} |
                      {k: candidate[k] for k in ("title", "kind", "action", "deadline")} |
                      {"matches": len(matches), "status": "review" if reason else "preview", "reviewReason": reason})
    return output


def offline(snapshot, allowed):
    pages = iter(snapshot["pages"])

    def fetch(chat, offset, start, end):
        page = next(pages, None)
        if page is None or type(page["offset"]) is not int or page["offset"] != offset:
            raise ValueError("缺页或页序错误")
        return page["result"]

    output = audit(fetch, snapshot["chat"], allowed, snapshot["start"],
                   snapshot["end"], snapshot["tasks"])
    if any(True for _ in pages):
        raise ValueError("存在多余分页")
    return output


if __name__ == "__main__":
    import argparse
    import sys
    parser = argparse.ArgumentParser(description="离线核对本地快照，仅输出统计")
    parser.add_argument("snapshot")
    parser.add_argument("--allow", required=True)
    args = parser.parse_args()
    try:
        with open(args.snapshot, "rb") as stream:
            payload = stream.read(8_000_001)
        if len(payload) > 8_000_000:
            raise ValueError
        rows = offline(json.loads(payload), {args.allow})
        print(json.dumps({"candidates": len(rows),
                          "review": sum(r["status"] == "review" for r in rows)}))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        sys.exit("对账失败，请核对授权、快照格式及分页完整性")
