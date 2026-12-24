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
        lines.append(
            f"""<tr><th scope="row">{escape(name)}</th><td><span class="pill {state}">{label}</span></td>
<td class="mono">{stamp(item.get('attempted'))}</td><td class="mono">{stamp(item.get('through'))}</td>
<td class="mono">{escape(str(item.get('candidates'))) if item.get('candidates') is not None else '—'}</td>
<td class="mono">{escape(str(item.get('review'))) if item.get('review') is not None else '—'}</td></tr>"""
        )
    cards = "".join(
        f'<section class="kpi {state}"><span>{title}</span><b>{sum(r["result"] == state for r in history)}</b></section>'
        for state, title in LABELS.items()
    )
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>微信记忆 · 本地对账</title>
<style>
:root{{color-scheme:light dark;--bg:#eef2f8;--glass:rgba(255,255,255,.72);--border:rgba(255,255,255,.8);--stroke:rgba(15,23,42,.08);--text:#0b1220;--muted:#64748b;--ok:#059669;--ok-s:rgba(5,150,105,.12);--warn:#d97706;--warn-s:rgba(217,119,6,.13);--err:#e11d48;--err-s:rgba(225,29,72,.12);--neu-s:rgba(15,23,42,.06)}}
@media (prefers-color-scheme:dark){{:root{{--bg:#070b14;--glass:rgba(20,28,44,.72);--border:rgba(255,255,255,.11);--stroke:rgba(255,255,255,.08);--text:#f5f7fb;--muted:#8b9bb4;--ok:#30d158;--ok-s:rgba(48,209,88,.15);--warn:#ffd60a;--warn-s:rgba(255,214,10,.15);--err:#ff453a;--err-s:rgba(255,69,58,.16);--neu-s:rgba(255,255,255,.07)}}}}
*{{box-sizing:border-box}}
body{{background:radial-gradient(circle at 12% 10%,rgba(10,132,255,.16),transparent 42%),radial-gradient(circle at 86% 18%,rgba(48,209,88,.14),transparent 40%),var(--bg);color:var(--text);font:14px/1.55 -apple-system,BlinkMacSystemFont,"SF Pro Display","PingFang SC","Microsoft YaHei UI",sans-serif;margin:0;padding:40px 24px 60px;min-height:100vh;-webkit-font-smoothing:antialiased}}
.wrap{{max-width:980px;margin:0 auto}}
h1{{font-size:26px;font-weight:700;letter-spacing:-.025em;margin:0}}
p{{color:var(--muted);margin:6px 0 0}}
header{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin:24px 0}}
section,main{{background:var(--glass);backdrop-filter:blur(24px) saturate(180%);-webkit-backdrop-filter:blur(24px) saturate(180%);border-radius:20px;border:1px solid var(--border);box-shadow:0 12px 32px rgba(0,0,0,.08),inset 0 1px 0 rgba(255,255,255,.22)}}
.kpi{{padding:18px 20px;transition:transform .24s cubic-bezier(.22,1,.36,1)}}
.kpi:hover{{transform:translateY(-2px)}}
.kpi span{{font-size:12.5px;color:var(--muted);font-weight:500}}
b{{font-size:32px;font-weight:700;letter-spacing:-.03em;font-variant-numeric:tabular-nums;display:block;margin-top:6px;line-height:1.1}}
main{{overflow:auto}}
table{{width:100%;white-space:nowrap;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}}
th,td{{padding:14px 18px;border-bottom:1px solid var(--stroke)}}
tbody tr:last-child th,tbody tr:last-child td{{border-bottom:none}}
thead th{{font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);background:var(--neu-s)}}
.mono{{font-family:ui-monospace,"SF Mono","Cascadia Code",Consolas,monospace;font-size:12.5px}}
.pill{{display:inline-flex;align-items:center;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:600}}
.ok{{background:var(--ok-s);color:var(--ok)}}.catching_up{{background:var(--warn-s);color:var(--warn)}}.failed{{background:var(--err-s);color:var(--err)}}.never{{background:var(--neu-s);color:var(--muted)}}
.foot{{margin-top:16px;font-size:12.5px}}
</style><body><div class="wrap"><h1>微信记忆 · 本地对账</h1>
<p>北京时间 {stamp(now)} 生成 · 只读快照</p><header>{cards}</header>
<main><table><thead><tr><th>群代号</th><th>状态</th><th>最近尝试</th><th>核对至</th><th>候选</th><th>待复核</th></tr></thead>
<tbody>{''.join(lines)}</tbody></table></main>
<p class="foot">各群显示最近一轮结果。时间窗口可能重叠，候选数量不代表新增滴答任务。重新运行命令可更新快照。</p></div></body></html>"""
