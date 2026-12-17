"""Non-mutating decisions for the local operator. Never export task IDs."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from html import escape
from task_subject import normalize_task_subject

TZ = timezone(timedelta(hours=8))
LABELS = {"new": "建议新增", "duplicate": "疑似重复", "review": "人工复核"}
ACTIONS = {"correct":"更正通知", "cancel":"取消通知", "reschedule":"改期通知", "review":"资料待核对"}


def build_plan(batches, tasks, end):
    index = defaultdict(set)
    for task in tasks:
        for mode in (True, False):
            key = normalize_task_subject(task["title"], strip_review_prefix=mode)
            if key:
                index[key].add((task["id"], task.get("completed")))
    rows = []
    subjects = Counter()
    seen = set()
    for alias, batch in batches.items():
        for item in batch:
            if item["source"] in seen:
                continue
            seen.add(item["source"])
            subject = normalize_task_subject(item["title"])
            if subject:
                subjects[subject] += 1
            rows.append((alias, item, subject))
    output = []
    cutoff = datetime.fromtimestamp(end, TZ).strftime("%Y-%m-%d %H:%M")
    for alias, item, subject in rows:
        deadline = item["deadline"]
        date = deadline.get("date", "")
        clock = deadline.get("time", "")
        due = (date + " " + clock).strip()
        matched = index.get(subject, set())
        reasons = []
        action = item["action"]
        if action != "create":
            reasons.append(ACTIONS.get(action, "操作待核对"))
        if not subject or len(subject) < 3:
            reasons.append("主题过短")
        if not date:
            reasons.append("截止时间不明确")
        elif date < cutoff[:10] or (clock and due[:16] < cutoff):
            reasons.append("截止时间已过")
        if item["status"] == "review" and not reasons and not matched:
            reasons.append("引用或资料需核对")
        if subject and subjects[subject] > 1:
            reasons.append("本轮有同主题通知")
        if matched:
            if any(done is True for _, done in matched):
                reasons.append("已完成列表有同主题任务")
            if any(done is False for _, done in matched):
                reasons.append("未完成列表有同主题任务")
            if any(done is None for _, done in matched):
                reasons.append("已有同主题任务")
        if action != "create" or len(matched) > 1 or len(subject) < 3:
            decision = "review"
        elif matched or subjects[subject] > 1:
            decision = "duplicate"
        else:
            decision = "review" if reasons else "new"
        output.append(dict(group=alias, title=item["title"], time=item["sent"],
                           decision=decision, due=due, reasons=reasons, matches=len(matched)))
    totals = Counter(r["decision"] for r in output)
    return {"as_of": end, "counts": {k: totals[k] for k in LABELS}, "items": output}


def write_report(plan, path):
    if path.suffix.lower() != ".html":
        raise ValueError("需指定新的 HTML 文件")
    stamp = datetime.fromtimestamp(plan["as_of"], TZ).strftime("%Y-%m-%d %H:%M")
    blocks = []
    for key, label in LABELS.items():
        items = []
        for row in plan["items"]:
            if row["decision"] != key:
                continue
            when = datetime.fromtimestamp(row["time"], TZ).strftime("%m-%d %H:%M")
            reason = " · ".join(row["reasons"]) or "本次任务列表内未找到同主题任务"
            items.append(f"""<article><small>{escape(row['group'])}　{when}</small>
<h3>{escape(row['title'])}</h3><div>截止　{escape(row['due'] or '待确定')}</div>
<p>{escape(reason)}</p></article>""")
        blocks.append(f'<details open><summary>{label}　{len(items)}</summary>{"".join(items)}</details>')
    page = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>微信记忆 · 通知复核</title><style>
body{{font:16px/1.6 system-ui;background:#f4f6f8;color:#172f40;margin:5vh auto;
max-width:790px;padding:0 5vw;overflow-wrap:anywhere}}
h1{{font-size:26px;margin-bottom:0}}small,p{{color:#516575}}summary{{cursor:pointer;font-weight:650;padding:14px 0}}
article{{padding:18px 22px;background:white;border-radius:12px;margin-bottom:10px;border-left:4px solid #177761}}
details:nth-of-type(2) article{{border-color:#b56a0f}}details:nth-of-type(3) article{{border-color:#576dba}}
h3,p{{margin:6px 0}}div{{font-variant-numeric:tabular-nums}}</style>
<body><h1>通知复核</h1><p>北京时间 {stamp} · 只读建议，未写入滴答</p>
{''.join(blocks)}</body></html>"""
    with path.open("x", encoding="utf-8") as stream:
        stream.write(page)


if __name__ == "__main__":
    import argparse
    import json
    import sys
    from audit import offline

    parser = argparse.ArgumentParser(description="单群快照生成本地复核页")
    from pathlib import Path
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--allow", required=True)
    parser.add_argument("--html", required=True, type=Path)
    args = parser.parse_args()
    try:
        with args.snapshot.open("rb") as stream:
            raw = stream.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError
        snapshot = json.loads(raw)
        rows = offline(snapshot, {args.allow})
        plan = build_plan({"本地快照": rows}, snapshot["tasks"], snapshot["end"])
        write_report(plan, args.html)
        print(json.dumps(plan["counts"]))
    except FileExistsError:
        sys.exit("报告已存在，请更换文件名")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        sys.exit("快照、授权范围或报告路径无效")
