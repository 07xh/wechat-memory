export function renderManagementHtml() {
  return String.raw`<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>微信记忆 · 管理控制台</title>
<script>try{const t=localStorage.getItem('wm_theme');document.documentElement.dataset.theme=['dark','light'].includes(t)?t:matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light'}catch{}</script><style>
  :root {
    --bg: #f6f8fb;
    --bg-subtle: #eef2f7;
    --surface: #ffffff;
    --surface-hover: #f8fafc;
    --text: #0f172a;
    --text-secondary: #475569;
    --muted: #64748b;
    --border: #e2e8f0;
    --border-strong: #cbd5e1;
    --accent: #0f766e;
    --accent-hover: #115e59;
    --accent-soft: rgba(15, 118, 110, 0.10);
    --ok: #15803d;
    --ok-soft: rgba(21, 128, 61, 0.12);
    --warn: #b45309;
    --warn-soft: rgba(180, 83, 9, 0.12);
    --err: #dc2626;
    --err-soft: rgba(220, 38, 38, 0.10);
    --info: #1d4ed8;
    --info-soft: rgba(29, 78, 216, 0.10);
    --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
    --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.08);
    --ring: 0 0 0 2px var(--surface), 0 0 0 4px var(--accent);
    --radius-sm: 8px;
    --radius-md: 12px;
    --radius-lg: 16px;
    --sidebar-w: 244px;
    --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei UI", sans-serif;
    --font-mono: ui-monospace, SFMono-Regular, "Cascadia Code", Consolas, monospace;
  }

  [data-theme="dark"] {
    --bg: #0b1120;
    --bg-subtle: #111827;
    --surface: #131c2e;
    --surface-hover: #1a253a;
    --text: #f8fafc;
    --text-secondary: #cbd5e1;
    --muted: #94a3b8;
    --border: #1e293b;
    --border-strong: #334155;
    --accent: #22c55e;
    --accent-hover: #16a34a;
    --accent-soft: rgba(34, 197, 94, 0.14);
    --ok: #4ade80;
    --ok-soft: rgba(74, 222, 128, 0.14);
    --warn: #fbbf24;
    --warn-soft: rgba(251, 191, 36, 0.14);
    --err: #f87171;
    --err-soft: rgba(248, 113, 113, 0.14);
    --info: #60a5fa;
    --info-soft: rgba(96, 165, 250, 0.14);
    --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.35);
    --shadow-md: 0 12px 32px rgba(0, 0, 0, 0.45);
  }

  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    font-family: var(--font-sans);
    font-size: 14px;
    line-height: 1.5;
    background: var(--bg);
    color: var(--text);
    -webkit-font-smoothing: antialiased;
  }

  button, input, select {
    font: inherit;
    color: inherit;
  }

  :focus-visible {
    outline: none;
    box-shadow: var(--ring);
  }

  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      transition-duration: 0.01ms !important;
    }
  }

  /* App Shell Layout */
  .shell {
    display: grid;
    grid-template-columns: var(--sidebar-w) minmax(0, 1fr);
    min-height: 100vh;
  }

  .sidebar {
    position: sticky;
    top: 0;
    height: 100vh;
    background: var(--surface);
    border-right: 1px solid var(--border);
    padding: 20px 14px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 4px 8px;
  }

  .brand-mark {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: var(--accent-soft);
    color: var(--accent);
    display: grid;
    place-items: center;
    flex-shrink: 0;
    border: 1px solid color-mix(in srgb, var(--accent) 28%, transparent);
  }

  .brand-title {
    font-size: 15px;
    font-weight: 700;
    letter-spacing: -0.01em;
    line-height: 1.2;
  }

  .brand-sub {
    font-size: 11px;
    color: var(--muted);
    margin-top: 2px;
  }

  .nav {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .nav-btn {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    padding: 9px 12px;
    border: 1px solid transparent;
    border-radius: var(--radius-sm);
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    text-align: left;
    font-weight: 500;
    transition: background 160ms ease, color 160ms ease, border-color 160ms ease;
  }

  .nav-btn:hover {
    background: var(--surface-hover);
    color: var(--text);
  }

  .nav-btn.active {
    background: var(--accent-soft);
    color: var(--accent);
    border-color: color-mix(in srgb, var(--accent) 24%, transparent);
    font-weight: 600;
  }

  .nav-count {
    margin-left: auto;
    font-size: 11px;
    font-variant-numeric: tabular-nums;
    padding: 1px 7px;
    border-radius: 999px;
    background: var(--bg-subtle);
    color: var(--muted);
  }

  .nav-btn.active .nav-count {
    background: color-mix(in srgb, var(--accent) 20%, transparent);
    color: var(--accent);
  }

  .sidebar-foot {
    margin-top: auto;
    padding: 12px;
    border-radius: var(--radius-md);
    background: var(--bg-subtle);
    border: 1px solid var(--border);
    font-size: 12px;
    color: var(--muted);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .status-line {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--text-secondary);
    font-weight: 500;
  }

  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--muted);
    flex-shrink: 0;
  }

  .dot.live {
    background: var(--ok);
    box-shadow: 0 0 0 3px var(--ok-soft);
  }

  .dot.err {
    background: var(--err);
    box-shadow: 0 0 0 3px var(--err-soft);
  }

  /* Main Area */
  .main-wrap {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .topbar {
    position: sticky;
    top: 0;
    z-index: 20;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 28px;
    background: color-mix(in srgb, var(--surface) 88%, transparent);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
  }

  .topbar-left {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
  }

  .page-title {
    margin: 0;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }

  .page-sub {
    font-size: 12px;
    color: var(--muted);
  }

  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }

  .token-box {
    position: relative;
    display: flex;
    align-items: center;
  }

  .input, .select {
    height: 36px;
    padding: 0 12px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border-strong);
    background: var(--bg);
    color: var(--text);
    font-size: 13px;
    transition: border-color 150ms ease, background 150ms ease;
  }

  .input:hover, .select:hover {
    border-color: var(--muted);
  }

  .input:focus, .select:focus {
    border-color: var(--accent);
  }

  .token-input {
    width: 240px;
    padding-right: 34px;
  }

  .icon-btn-inline {
    position: absolute;
    right: 4px;
    width: 28px;
    height: 28px;
    border: none;
    background: transparent;
    color: var(--muted);
    border-radius: 6px;
    cursor: pointer;
    display: grid;
    place-items: center;
  }

  .icon-btn-inline:hover {
    color: var(--text);
    background: var(--surface-hover);
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 36px;
    padding: 0 14px;
    border-radius: var(--radius-sm);
    border: 1px solid transparent;
    background: var(--accent);
    color: #052e16;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    transition: background 150ms ease, border-color 150ms ease, transform 120ms ease, opacity 150ms ease;
  }

  [data-theme="light"] .btn {
    color: #ffffff;
  }

  .btn:hover:not(:disabled) {
    background: var(--accent-hover);
  }

  .btn:active:not(:disabled) {
    transform: translateY(1px);
  }

  .btn:disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }

  .btn-secondary {
    background: var(--surface);
    color: var(--text);
    border-color: var(--border-strong);
  }

  .btn-secondary:hover:not(:disabled) {
    background: var(--surface-hover);
    border-color: var(--muted);
  }

  .btn-danger {
    background: var(--err-soft);
    color: var(--err);
    border-color: color-mix(in srgb, var(--err) 30%, transparent);
  }

  .btn-danger:hover:not(:disabled) {
    background: var(--err);
    color: #ffffff;
  }

  .btn-sm {
    height: 30px;
    padding: 0 10px;
    font-size: 12px;
  }

  .btn-icon {
    width: 36px;
    padding: 0;
  }

  /* Content */
  .content {
    max-width: 1200px;
    width: 100%;
    margin: 0 auto;
    padding: 24px 28px 48px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .view {
    display: none;
    flex-direction: column;
    gap: 20px;
  }

  .view.active {
    display: flex;
  }

  /* Gate Banner when disconnected */
  .banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 16px 20px;
    border-radius: var(--radius-md);
    background: var(--surface);
    border: 1px solid var(--border-strong);
    box-shadow: var(--shadow-sm);
  }

  .banner-body {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .banner-icon {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: var(--info-soft);
    color: var(--info);
    display: grid;
    place-items: center;
    flex-shrink: 0;
  }

  /* KPI Strip */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
  }

  .kpi-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    padding: 16px 18px;
    box-shadow: var(--shadow-sm);
    display: flex;
    flex-direction: column;
    gap: 8px;
    transition: border-color 160ms ease;
  }

  .kpi-card:hover {
    border-color: var(--border-strong);
  }

  .kpi-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: var(--muted);
    font-size: 12px;
    font-weight: 500;
  }

  .kpi-val {
    font-size: 28px;
    font-weight: 700;
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
    line-height: 1.1;
  }

  .kpi-foot {
    font-size: 12px;
    color: var(--muted);
  }

  /* Panels / Cards */
  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-sm);
    overflow: hidden;
  }

  .card-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 14px 18px;
    border-bottom: 1px solid var(--border);
  }

  .card-title-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .card-title {
    margin: 0;
    font-size: 14px;
    font-weight: 600;
  }

  .card-body {
    padding: 16px 18px;
  }

  .card-body.flush {
    padding: 0;
  }

  .two-col {
    display: grid;
    grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
    gap: 16px;
  }

  /* Tables */
  .table-wrap {
    width: 100%;
    overflow-x: auto;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  th {
    text-align: left;
    padding: 10px 16px;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    background: var(--bg-subtle);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }

  td {
    padding: 11px 16px;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
  }

  tbody tr:last-child td {
    border-bottom: none;
  }

  tbody tr {
    transition: background 140ms ease;
  }

  tbody tr:hover {
    background: var(--surface-hover);
  }

  .mono {
    font-family: var(--font-mono);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }

  .code-pill {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 6px;
    background: var(--bg-subtle);
    border: 1px solid var(--border);
    font-family: var(--font-mono);
    font-size: 12px;
    color: var(--text-secondary);
  }

  .badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
  }

  .badge-ok { background: var(--ok-soft); color: var(--ok); }
  .badge-err { background: var(--err-soft); color: var(--err); }
  .badge-warn { background: var(--warn-soft); color: var(--warn); }
  .badge-info { background: var(--info-soft); color: var(--info); }
  .badge-muted { background: var(--bg-subtle); color: var(--muted); }

  .muted { color: var(--muted); }
  .empty {
    padding: 36px 16px;
    text-align: center;
    color: var(--muted);
    font-size: 13px;
  }

  /* Pair Code Box */
  .pair-box {
    display: none;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    padding: 12px 16px;
    margin: 14px 18px 0;
    border-radius: var(--radius-sm);
    background: var(--accent-soft);
    border: 1px solid color-mix(in srgb, var(--accent) 32%, transparent);
  }

  .pair-box.show {
    display: flex;
  }

  /* Filter Pills */
  .pills {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .pill {
    height: 28px;
    padding: 0 10px;
    border-radius: 999px;
    border: 1px solid var(--border-strong);
    background: transparent;
    color: var(--text-secondary);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
    transition: all 140ms ease;
  }

  .pill:hover {
    border-color: var(--muted);
    color: var(--text);
  }

  .pill.active {
    background: var(--accent-soft);
    border-color: color-mix(in srgb, var(--accent) 40%, transparent);
    color: var(--accent);
    font-weight: 600;
  }

  /* Remote Query Form */
  .form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px;
    align-items: end;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .field label {
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
  }

  .result-panel {
    margin-top: 16px;
    padding: 16px;
    border-radius: var(--radius-sm);
    background: var(--bg-subtle);
    border: 1px solid var(--border);
  }

  .stat-bars {
    display: grid;
    gap: 10px;
    margin-top: 12px;
  }

  .stat-row {
    display: grid;
    grid-template-columns: 96px minmax(0, 1fr) 48px;
    align-items: center;
    gap: 10px;
    font-size: 12px;
  }

  .bar-track {
    height: 8px;
    border-radius: 999px;
    background: var(--border);
    overflow: hidden;
  }

  .bar-fill {
    height: 100%;
    border-radius: 999px;
    background: var(--accent);
    transition: width 300ms ease;
  }

  pre.json-out {
    margin: 12px 0 0;
    padding: 12px;
    border-radius: var(--radius-sm);
    background: var(--bg);
    border: 1px solid var(--border);
    font-family: var(--font-mono);
    font-size: 12px;
    overflow-x: auto;
    max-height: 320px;
    color: var(--text-secondary);
  }

  /* Toast & Modal */
  .toast-wrap {
    position: fixed;
    right: 20px;
    bottom: 20px;
    z-index: 60;
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-width: 360px;
  }

  .toast {
    padding: 11px 14px;
    border-radius: var(--radius-sm);
    background: var(--surface);
    border: 1px solid var(--border-strong);
    box-shadow: var(--shadow-md);
    font-size: 13px;
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .toast.ok { border-left: 3px solid var(--ok); }
  .toast.err { border-left: 3px solid var(--err); }
  .toast.info { border-left: 3px solid var(--info); }

  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 50;
    background: rgba(2, 6, 23, 0.65);
    display: none;
    place-items: center;
    padding: 16px;
  }

  .modal-backdrop.open {
    display: grid;
  }

  .modal {
    width: 100%;
    max-width: 420px;
    background: var(--surface);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-md);
    padding: 20px;
    box-shadow: var(--shadow-md);
  }

  .modal h3 {
    margin: 0 0 8px;
    font-size: 16px;
  }

  .modal p {
    margin: 0 0 18px;
    color: var(--text-secondary);
    font-size: 13px;
  }

  .modal-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }

  /* Mobile Nav */
  .mobile-nav {
    display: none;
    overflow-x: auto;
    gap: 6px;
    padding: 10px 16px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
  }

  @media (max-width: 980px) {
    .shell { grid-template-columns: 1fr; }
    .sidebar { display: none; }
    .mobile-nav { display: flex; }
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .two-col { grid-template-columns: 1fr; }
    .topbar { padding: 12px 16px; }
    .content { padding: 16px 16px 40px; }
  }

  @media (max-width: 560px) {
    .kpi-grid { grid-template-columns: 1fr; }
    .token-input { width: 100%; min-width: 180px; }
    .toolbar { width: 100%; }
  }
:root{color-scheme:light} :root[data-theme=dark]{color-scheme:dark} #wm-policy{display:flex;align-items:center;flex-wrap:wrap;gap:16px;padding:16px;margin:0 0 20px;border:1px solid var(--border);border-radius:12px;min-width:0} #wm-policy label{color:var(--text);display:flex;gap:6px;align-items:center}#wm-policy small{color:var(--text-secondary)} select option{background:var(--surface);color:var(--text)}</style>
</head>
<body>
<div class="shell">
  <aside class="sidebar" aria-label="主导航">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
      </div>
      <div>
        <div class="brand-title">微信记忆</div>
        <div class="brand-sub">Cloud Control Plane</div>
      </div>
    </div>

    <nav class="nav" role="tablist">
      <button class="nav-btn active" data-view="overview" onclick="switchView('overview')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/></svg>
        <span>总览面板</span>
      </button>
      <button class="nav-btn" data-view="devices" onclick="switchView('devices')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
        <span>设备与配对</span>
        <span class="nav-count" id="nav-devices-count">0</span>
      </button>
      <button class="nav-btn" data-view="remote" onclick="switchView('remote')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
        <span>远程查询</span>
      </button>
      <button class="nav-btn" data-view="runs" onclick="switchView('runs')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
        <span>同步监控</span>
        <span class="nav-count" id="nav-runs-count">0</span>
      </button>
      <button class="nav-btn" data-view="audit" onclick="switchView('audit')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
        <span>审计日志</span>
        <span class="nav-count" id="nav-audit-count">0</span>
      </button>
    </nav>

    <div class="sidebar-foot">
      <div class="status-line">
        <span class="dot" id="conn-dot"></span>
        <span id="conn-label">未连接会话</span>
      </div>
      <div id="last-sync-time">上次刷新：-</div>
      <div>本机优先只读 · 云端仅存设备元数据、状态记录与显式远程查询</div>
    </div>
  </aside>

  <div class="main-wrap">
    <header class="topbar">
      <div class="topbar-left">
        <div>
          <h1 class="page-title">微信记忆 · 管理控制台</h1>
          <div class="page-sub" id="view-subtitle">实时查看已绑定设备、同步状态与只读远程查询</div>
        </div>
      </div>
      <div class="toolbar">
        <span id="session-note" class="muted" hidden>记住登录 30 天</span><div class="token-box">
          <input id="token" class="input token-input" type="password" placeholder="管理员令牌（手动登录）" aria-label="管理员令牌" autocomplete="off">
          <button class="icon-btn-inline" type="button" onclick="toggleTokenMask()" aria-label="显示或隐藏令牌" title="显示/隐藏令牌">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
          </button>
        </div>
        <button class="btn" id="connect-btn" type="button" onclick="connect()">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
          <span>登录</span>
        </button>
        <button class="btn btn-secondary btn-sm" id="auto-btn" type="button" onclick="toggleAutoRefresh()" title="每 15 秒自动刷新">自动刷新：关</button>
        <button class="btn btn-secondary btn-icon" type="button" onclick="logoutSession()" aria-label="退出当前会话" title="退出此浏览器登录">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
        </button>
        <button class="btn btn-secondary btn-icon" type="button" onclick="toggleTheme()" aria-label="切换深浅色主题" title="切换深浅色">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
        </button>
      </div>
    </header>

    <div class="mobile-nav" aria-label="移动端导航">
      <button class="pill active" data-view="overview" onclick="switchView('overview')">总览</button>
      <button class="pill" data-view="devices" onclick="switchView('devices')">设备与配对</button>
      <button class="pill" data-view="remote" onclick="switchView('remote')">远程查询</button>
      <button class="pill" data-view="runs" onclick="switchView('runs')">同步监控</button>
      <button class="pill" data-view="audit" onclick="switchView('audit')">审计日志</button>
    </div>

    <main class="content">
      <div class="banner" id="auth-banner">
        <div class="banner-body">
          <div class="banner-icon" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
          </div>
          <div>
            <strong>从本机工作台一键登录，或输入管理员令牌</strong>
            <div class="muted" style="font-size:12px">此浏览器将记住登录 30 天。共用电脑请在使用后退出。</div>
          </div>
        </div>
        <button class="btn btn-secondary btn-sm" type="button" onclick="document.getElementById('token').focus()">输入令牌</button>
      </div>

      <!-- VIEW: OVERVIEW -->
      <section class="view active" id="view-overview">
        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-head"><span>活跃设备</span><span class="badge badge-ok" id="kpi-online-pill">在线 -</span></div>
            <div class="kpi-val" id="kpi-devices">-</div>
            <div class="kpi-foot" id="kpi-devices-sub">等待加载设备列表</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-head"><span>近期同步</span><span class="badge badge-info">状态上报</span></div>
            <div class="kpi-val" id="kpi-runs">-</div>
            <div class="kpi-foot" id="kpi-runs-sub">成功率 -</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-head"><span>异常 / 需重试</span><span class="badge badge-err" id="kpi-failed-pill">监控中</span></div>
            <div class="kpi-val" id="kpi-failed">-</div>
            <div class="kpi-foot" id="kpi-failed-sub">最近 20 条记录</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-head"><span>审计事件</span><span class="badge badge-muted">只读留痕</span></div>
            <div class="kpi-val" id="kpi-audit">-</div>
            <div class="kpi-foot" id="kpi-audit-sub">最近操作记录</div>
          </div>
        </div>

        <div class="two-col">
          <div class="card">
            <div class="card-head">
              <div class="card-title-wrap"><h2 class="card-title">已登记设备</h2></div>
              <div style="display:flex;gap:8px">
                <button class="btn btn-secondary btn-sm" type="button" onclick="createPairCode()">生成配对码</button>
                <button class="btn btn-secondary btn-sm" type="button" onclick="switchView('devices')">管理全部</button>
              </div>
            </div>
            <div class="pair-box" id="pair-box-overview">
              <div>
                <div style="font-size:12px;font-weight:600;color:var(--accent)">一次性配对码（10 分钟有效）</div>
                <div class="mono" id="pair-code-overview" style="margin-top:2px;word-break:break-all"></div>
              </div>
              <button class="btn btn-sm" type="button" onclick="copyLastPairCode()">复制配对码</button>
            </div>
            <div class="card-body flush">
              <div class="table-wrap">
                <table>
                  <thead><tr><th>设备</th><th>最近心跳</th><th>状态</th></tr></thead>
                  <tbody id="overview-devices-body"><tr><td colspan="3" class="empty">连接后显示设备状态</td></tr></tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div class="card-title-wrap"><h2 class="card-title">最近同步记录</h2></div>
              <button class="btn btn-secondary btn-sm" type="button" onclick="switchView('runs')">查看全部</button>
            </div>
            <div class="card-body flush">
              <div class="table-wrap">
                <table>
                  <thead><tr><th>时间</th><th>设备</th><th>状态</th></tr></thead>
                  <tbody id="overview-runs-body"><tr><td colspan="3" class="empty">连接后显示同步记录</td></tr></tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- VIEW: DEVICES -->
      <section class="view" id="view-devices">
        <div class="card">
          <div class="card-head">
            <div class="card-title-wrap"><h2 class="card-title">设备列表与配对管理</h2></div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button class="btn btn-sm" type="button" onclick="createPairCode()">生成一次性配对码</button>
            </div>
          </div>
          <div class="pair-box" id="pair-box-devices">
            <div>
              <div style="font-size:12px;font-weight:600;color:var(--accent)">一次性配对码（10 分钟有效，仅展示一次）</div>
              <div class="mono" id="pair-code-devices" style="margin-top:2px;word-break:break-all"></div>
            </div>
            <button class="btn btn-sm" type="button" onclick="copyLastPairCode()">复制配对码</button>
          </div>
          <div class="card-body flush">
            <div class="table-wrap">
              <table>
                <thead><tr><th>设备名称</th><th>设备 ID</th><th>创建时间</th><th>最近心跳</th><th>状态</th><th>操作</th></tr></thead>
                <tbody id="devices-body"><tr><td colspan="6" class="empty">暂无数据</td></tr></tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <!-- VIEW: REMOTE QUERY -->
      <section class="view" id="view-remote">
        <div class="card">
          <div class="card-head">
            <div class="card-title-wrap"><h2 class="card-title">实时远程只读查询</h2></div>
            <span class="badge badge-info">经由 /mcp 下发至在线工作台</span>
          </div>
          <div class="card-body">
            <fieldset disabled id="wm-policy"><legend>目标设备的云端查询权限</legend><label><input type="checkbox" value="group_stats">群统计</label><label><input type="checkbox" value="recent_messages">最近消息</label><label><input type="checkbox" value="search_messages">关键词搜索</label><button class="btn btn-secondary" type="button" onclick="savePolicy()">保存权限</button><small>查询结果会传至云端。附件保持关闭。</small></fieldset><form class="form-grid" onsubmit="runRemoteQuery(event)">
              <div class="field">
                <label for="rq-device">目标设备</label>
                <select id="rq-device" class="select"></select>
              </div>
              <div class="field">
                <label for="rq-tool">只读工具</label>
                <select id="rq-tool" class="select" onchange="toggleKeywordField()">
                  <option value="group_stats">group_stats（群统计）</option>
                  <option value="recent_messages">recent_messages（最近消息）</option>
                  <option value="search_messages">search_messages（关键词搜索）</option>
                </select>
              </div>
              <div class="field">
                <label for="rq-group">群代号（如 g1）</label>
                <select id="rq-group" class="select"><option>g1</option><option>g2</option><option>g3</option><option>g4</option><option>g5</option></select>
              </div>
              <div class="field">
                <label for="rq-hours">时间范围（小时）</label>
                <input id="rq-hours" class="input" type="number" min="1" max="168" value="24">
              </div>
              <div class="field" id="rq-kw-wrap" style="display:none">
                <label for="rq-keyword">搜索关键词</label>
                <input id="rq-keyword" class="input" placeholder="输入关键词">
              </div>
              <div class="field">
                <button class="btn" id="rq-submit" type="submit">执行远程查询</button>
              </div>
            </form>

            <div class="result-panel" id="rq-result" style="display:none">
              <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
                <div style="display:flex;align-items:center;gap:8px">
                  <strong id="rq-res-title">查询结果</strong>
                  <span class="badge badge-info" id="rq-res-badge">pending</span>
                </div>
                <span class="mono muted" id="rq-res-id"></span>
              </div>
              <div id="rq-stats-viz" class="stat-bars"></div>
              <pre class="json-out" id="rq-res-json"></pre>
            </div>
          </div>
        </div>
      </section>

      <!-- VIEW: SYNC RUNS -->
      <section class="view" id="view-runs">
        <div class="card">
          <div class="card-head">
            <div class="card-title-wrap"><h2 class="card-title">同步状态与异常监控</h2></div>
            <div class="pills" id="runs-filter">
              <button class="pill active" type="button" onclick="setRunFilter('all', this)">全部</button>
              <button class="pill" type="button" onclick="setRunFilter('success', this)">成功</button>
              <button class="pill" type="button" onclick="setRunFilter('failed', this)">失败</button>
              <button class="pill" type="button" onclick="setRunFilter('running', this)">运行中</button>
            </div>
          </div>
          <div class="card-body flush">
            <div class="table-wrap">
              <table>
                <thead><tr><th>开始时间</th><th>设备</th><th>耗时</th><th>状态</th><th>客户端版本</th><th>错误码</th></tr></thead>
                <tbody id="runs-body"><tr><td colspan="6" class="empty">暂无同步记录</td></tr></tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <!-- VIEW: AUDIT -->
      <section class="view" id="view-audit">
        <div class="card">
          <div class="card-head">
            <div class="card-title-wrap"><h2 class="card-title">操作审计日志</h2></div>
            <input id="audit-search" class="input" placeholder="筛选动作、来源或目标 ID..." oninput="renderAudit()" style="width:240px;height:32px">
          </div>
          <div class="card-body flush">
            <div class="table-wrap">
              <table>
                <thead><tr><th>时间</th><th>来源</th><th>动作</th><th>目标 ID</th></tr></thead>
                <tbody id="audit-body"><tr><td colspan="4" class="empty">暂无审计记录</td></tr></tbody>
              </table>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>
</div>

<div class="modal-backdrop" id="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
  <div class="modal">
    <h3 id="modal-title">确认吊销设备</h3>
    <p id="modal-desc"></p>
    <div class="modal-actions">
      <button class="btn btn-secondary btn-sm" type="button" onclick="closeModal()">取消</button>
      <button class="btn btn-danger btn-sm" id="modal-confirm-btn" type="button">确认吊销</button>
    </div>
  </div>
</div>

<div class="toast-wrap" id="toast-wrap" aria-live="polite"></div>

<script>
const root = document.documentElement;
let savedTheme;try{savedTheme=localStorage.getItem('wm_theme')}catch{}
if (savedTheme === 'light' || savedTheme === 'dark') {
  root.dataset.theme = savedTheme;
} else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
  root.dataset.theme = 'dark';
} else {
  root.dataset.theme = 'light';
}

window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change',e=>{if(!savedTheme)root.dataset.theme=e.matches?'dark':'light'});
const state = {
  devices: [],
  runs: [],
  audits: [],
  runFilter: 'all',
  lastPairCode: '',
  autoTimer: null,
  connected: false,
  pendingRevokeId: null,
};

const VIEW_SUBTITLES = {
  overview: '实时查看已绑定设备、同步状态与只读远程查询',
  devices: '管理已配对的 Windows 设备并生成一次性配对码',
  remote: '向在线工作台下发受限只读查询并实时查看结果',
  runs: '追踪各设备只读同步状态上报与错误码',
  audit: '查看控制面设备配对、心跳与远程查询操作留痕',
};

function toggleTheme() {
  const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
  root.dataset.theme = next;
  try{localStorage.setItem('wm_theme',next)}catch{} savedTheme=next;
}

function toggleTokenMask() {
  const el = document.getElementById('token');
  el.type = el.type === 'password' ? 'text' : 'password';
}

async function logoutSession() {
  try {
    await api('/v1/console/logout',{method:'POST',body:'{}'});
    try { localStorage.setItem('wm_logout', String(Date.now())); } catch {}
    location.replace('/ui');
  } catch { toast('未能退出，请检查网络并重试','err'); }
}
window.addEventListener('storage', e=>{if(e.key==='wm_logout')location.replace('/ui')});
window.addEventListener('pageshow', e=>{if(e.persisted)location.reload()});

function switchView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
  document.querySelectorAll('[data-view]').forEach(b => b.classList.toggle('active', b.dataset.view === name));
  document.getElementById('view-subtitle').textContent = VIEW_SUBTITLES[name] || '';
}

function toast(msg, kind = 'info') {
  const wrap = document.getElementById('toast-wrap');
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => { el.remove(); }, 3600);
}

function setConnStatus(ok, label) {
  const dot = document.getElementById('conn-dot');
  dot.className = 'dot ' + (ok ? 'live' : (label.includes('失败') ? 'err' : ''));
  document.getElementById('conn-label').textContent = label;
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function fmtTime(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return esc(iso);
  return d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
}

function fmtRelative(iso) {
  if (!iso) return '从未心跳';
  const diff = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diff < 15) return '刚刚';
  if (diff < 60) return diff + ' 秒前';
  if (diff < 3600) return Math.floor(diff / 60) + ' 分钟前';
  if (diff < 86400) return Math.floor(diff / 3600) + ' 小时前';
  return Math.floor(diff / 86400) + ' 天前';
}

function isOnline(dev) {
  if (!dev || dev.revoked_at || !dev.last_seen_at) return false;
  return (Date.now() - new Date(dev.last_seen_at).getTime()) < 120 * 1000;
}

function fmtDuration(startIso, endIso) {
  if (!startIso || !endIso) return '-';
  const ms = new Date(endIso).getTime() - new Date(startIso).getTime();
  if (Number.isNaN(ms) || ms < 0) return '-';
  if (ms < 1000) return ms + ' ms';
  return (ms / 1000).toFixed(1) + ' s';
}

function deviceLabel(id) {
  const d = state.devices.find(x => x.id === id);
  return d ? d.name : id;
}

async function api(path, opts = {}) {
  const res = await fetch(path, {
    ...opts,
    headers: {
      'X-WM-UI':'1',
      'Content-Type': 'application/json',
      ...(opts.headers || {}),
    },
  });
  const data = await res.json();
  if (res.status===401 && state.connected) location.replace('/ui');
  if (!res.ok) throw new Error(data?.error?.message || ('HTTP ' + res.status));
  return data;
}

function renderDevices() {
  const active = state.devices.filter(d => !d.revoked_at);
  const online = active.filter(isOnline);
  document.getElementById('kpi-devices').textContent = active.length;
  document.getElementById('kpi-online-pill').textContent = '在线 ' + online.length;
  document.getElementById('kpi-devices-sub').textContent = '总登记 ' + state.devices.length + ' 台 · 已吊销 ' + (state.devices.length - active.length) + ' 台';
  document.getElementById('nav-devices-count').textContent = active.length;

  const ovRows = state.devices.slice(0, 6).map(d => {
    const statusBadge = d.revoked_at
      ? '<span class="badge badge-err">已吊销</span>'
      : isOnline(d)
        ? '<span class="badge badge-ok">在线</span>'
        : '<span class="badge badge-warn">离线</span>';
    return '<tr><td><strong>' + esc(d.name) + '</strong><div class="mono muted">' + esc(d.id) + '</div></td><td>' + esc(fmtRelative(d.last_seen_at)) + '<div class="muted" style="font-size:11px">' + esc(fmtTime(d.last_seen_at)) + '</div></td><td>' + statusBadge + '</td></tr>';
  }).join('');
  document.getElementById('overview-devices-body').innerHTML = ovRows || '<tr><td colspan="3" class="empty">暂无已绑定设备</td></tr>';

  const fullRows = state.devices.map(d => {
    const statusBadge = d.revoked_at
      ? '<span class="badge badge-err">已吊销</span>'
      : isOnline(d)
        ? '<span class="badge badge-ok">在线轮询</span>'
        : '<span class="badge badge-warn">已登记</span>';
    const action = d.revoked_at
      ? '<span class="muted">-</span>'
      : '<button class="btn btn-danger btn-sm" type="button" data-revoke="' + esc(d.id) + '">吊销</button>';
    return '<tr><td><strong>' + esc(d.name) + '</strong></td><td><span class="code-pill">' + esc(d.id) + '</span></td><td class="mono">' + esc(fmtTime(d.created_at)) + '</td><td>' + esc(fmtRelative(d.last_seen_at)) + '<div class="mono muted" style="font-size:11px">' + esc(fmtTime(d.last_seen_at)) + '</div></td><td>' + statusBadge + '</td><td>' + action + '</td></tr>';
  }).join('');
  document.getElementById('devices-body').innerHTML = fullRows || '<tr><td colspan="6" class="empty">暂无已绑定设备</td></tr>';

  const sel = document.getElementById('rq-device');
  const prev = sel.value;
  sel.innerHTML = active.map(d => '<option value="' + esc(d.id) + '">' + esc(d.name) + (isOnline(d) ? ' (在线)' : ' (离线)') + '</option>').join('') || '<option value="">无可用设备</option>';
  if (prev && active.some(d => d.id === prev)) sel.value = prev;
  if(sel.value!==loadedDevice)loadPolicy();
}

function statusPill(status) {
  if (status === 'success' || status === 'completed') return '<span class="badge badge-ok">' + esc(status) + '</span>';
  if (status === 'failed') return '<span class="badge badge-err">' + esc(status) + '</span>';
  if (status === 'running' || status === 'claimed') return '<span class="badge badge-info">' + esc(status) + '</span>';
  return '<span class="badge badge-warn">' + esc(status) + '</span>';
}

function setRunFilter(filter, btn) {
  state.runFilter = filter;
  document.querySelectorAll('#runs-filter .pill').forEach(p => p.classList.remove('active'));
  if (btn) btn.classList.add('active');
  renderRuns();
}

function renderRuns() {
  const total = state.runs.length;
  const failed = state.runs.filter(r => r.status === 'failed').length;
  const success = state.runs.filter(r => r.status === 'success').length;
  const rate = total ? Math.round((success / total) * 100) + '%' : '-';
  document.getElementById('kpi-runs').textContent = total;
  document.getElementById('kpi-runs-sub').textContent = '成功率 ' + rate;
  document.getElementById('kpi-failed').textContent = failed;
  document.getElementById('kpi-failed-pill').className = 'badge ' + (failed > 0 ? 'badge-err' : 'badge-ok');
  document.getElementById('kpi-failed-pill').textContent = failed > 0 ? '需关注' : '正常';
  document.getElementById('nav-runs-count').textContent = total;

  const ovRows = state.runs.slice(0, 6).map(r =>
    '<tr><td class="mono">' + esc(fmtTime(r.started_at)) + '</td><td>' + esc(deviceLabel(r.device_id)) + '</td><td>' + statusPill(r.status) + '</td></tr>'
  ).join('');
  document.getElementById('overview-runs-body').innerHTML = ovRows || '<tr><td colspan="3" class="empty">暂无同步记录</td></tr>';

  const list = state.runFilter === 'all' ? state.runs : state.runs.filter(r => r.status === state.runFilter);
  const fullRows = list.slice(0, 50).map(r =>
    '<tr><td class="mono">' + esc(fmtTime(r.started_at)) + '</td><td><strong>' + esc(deviceLabel(r.device_id)) + '</strong><div class="mono muted" style="font-size:11px">' + esc(r.device_id) + '</div></td><td class="mono">' + esc(fmtDuration(r.started_at, r.finished_at)) + '</td><td>' + statusPill(r.status) + '</td><td><span class="code-pill">' + esc(r.client_version || '-') + '</span></td><td class="mono" style="color:var(--err)">' + esc(r.error_code || '-') + '</td></tr>'
  ).join('');
  document.getElementById('runs-body').innerHTML = fullRows || '<tr><td colspan="6" class="empty">当前筛选条件下暂无记录</td></tr>';
}

function renderAudit() {
  document.getElementById('kpi-audit').textContent = state.audits.length;
  document.getElementById('nav-audit-count').textContent = state.audits.length;
  const q = (document.getElementById('audit-search').value || '').trim().toLowerCase();
  const list = q
    ? state.audits.filter(e => (e.action + ' ' + e.actor_type + ' ' + e.target_id).toLowerCase().includes(q))
    : state.audits;
  const rows = list.slice(0, 60).map(e =>
    '<tr><td class="mono">' + esc(fmtTime(e.created_at)) + '</td><td><span class="badge badge-muted">' + esc(e.actor_type) + '</span></td><td><span class="code-pill">' + esc(e.action) + '</span></td><td class="mono">' + esc(e.target_id || '-') + '</td></tr>'
  ).join('');
  document.getElementById('audit-body').innerHTML = rows || '<tr><td colspan="4" class="empty">暂无匹配审计记录</td></tr>';
}

const policyBox=document.getElementById('wm-policy');
const target=document.getElementById('rq-device');
let loadedDevice='';
async function loadPolicy(){
 const id=target.value;
 loadedDevice='';
 policyBox.disabled=true;
 if(!id)return;
 try{
 const data=await api('/v1/admin/query-policy?device='+encodeURIComponent(id));
 if(id!==target.value)return;
 for(const el of policyBox.querySelectorAll('input'))el.checked=data.tools.includes(el.value);
 loadedDevice=id;
 policyBox.disabled=false;
 }catch(e){toast(e.message,'err')}
}
target.addEventListener('change',loadPolicy);
async function savePolicy(){
 const id=target.value;
 if(!id||id!==loadedDevice)return;
 const tools=Array.from(policyBox.querySelectorAll('input:checked'),el=>el.value);
 try{
 await api('/v1/admin/query-policy?device='+encodeURIComponent(id),{method:'POST',body:JSON.stringify({tools})});
 toast('已保存，后续查询按新设置执行','ok');
 await loadPolicy();
 }catch(e){toast(e.message,'err')}
}
document.getElementById('devices-body').addEventListener('click',e=>{
 const id=e.target.dataset.revoke;
 const d=state.devices.find(x=>x.id===id);
 if(d)confirmRevoke(id,d.name);
});
async function connect(silent = false) {
  const inputTok = silent ? '' : document.getElementById('token').value.trim();
  if(!silent) document.getElementById('token').value = '';
  const btn = document.getElementById('connect-btn');
  btn.disabled = true;
  try {
    if(inputTok) await api('/v1/console/login',{method:'POST',headers:{Authorization:'Bearer '+inputTok},body:'{}'});
    const [devs, runs, audits] = await Promise.all([
      api('/v1/admin/devices'),
      api('/v1/admin/sync-runs'),
      api('/v1/admin/audit'),
    ]);
    state.devices = devs.devices || [];
    state.runs = runs.syncRuns || [];
    state.audits = audits.events || [];
    state.connected = true;
    document.querySelector('.token-box').style.display='none';
    document.querySelector('#connect-btn span').textContent='刷新';
    document.getElementById('session-note').hidden=false;
    document.getElementById('auth-banner').style.display = 'none';
    setConnStatus(true, '控制面已连接');
    document.getElementById('last-sync-time').textContent = '上次刷新：' + new Date().toLocaleTimeString('zh-CN', { hour12: false });
    renderDevices();
    renderRuns();
    renderAudit();
    if (!silent) toast('数据已刷新', 'ok');
  } catch (err) {
    setConnStatus(false, silent && !state.connected ? '尚未登录' : '连接失败');
    if (!silent) toast(err.message, 'err');
  } finally {
    btn.disabled = false;
  }
}

function toggleAutoRefresh() {
  const btn = document.getElementById('auto-btn');
  if (state.autoTimer) {
    clearInterval(state.autoTimer);
    state.autoTimer = null;
    btn.textContent = '自动刷新：关';
  } else {
    if (!state.connected) { toast('请先输入管理员令牌', 'err'); return; }
    state.autoTimer = setInterval(() => connect(true), 15000);
    btn.textContent = '自动刷新：15s';
    connect(true);
  }
}

async function createPairCode() {
  try {
    const res = await api('/v1/admin/pairing-codes', {
      method: 'POST',
      body: JSON.stringify({ expiresInMinutes: 10 }),
    });
    state.lastPairCode = res.pairingCode || '';
    ['overview', 'devices'].forEach(k => {
      document.getElementById('pair-code-' + k).textContent = state.lastPairCode;
      document.getElementById('pair-box-' + k).classList.add('show');
    });
    toast('已生成 10 分钟有效的一次性配对码', 'ok');
    connect(true);
  } catch (err) {
    toast(err.message, 'err');
  }
}

async function copyLastPairCode() {
  if (!state.lastPairCode) return;
  try {
    await navigator.clipboard.writeText(state.lastPairCode);
    toast('配对码已复制到剪贴板', 'ok');
  } catch {
    toast('复制失败，请手动选中复制', 'err');
  }
}

function confirmRevoke(id, name) {
  state.pendingRevokeId = id;
  document.getElementById('modal-desc').textContent = '确认吊销设备「' + name + '」（' + id + '）？吊销后该设备的令牌将立即失效，需重新配对。';
  document.getElementById('confirm-modal').classList.add('open');
}

function closeModal() {
  state.pendingRevokeId = null;
  document.getElementById('confirm-modal').classList.remove('open');
}

document.getElementById('modal-confirm-btn').addEventListener('click', async () => {
  const id = state.pendingRevokeId;
  if (!id) return;
  closeModal();
  try {
    await api('/v1/admin/devices/' + encodeURIComponent(id) + '/revoke', { method: 'POST', body: '{}' });
    toast('设备已吊销', 'ok');
    connect(true);
  } catch (err) {
    toast(err.message, 'err');
  }
});

function toggleKeywordField() {
  const tool = document.getElementById('rq-tool').value;
  document.getElementById('rq-kw-wrap').style.display = tool === 'search_messages' ? 'flex' : 'none';
}

async function runRemoteQuery(ev) {
  ev.preventDefault();
  const device_id = document.getElementById('rq-device').value;
  const tool = document.getElementById('rq-tool').value;
  const group_alias = document.getElementById('rq-group').value.trim();
  const hours = Number(document.getElementById('rq-hours').value) || 24;
  const keyword = document.getElementById('rq-keyword').value.trim();
  if (!device_id) { toast('请先连接并选择可用设备', 'err'); return; }

  const btn = document.getElementById('rq-submit');
  btn.disabled = true;
  const panel = document.getElementById('rq-result');
  const badge = document.getElementById('rq-res-badge');
  const viz = document.getElementById('rq-stats-viz');
  const jsonEl = document.getElementById('rq-res-json');
  panel.style.display = 'block';
  viz.innerHTML = '';
  badge.className = 'badge badge-info';
  badge.textContent = 'submitting';
  jsonEl.textContent = '正在提交远程查询...';

  try {
    const args = { device_id, tool, group_alias, hours };
    if (tool === 'search_messages') args.keyword = keyword;
    const sub = await api('/v1/admin/console-query', {
      method: 'POST',
      body: JSON.stringify({ jsonrpc: '2.0', id: Date.now(), method: 'tools/call', params: { name: 'memory_submit_query', arguments: args } }),
    });
    const subData = sub?.result?.structuredContent || JSON.parse(sub?.result?.content?.[0]?.text || '{}');
    const qid = subData.query_id || subData.id; if(!qid)throw new Error(sub.error?.message||subData.error||"无法提交查询，请检查功能权限");
    document.getElementById('rq-res-id').textContent = qid || '';
    badge.textContent = subData.status || 'pending';
    jsonEl.textContent = '等待本地工作台认领并执行...';

    for (let i = 0; i < 15; i++) {
      await new Promise(r => setTimeout(r, 2000));
      const poll = await api('/v1/admin/console-query', {
        method: 'POST',
        body: JSON.stringify({ jsonrpc: '2.0', id: Date.now(), method: 'tools/call', params: { name: 'memory_get_query_result', arguments: { query_id: qid } } }),
      });
      const data = poll?.result?.structuredContent || JSON.parse(poll?.result?.content?.[0]?.text || '{}');
      badge.textContent = data.status || 'pending';
      if (['completed', 'failed', 'expired', 'cancelled'].includes(data.status)) {
        badge.className = 'badge ' + (data.status === 'completed' ? 'badge-ok' : 'badge-err');
        jsonEl.textContent = JSON.stringify(data.result ?? data, null, 2);
        if (data.status === 'completed' && tool === 'group_stats' && data.result && data.result['类型分布']) {
          const dist = data.result['类型分布'];
          const total = Math.max(1, Number(data.result['消息总数']) || 1);
          viz.innerHTML = Object.entries(dist).map(([k, v]) =>
            '<div class="stat-row"><span class="mono">' + esc(k) + '</span><div class="bar-track"><div class="bar-fill" style="width:' + Math.min(100, Math.round((Number(v) / total) * 100)) + '%"></div></div><span class="mono" style="text-align:right">' + esc(v) + '</span></div>'
          ).join('');
        }
        toast(data.status === 'completed' ? '远程查询已完成' : ('查询结束：' + (data.error_code || data.status)), data.status === 'completed' ? 'ok' : 'err');
        connect(true);
        return;
      }
    }
    badge.className = 'badge badge-warn';
    badge.textContent = 'timeout';
    jsonEl.textContent = '轮询超时：请确认本地工作台处于打开状态且已授权对应群与工具。';
  } catch (err) {
    badge.className = 'badge badge-err';
    badge.textContent = 'error';
    jsonEl.textContent = err.message;
    toast(err.message, 'err');
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('token').addEventListener('keydown', e => {
  if (e.key === 'Enter') connect();
});

async function restoreLogin(){
  const ticket = new URLSearchParams(location.hash.slice(1)).get('ticket');
  if(ticket!==null){
    history.replaceState(null,'',location.pathname);
    try{
      await api('/v1/console/login',{method:'POST',body:JSON.stringify({ticket})});
    }catch(e){toast(e.message,'err');return}
  }
  await connect(true);
}
restoreLogin();
</script>
</body>
</html>`;
}
