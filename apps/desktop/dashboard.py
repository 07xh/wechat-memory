"""Render an offline, script-free summary from the local scheduler database."""
from datetime import datetime
from html import escape
from connect import TZ

LABELS = {"ok": "已对账", "catching_up": "补查中", "failed": "待重试", "never": "未运行"}


def stamp(ts):
    return datetime.fromtimestamp(ts, TZ).strftime("%m-%d %H:%M") if ts is not None else "—"


def render(names, history, now):
    if len(names) != len(history):
        raise ValueError
    lines = []
    for name, item in zip(names, history):
        state = item["result"]
        label = LABELS[state]
        lines.append(f"""<tr><th scope="row">{escape(name)}</th><td class="{state}">{label}</td>
<td>{stamp(item.get('attempted'))}</td><td>{stamp(item.get('through'))}</td>
<td>{item.get('candidates', '—') if item.get('candidates') is not None else '—'}</td>
<td>{item.get('review') if item.get('review') is not None else '—'}</td></tr>""")
    cards = "".join(f"<section>{title}<b>{sum(r['result']==state for r in history)}</b></section>"
                    for state, title in LABELS.items())
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>微信记忆 · 本地对账</title>
<style>
body{{background:#f4f6fa;color:#162938;font:15px/1.55 system-ui;margin:5vw auto;padding:0 5vw;max-width:960px}}
h1{{font-size:26px;margin:0}}p,small{{color:#546475}}header{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin:24px 0}}
section,main{{background:white;border-radius:14px;padding:18px;border:1px solid #dee4ea}}
b{{font-size:30px;display:block}}main{{overflow:auto}}table{{width:100%;white-space:nowrap;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}}
td,th{{padding:14px 10px;border-bottom:1px solid #e8edf0}}thead,.never{{color:#576879}}
.failed{{color:#b22e21}}.ok{{color:#007355}}.catching_up{{color:#995700}}
</style><body><h1>微信记忆 · 本地对账</h1>
<p>北京时间 {stamp(now)} 生成 · 只读快照</p><header>{cards}</header>
<main><table><thead><tr><th>群代号</th><th>状态</th><th>最近尝试</th><th>核对至</th><th>候选</th><th>待复核</th></tr></thead>
<tbody>{''.join(lines)}</tbody></table></main>
<p>各群显示最近一轮结果。时间窗口可能重叠，候选数量不代表新增滴答任务。重新运行命令可更新快照。</p></body></html>"""
