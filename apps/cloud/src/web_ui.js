export function renderManagementHtml() {
  return String.raw`<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>微信记忆 · 管理控制台</title>
<script>try{const t=localStorage.getItem('wm_theme');document.documentElement.dataset.theme=['dark','light'].includes(t)?t:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}catch{}</script>
<style>
  :root {
    color-scheme: light;
    --bg: #eef2f8;
    --bg-elevated: rgba(255, 255, 255, 0.72);
    --glass: rgba(255, 255, 255, 0.64);
    --glass-strong: rgba(255, 255, 255, 0.82);
    --glass-subtle: rgba(255, 255, 255, 0.44);
    --glass-hover: rgba(255, 255, 255, 0.88);
    --glass-border: rgba(255, 255, 255, 0.76);
    --glass-stroke: rgba(15, 23, 42, 0.08);
    --glass-stroke-strong: rgba(15, 23, 42, 0.14);
    --specular: inset 0 1px 0 rgba(255, 255, 255, 0.92), inset 0 -1px 0 rgba(15, 23, 42, 0.03);
    --surface: #ffffff;
    --surface-hover: rgba(15, 23, 42, 0.035);
    --bg-subtle: rgba(15, 23, 42, 0.04);
    --text: #0b1220;
    --text-secondary: #3b475c;
    --muted: #64748b;
    --border: rgba(15, 23, 42, 0.08);
    --border-strong: rgba(15, 23, 42, 0.15);
    --accent: #00a86b;
    --accent-hover: #008f5b;
    --accent-fg: #ffffff;
    --accent-glow: rgba(0, 168, 107, 0.24);
    --accent-soft: rgba(0, 168, 107, 0.12);
    --blue: #007aff;
    --blue-soft: rgba(0, 122, 255, 0.12);
    --ok: #059669;
    --ok-soft: rgba(5, 150, 105, 0.12);
    --warn: #d97706;
    --warn-soft: rgba(217, 119, 6, 0.13);
    --err: #e11d48;
    --err-soft: rgba(225, 29, 72, 0.11);
    --info: #007aff;
    --info-soft: rgba(0, 122, 255, 0.11);
    --shadow-sm: 0 2px 10px rgba(15, 23, 42, 0.045), 0 1px 2px rgba(15, 23, 42, 0.03);
    --shadow-md: 0 14px 36px rgba(15, 23, 42, 0.08), 0 2px 8px rgba(15, 23, 42, 0.04);
    --shadow-lg: 0 24px 64px rgba(15, 23, 42, 0.14), 0 6px 18px rgba(15, 23, 42, 0.06);
    --ring: 0 0 0 3px rgba(0, 122, 255, 0.30);
    --radius-sm: 11px;
    --radius-md: 18px;
    --radius-lg: 24px;
    --sidebar-w: 256px;
    --spring: cubic-bezier(0.22, 1, 0.36, 1);
    --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei UI", sans-serif;
    --font-mono: ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", Consolas, monospace;
    --orb-1: rgba(0, 122, 255, 0.16);
    --orb-2: rgba(0, 168, 107, 0.14);
    --orb-3: rgba(175, 82, 222, 0.11);
  }

  [data-theme="dark"] {
    color-scheme: dark;
    --bg: #070b14;
    --bg-elevated: rgba(22, 30, 46, 0.72);
    --glass: rgba(18, 25, 40, 0.62);
    --glass-strong: rgba(24, 33, 52, 0.78);
    --glass-subtle: rgba(255, 255, 255, 0.045);
    --glass-hover: rgba(255, 255, 255, 0.08);
    --glass-border: rgba(255, 255, 255, 0.11);
    --glass-stroke: rgba(255, 255, 255, 0.08);
    --glass-stroke-strong: rgba(255, 255, 255, 0.16);
    --specular: inset 0 1px 0 rgba(255, 255, 255, 0.15), inset 0 -1px 0 rgba(0, 0, 0, 0.25);
    --surface: #141c2c;
    --surface-hover: rgba(255, 255, 255, 0.055);
    --bg-subtle: rgba(255, 255, 255, 0.04);
    --text: #f5f7fb;
    --text-secondary: #cbd5e1;
    --muted: #8b9bb4;
    --border: rgba(255, 255, 255, 0.085);
    --border-strong: rgba(255, 255, 255, 0.16);
    --accent: #30d158;
    --accent-hover: #28bd4d;
    --accent-fg: #03220f;
    --accent-glow: rgba(48, 209, 88, 0.28);
    --accent-soft: rgba(48, 209, 88, 0.15);
    --blue: #0a84ff;
    --blue-soft: rgba(10, 132, 255, 0.16);
    --ok: #30d158;
    --ok-soft: rgba(48, 209, 88, 0.15);
    --warn: #ffd60a;
    --warn-soft: rgba(255, 214, 10, 0.15);
    --err: #ff453a;
    --err-soft: rgba(255, 69, 58, 0.16);
    --info: #64d2ff;
    --info-soft: rgba(100, 210, 255, 0.15);
    --shadow-sm: 0 2px 12px rgba(0, 0, 0, 0.28);
    --shadow-md: 0 18px 44px rgba(0, 0, 0, 0.42), 0 4px 12px rgba(0, 0, 0, 0.24);
    --shadow-lg: 0 30px 76px rgba(0, 0, 0, 0.60), 0 8px 20px rgba(0, 0, 0, 0.35);
    --ring: 0 0 0 3px rgba(10, 132, 255, 0.42);
    --orb-1: rgba(10, 132, 255, 0.20);
    --orb-2: rgba(48, 209, 88, 0.15);
    --orb-3: rgba(191, 90, 242, 0.14);
  }

  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) { color-scheme: dark; }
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
    -moz-osx-font-smoothing: grayscale;
    overflow-x: hidden;
    transition: background-color 320ms var(--spring), color 220ms ease;
  }

  /* Ambient Liquid-Glass Aurora Backdrop */
  .ambient {
    position: fixed;
    inset: 0;
    z-index: 0;
    pointer-events: none;
    overflow: hidden;
  }

  .orb {
    position: absolute;
    border-radius: 50%;
    filter: blur(88px);
    will-change: transform;
    opacity: 0.9;
    transition: background 400ms ease;
  }

  .orb-1 {
    width: 540px;
    height: 540px;
    top: -160px;
    left: -120px;
    background: radial-gradient(circle, var(--orb-1) 0%, transparent 70%);
    animation: driftA 22s ease-in-out infinite alternate;
  }

  .orb-2 {
    width: 500px;
    height: 500px;
    top: 18%;
    right: -140px;
    background: radial-gradient(circle, var(--orb-2) 0%, transparent 70%);
    animation: driftB 26s ease-in-out infinite alternate;
  }

  .orb-3 {
    width: 460px;
    height: 460px;
    bottom: -160px;
    left: 32%;
    background: radial-gradient(circle, var(--orb-3) 0%, transparent 70%);
    animation: driftC 30s ease-in-out infinite alternate;
  }

  @keyframes driftA {
    from { transform: translate3d(0, 0, 0) scale(1); }
    to { transform: translate3d(48px, 34px, 0) scale(1.08); }
  }
  @keyframes driftB {
    from { transform: translate3d(0, 0, 0) scale(1); }
    to { transform: translate3d(-44px, 40px, 0) scale(1.06); }
  }
  @keyframes driftC {
    from { transform: translate3d(0, 0, 0) scale(1); }
    to { transform: translate3d(36px, -30px, 0) scale(1.09); }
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
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
    }
  }

  /* Custom Scrollbar */
  ::-webkit-scrollbar { width: 8px; height: 8px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb {
    background: var(--glass-stroke-strong);
    border-radius: 999px;
  }
  ::-webkit-scrollbar-thumb:hover { background: var(--muted); }

  /* App Shell Layout */
  .shell {
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: calc(var(--sidebar-w) + 16px) minmax(0, 1fr);
    min-height: 100vh;
  }

  /* Floating Apple Frosted Glass Sidebar */
  .sidebar {
    position: sticky;
    top: 14px;
    height: calc(100vh - 28px);
    margin: 14px 0 14px 14px;
    background: var(--glass);
    backdrop-filter: blur(28px) saturate(185%);
    -webkit-backdrop-filter: blur(28px) saturate(185%);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-md), var(--specular);
    padding: 20px 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    transition: background 280ms var(--spring), border-color 280ms ease;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 4px 8px;
  }

  .brand-mark {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    background: linear-gradient(145deg, var(--accent), color-mix(in srgb, var(--blue) 60%, var(--accent)));
    color: #ffffff;
    display: grid;
    place-items: center;
    flex-shrink: 0;
    box-shadow: 0 6px 18px var(--accent-glow), inset 0 1px 0 rgba(255, 255, 255, 0.35);
    transition: transform 280ms var(--spring), box-shadow 280ms ease;
  }

  .brand:hover .brand-mark {
    transform: scale(1.04) rotate(-2deg);
  }

  .brand-title {
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.2;
  }

  .brand-sub {
    font-size: 11px;
    color: var(--muted);
    margin-top: 2px;
    letter-spacing: 0.01em;
  }

  .nav {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }

  .nav-btn {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    padding: 10px 13px;
    border: 1px solid transparent;
    border-radius: 13px;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    text-align: left;
    font-weight: 500;
    transition: background 200ms var(--spring), color 180ms ease, border-color 200ms ease, transform 180ms var(--spring), box-shadow 200ms ease;
  }

  .nav-btn:hover {
    background: var(--glass-hover);
    color: var(--text);
    transform: translateX(2px);
  }

  .nav-btn:active {
    transform: scale(0.98);
  }

  .nav-btn.active {
    background: var(--glass-strong);
    color: var(--text);
    border-color: var(--glass-border);
    font-weight: 600;
    box-shadow: var(--shadow-sm), var(--specular);
  }

  .nav-btn.active svg {
    color: var(--accent);
  }

  .nav-count {
    margin-left: auto;
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--bg-subtle);
    color: var(--muted);
    transition: background 200ms ease, color 200ms ease;
  }

  .nav-btn.active .nav-count {
    background: var(--accent-soft);
    color: var(--accent);
  }

  .sidebar-foot {
    margin-top: auto;
    padding: 14px;
    border-radius: 16px;
    background: var(--glass-subtle);
    border: 1px solid var(--border);
    box-shadow: var(--specular);
    font-size: 12px;
    color: var(--muted);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .status-line {
    display: flex;
    align-items: center;
    gap: 9px;
    color: var(--text);
    font-weight: 600;
    font-size: 12.5px;
  }

  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--muted);
    flex-shrink: 0;
    transition: background 240ms ease, box-shadow 240ms ease;
  }

  .dot.live {
    background: var(--ok);
    box-shadow: 0 0 0 3px var(--ok-soft);
    animation: livePulse 2.4s ease-in-out infinite;
  }

  .dot.err {
    background: var(--err);
    box-shadow: 0 0 0 3px var(--err-soft);
  }

  @keyframes livePulse {
    0%, 100% { box-shadow: 0 0 0 3px var(--ok-soft); }
    50% { box-shadow: 0 0 0 7px rgba(48, 209, 88, 0.04); }
  }

  /* Main Area */
  .main-wrap {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .topbar {
    position: sticky;
    top: 14px;
    z-index: 20;
    margin: 14px 20px 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 13px 20px;
    border-radius: var(--radius-md);
    background: var(--glass);
    backdrop-filter: blur(26px) saturate(185%);
    -webkit-backdrop-filter: blur(26px) saturate(185%);
    border: 1px solid var(--glass-border);
    box-shadow: var(--shadow-sm), var(--specular);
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
    letter-spacing: -0.02em;
  }

  .page-sub {
    font-size: 12px;
    color: var(--muted);
    margin-top: 1px;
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
    padding: 0 13px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border-strong);
    background: var(--glass-subtle);
    backdrop-filter: blur(12px);
    color: var(--text);
    font-size: 13px;
    transition: border-color 180ms ease, background 180ms ease, box-shadow 180ms ease;
  }

  .input:hover, .select:hover {
    border-color: var(--muted);
    background: var(--glass-hover);
  }

  .input:focus, .select:focus {
    border-color: var(--blue);
    background: var(--glass-strong);
    box-shadow: var(--ring);
    outline: none;
  }

  .token-input {
    width: 244px;
    padding-right: 36px;
    border-radius: 999px;
  }

  .icon-btn-inline {
    position: absolute;
    right: 5px;
    width: 28px;
    height: 28px;
    border: none;
    background: transparent;
    color: var(--muted);
    border-radius: 999px;
    cursor: pointer;
    display: grid;
    place-items: center;
    transition: color 160ms ease, background 160ms ease, transform 140ms var(--spring);
  }

  .icon-btn-inline:hover {
    color: var(--text);
    background: var(--surface-hover);
  }

  .icon-btn-inline:active { transform: scale(0.92); }

  /* Apple Tactile Pill Buttons */
  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 36px;
    padding: 0 16px;
    border-radius: 999px;
    border: 1px solid transparent;
    background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 92%, #ffffff), var(--accent));
    color: var(--accent-fg);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    box-shadow: 0 4px 14px var(--accent-glow), inset 0 1px 0 rgba(255, 255, 255, 0.35);
    transition: transform 200ms var(--spring), box-shadow 200ms ease, filter 180ms ease, background 180ms ease, border-color 180ms ease, opacity 180ms ease;
  }

  .btn:hover:not(:disabled) {
    filter: brightness(1.05);
    transform: translateY(-1px);
    box-shadow: 0 7px 20px var(--accent-glow), inset 0 1px 0 rgba(255, 255, 255, 0.45);
  }

  .btn:active:not(:disabled) {
    transform: scale(0.96);
    filter: brightness(0.97);
  }

  .btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
    transform: none;
  }

  .btn-secondary {
    background: var(--glass-strong);
    color: var(--text);
    border-color: var(--glass-border);
    box-shadow: var(--shadow-sm), var(--specular);
  }

  .btn-secondary:hover:not(:disabled) {
    background: var(--glass-hover);
    border-color: var(--border-strong);
    box-shadow: var(--shadow-md), var(--specular);
  }

  .btn-danger {
    background: var(--err-soft);
    color: var(--err);
    border-color: color-mix(in srgb, var(--err) 32%, transparent);
    box-shadow: none;
  }

  .btn-danger:hover:not(:disabled) {
    background: var(--err);
    color: #ffffff;
    box-shadow: 0 6px 18px rgba(255, 69, 58, 0.32);
  }

  .btn-sm {
    height: 31px;
    padding: 0 12px;
    font-size: 12px;
  }

  .btn-icon {
    width: 36px;
    padding: 0;
  }

  /* Content */
  .content {
    max-width: 1220px;
    width: 100%;
    margin: 0 auto;
    padding: 20px 20px 52px;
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
    animation: viewEnter 340ms var(--spring) both;
  }

  @keyframes viewEnter {
    from { opacity: 0; transform: translateY(10px) scale(0.992); }
    to { opacity: 1; transform: translateY(0) scale(1); }
  }

  /* Gate Banner */
  .banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 16px 20px;
    border-radius: var(--radius-md);
    background: var(--glass-strong);
    backdrop-filter: blur(24px) saturate(180%);
    -webkit-backdrop-filter: blur(24px) saturate(180%);
    border: 1px solid var(--glass-border);
    box-shadow: var(--shadow-sm), var(--specular);
    animation: viewEnter 340ms var(--spring) both;
  }

  .banner-body {
    display: flex;
    align-items: center;
    gap: 13px;
  }

  .banner-icon {
    width: 40px;
    height: 40px;
    border-radius: 13px;
    background: var(--blue-soft);
    color: var(--blue);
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
    background: var(--glass);
    backdrop-filter: blur(26px) saturate(185%);
    -webkit-backdrop-filter: blur(26px) saturate(185%);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-md);
    padding: 18px 20px;
    box-shadow: var(--shadow-sm), var(--specular);
    display: flex;
    flex-direction: column;
    gap: 9px;
    transition: transform 260ms var(--spring), box-shadow 260ms ease, border-color 220ms ease, background 220ms ease;
    animation: cardRise 420ms var(--spring) both;
  }

  .kpi-card:nth-child(1) { animation-delay: 20ms; }
  .kpi-card:nth-child(2) { animation-delay: 65ms; }
  .kpi-card:nth-child(3) { animation-delay: 110ms; }
  .kpi-card:nth-child(4) { animation-delay: 155ms; }

  @keyframes cardRise {
    from { opacity: 0; transform: translateY(14px) scale(0.98); }
    to { opacity: 1; transform: translateY(0) scale(1); }
  }

  .kpi-card:hover {
    transform: translateY(-3px);
    background: var(--glass-strong);
    box-shadow: var(--shadow-md), var(--specular);
    border-color: var(--border-strong);
  }

  .kpi-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: var(--muted);
    font-size: 12.5px;
    font-weight: 500;
  }

  .kpi-val {
    font-size: 32px;
    font-weight: 700;
    letter-spacing: -0.03em;
    font-variant-numeric: tabular-nums;
    line-height: 1.08;
  }

  .kpi-foot {
    font-size: 12px;
    color: var(--muted);
  }

  /* Frosted Glass Cards */
  .card {
    background: var(--glass);
    backdrop-filter: blur(26px) saturate(185%);
    -webkit-backdrop-filter: blur(26px) saturate(185%);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-sm), var(--specular);
    overflow: hidden;
    transition: box-shadow 260ms ease, border-color 220ms ease;
  }

  .card:hover {
    box-shadow: var(--shadow-md), var(--specular);
  }

  .card-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 15px 20px;
    border-bottom: 1px solid var(--border);
    background: var(--glass-subtle);
  }

  .card-title-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .card-title {
    margin: 0;
    font-size: 14.5px;
    font-weight: 600;
    letter-spacing: -0.01em;
  }

  .card-body {
    padding: 18px 20px;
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
    padding: 11px 18px;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    background: var(--bg-subtle);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }

  td {
    padding: 12px 18px;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
  }

  tbody tr:last-child td { border-bottom: none; }
  tbody tr { transition: background 160ms ease; }
  tbody tr:hover { background: var(--surface-hover); }

  .mono {
    font-family: var(--font-mono);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }

  .code-pill {
    display: inline-block;
    padding: 3px 8px;
    border-radius: 7px;
    background: var(--bg-subtle);
    border: 1px solid var(--border);
    font-family: var(--font-mono);
    font-size: 11.5px;
    color: var(--text-secondary);
  }

  .badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 11.5px;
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
    padding: 40px 16px;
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
    padding: 14px 18px;
    margin: 14px 18px 0;
    border-radius: 14px;
    background: var(--accent-soft);
    border: 1px solid color-mix(in srgb, var(--accent) 34%, transparent);
    animation: viewEnter 260ms var(--spring) both;
  }

  .pair-box.show { display: flex; }

  /* Apple Segmented Filter Pills */
  .pills {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 4px;
    padding: 3px;
    border-radius: 999px;
    background: var(--bg-subtle);
    border: 1px solid var(--border);
  }

  .pill {
    height: 28px;
    padding: 0 12px;
    border-radius: 999px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-secondary);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
    transition: all 200ms var(--spring);
  }

  .pill:hover { color: var(--text); }

  .pill.active {
    background: var(--glass-strong);
    border-color: var(--glass-border);
    color: var(--text);
    font-weight: 600;
    box-shadow: var(--shadow-sm);
  }

  /* Policy Fieldset */
  #wm-policy {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px 16px;
    padding: 15px 18px;
    margin: 0 0 20px;
    border: 1px solid var(--glass-border);
    border-radius: 16px;
    background: var(--glass-subtle);
    box-shadow: var(--specular);
    min-width: 0;
  }

  #wm-policy legend {
    padding: 0 8px;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-secondary);
  }

  #wm-policy label {
    color: var(--text);
    display: inline-flex;
    gap: 7px;
    align-items: center;
    padding: 5px 12px;
    border-radius: 999px;
    background: var(--glass);
    border: 1px solid var(--border);
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: border-color 180ms ease, background 180ms ease;
  }

  #wm-policy label:hover {
    border-color: var(--border-strong);
    background: var(--glass-hover);
  }

  #wm-policy input[type="checkbox"] {
    accent-color: var(--accent);
    width: 15px;
    height: 15px;
    cursor: pointer;
  }

  #wm-policy small { color: var(--muted); }

  select option { background: var(--surface); color: var(--text); }

  /* Remote Query Form */
  .form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 14px;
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
    margin-top: 18px;
    padding: 18px;
    border-radius: 16px;
    background: var(--glass-subtle);
    border: 1px solid var(--border);
    animation: viewEnter 280ms var(--spring) both;
  }

  .stat-bars {
    display: grid;
    gap: 11px;
    margin-top: 14px;
  }

  .stat-row {
    display: grid;
    grid-template-columns: 96px minmax(0, 1fr) 48px;
    align-items: center;
    gap: 10px;
    font-size: 12px;
  }

  .bar-track {
    height: 9px;
    border-radius: 999px;
    background: var(--border);
    overflow: hidden;
  }

  .bar-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--accent), var(--blue));
    transition: width 520ms var(--spring);
  }

  pre.json-out {
    margin: 14px 0 0;
    padding: 14px 16px;
    border-radius: 13px;
    background: color-mix(in srgb, var(--bg) 78%, transparent);
    border: 1px solid var(--border);
    font-family: var(--font-mono);
    font-size: 12px;
    line-height: 1.6;
    overflow-x: auto;
    max-height: 340px;
    color: var(--text-secondary);
  }

  /* Toast & Glass Modal */
  .toast-wrap {
    position: fixed;
    right: 22px;
    bottom: 22px;
    z-index: 60;
    display: flex;
    flex-direction: column;
    gap: 9px;
    max-width: 360px;
  }

  .toast {
    padding: 12px 16px;
    border-radius: 15px;
    background: var(--glass-strong);
    backdrop-filter: blur(26px) saturate(190%);
    -webkit-backdrop-filter: blur(26px) saturate(190%);
    border: 1px solid var(--glass-border);
    box-shadow: var(--shadow-lg), var(--specular);
    font-size: 13px;
    font-weight: 500;
    display: flex;
    align-items: center;
    gap: 10px;
    animation: toastIn 320ms var(--spring) both;
  }

  .toast::before {
    content: "";
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--info);
  }

  .toast.ok::before { background: var(--ok); box-shadow: 0 0 8px var(--ok); }
  .toast.err::before { background: var(--err); box-shadow: 0 0 8px var(--err); }
  .toast.info::before { background: var(--blue); box-shadow: 0 0 8px var(--blue); }

  @keyframes toastIn {
    from { opacity: 0; transform: translateY(14px) scale(0.95); }
    to { opacity: 1; transform: translateY(0) scale(1); }
  }

  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 50;
    background: rgba(5, 10, 22, 0.52);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    display: none;
    place-items: center;
    padding: 16px;
  }

  .modal-backdrop.open {
    display: grid;
    animation: fadeIn 180ms ease both;
  }

  @keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  .modal {
    width: 100%;
    max-width: 430px;
    background: var(--glass-strong);
    backdrop-filter: blur(32px) saturate(190%);
    -webkit-backdrop-filter: blur(32px) saturate(190%);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    padding: 24px;
    box-shadow: var(--shadow-lg), var(--specular);
    animation: modalPop 300ms var(--spring) both;
  }

  @keyframes modalPop {
    from { opacity: 0; transform: scale(0.93) translateY(8px); }
    to { opacity: 1; transform: scale(1) translateY(0); }
  }

  .modal h3 { margin: 0 0 8px; font-size: 17px; letter-spacing: -0.015em; }
  .modal p { margin: 0 0 20px; color: var(--text-secondary); font-size: 13.5px; line-height: 1.55; }
  .modal-actions { display: flex; justify-content: flex-end; gap: 9px; }

  /* Mobile Nav */
  .mobile-nav {
    display: none;
    overflow-x: auto;
    gap: 6px;
    margin: 10px 14px 0;
    padding: 6px;
    border-radius: 999px;
    background: var(--glass);
    backdrop-filter: blur(22px) saturate(180%);
    border: 1px solid var(--glass-border);
  }

  @media (max-width: 980px) {
    .shell { grid-template-columns: 1fr; }
    .sidebar { display: none; }
    .mobile-nav { display: flex; }
    .topbar { margin: 12px 14px 0; padding: 12px 16px; }
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .two-col { grid-template-columns: 1fr; }
    .content { padding: 14px 14px 40px; }
  }

  @media (max-width: 560px) {
    .kpi-grid { grid-template-columns: 1fr; }
    .token-input { width: 100%; min-width: 180px; }
    .toolbar { width: 100%; }
  }
</style>
</head>
<body>
<div class="ambient" aria-hidden="true">
  <div class="orb orb-1"></div>
  <div class="orb orb-2"></div>
  <div class="orb orb-3"></div>
</div>

<div class="shell">
  <aside class="sidebar" aria-label="主导航">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
      </div>
      <div>
        <div class="brand-title">微信记忆</div>
        <div class="brand-sub">Cloud Control Plane</div>
      </div>
    </div>

    <nav class="nav" role="tablist">
      <button class="nav-btn active" data-view="overview" onclick="switchView('overview')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/></svg>
        <span>总览面板</span>
      </button>
      <button class="nav-btn" data-view="devices" onclick="switchView('devices')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2.5"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
        <span>设备与配对</span>
        <span class="nav-count" id="nav-devices-count">0</span>
      </button>
      <button class="nav-btn" data-view="remote" onclick="switchView('remote')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
        <span>远程查询</span>
      </button>
      <button class="nav-btn" data-view="runs" onclick="switchView('runs')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
        <span>同步监控</span>
        <span class="nav-count" id="nav-runs-count">0</span>
      </button>
      <button class="nav-btn" data-view="audit" onclick="switchView('audit')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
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
        <span id="session-note" class="muted" hidden>记住登录 30 天</span>
        <div class="token-box">
          <input id="token" class="input token-input" type="password" placeholder="管理员令牌（手动登录）" aria-label="管理员令牌" autocomplete="off">
          <button class="icon-btn-inline" type="button" onclick="toggleTokenMask()" aria-label="显示或隐藏令牌" title="显示/隐藏令牌">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
          </button>
        </div>
        <button class="btn" id="connect-btn" type="button" onclick="connect()">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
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
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2.5"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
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
            <fieldset disabled id="wm-policy">
              <legend>目标设备的云端查询权限</legend>
              <label><input type="checkbox" value="group_stats">群统计</label>
              <label><input type="checkbox" value="recent_messages">最近消息</label>
              <label><input type="checkbox" value="search_messages">关键词搜索</label>
              <button class="btn btn-secondary btn-sm" type="button" onclick="savePolicy()">保存权限</button>
              <small>查询结果会传至云端。附件保持关闭。</small>
            </fieldset>
            <form class="form-grid" onsubmit="runRemoteQuery(event)">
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
            <input id="audit-search" class="input" placeholder="筛选动作、来源或目标 ID..." oninput="renderAudit()" style="width:248px;height:33px;border-radius:999px">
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

<div class="modal-backdrop" id="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="modal-title" onclick="if(event.target===this)closeModal()">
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
let savedTheme;
try { savedTheme = localStorage.getItem('wm_theme'); } catch {}
if (savedTheme === 'light' || savedTheme === 'dark') {
  root.dataset.theme = savedTheme;
} else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
  root.dataset.theme = 'dark';
} else {
  root.dataset.theme = 'light';
}

window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
  if (!savedTheme) root.dataset.theme = e.matches ? 'dark' : 'light';
});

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
  try { localStorage.setItem('wm_theme', next); } catch {}
  savedTheme = next;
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
  setTimeout(() => {
    el.style.transition = 'opacity 220ms ease, transform 220ms ease';
    el.style.opacity = '0';
    el.style.transform = 'translateY(8px) scale(0.96)';
    setTimeout(() => el.remove(), 240);
  }, 3400);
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
  if (sel.value !== loadedDevice) loadPolicy();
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

const policyBox = document.getElementById('wm-policy');
const target = document.getElementById('rq-device');
let loadedDevice = '';

async function loadPolicy() {
  const id = target.value;
  loadedDevice = '';
  policyBox.disabled = true;
  if (!id) return;
  try {
    const data = await api('/v1/admin/query-policy?device=' + encodeURIComponent(id));
    if (id !== target.value) return;
    for (const el of policyBox.querySelectorAll('input')) el.checked = data.tools.includes(el.value);
    loadedDevice = id;
    policyBox.disabled = false;
  } catch (e) { toast(e.message, 'err'); }
}
target.addEventListener('change', loadPolicy);

async function savePolicy() {
  const id = target.value;
  if (!id || id !== loadedDevice) return;
  const tools = Array.from(policyBox.querySelectorAll('input:checked'), el => el.value);
  try {
    await api('/v1/admin/query-policy?device=' + encodeURIComponent(id), { method: 'POST', body: JSON.stringify({ tools }) });
    toast('已保存，后续查询按新设置执行', 'ok');
    await loadPolicy();
  } catch (e) { toast(e.message, 'err'); }
}

document.getElementById('devices-body').addEventListener('click', e => {
  const id = e.target.dataset.revoke;
  const d = state.devices.find(x => x.id === id);
  if (d) confirmRevoke(id, d.name);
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

document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && state.pendingRevokeId) closeModal();
});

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
    const qid = subData.query_id || subData.id;
    if (!qid) throw new Error(sub.error?.message || subData.error || '无法提交查询，请检查功能权限');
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
