/**
 * Unified Management Web Console (Phase 7 P2) served directly from the existing Worker.
 * Reuses /v1/admin/* APIs; supports mobile responsive layout and automatic/manual dark mode.
 */

export function renderManagementHtml() {
  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>微信记忆 · 云端管理控制台</title>
<style>
  :root {
    --bg: #f3f6fa; --surface: #ffffff; --text: #142230; --muted: #5a6c7d;
    --border: #dce4ee; --accent: #1668b2; --ok: #15803d; --warn: #b45309; --err: #b91c1c;
  }
  [data-theme="dark"] {
    --bg: #0c141d; --surface: #13202e; --text: #e6eff8; --muted: #93a7bd;
    --border: #24384d; --accent: #4ca3f5; --ok: #4ade80; --warn: #fbbf24; --err: #f87171;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Microsoft YaHei UI", sans-serif; background: var(--bg); color: var(--text); }
  header { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; padding: 14px 20px; background: var(--surface); border-bottom: 1px solid var(--border); }
  h1 { margin: 0; font-size: 18px; }
  main { max-width: 1120px; margin: 20px auto; padding: 0 16px 40px; display: grid; gap: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
  .card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
  .kpi { font-size: 26px; font-weight: 700; margin-top: 6px; }
  .muted { color: var(--muted); font-size: 13px; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  input, button, select { font: inherit; padding: 7px 11px; border-radius: 7px; border: 1px solid var(--border); background: var(--bg); color: var(--text); }
  button { background: var(--accent); color: #fff; border: none; cursor: pointer; }
  button.secondary { background: transparent; color: var(--text); border: 1px solid var(--border); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; border: 1px solid var(--border); }
  .ok { color: var(--ok); } .err { color: var(--err); } .warn { color: var(--warn); }
  @media (max-width: 640px) { header { padding: 12px; } table { display: block; overflow-x: auto; } }
</style>
</head>
<body>
<header>
  <div>
    <h1>微信记忆 · 管理控制台</h1>
    <div class="muted">本机优先只读记忆 · 云端仅存设备与调度元数据</div>
  </div>
  <div class="row">
    <input id="token" type="password" placeholder="管理员令牌（仅保存在当前会话）" style="min-width:220px">
    <button onclick="connect()">连接刷新</button>
    <button class="secondary" onclick="toggleTheme()">深浅色</button>
  </div>
</header>
<main>
  <section class="grid">
    <div class="card"><div class="muted">在线设备</div><div id="kpi-devices" class="kpi">-</div></div>
    <div class="card"><div class="muted">近期同步次数</div><div id="kpi-runs" class="kpi">-</div></div>
    <div class="card"><div class="muted">失败/需重试</div><div id="kpi-failed" class="kpi">-</div></div>
    <div class="card"><div class="muted">审计事件</div><div id="kpi-audit" class="kpi">-</div></div>
  </section>
  <section class="card">
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <strong>设备与调度状态</strong>
      <button class="secondary" onclick="createPairCode()">生成一次性配对码</button>
    </div>
    <div id="pair-out" class="muted" style="margin-bottom:8px"></div>
    <table><thead><tr><th>设备 ID</th><th>名称</th><th>最近心跳</th><th>状态</th></tr></thead><tbody id="devices-body"></tbody></table>
  </section>
  <section class="card">
    <strong>同步监控与失败记录</strong>
    <table><thead><tr><th>时间</th><th>设备</th><th>状态</th><th>群数</th><th>消息</th><th>任务</th><th>错误码</th></tr></thead><tbody id="runs-body"></tbody></table>
  </section>
  <section class="card">
    <strong>操作审计记录</strong>
    <table><thead><tr><th>时间</th><th>来源</th><th>动作</th><th>目标</th></tr></thead><tbody id="audit-body"></tbody></table>
  </section>
</main>
<script>
const root = document.documentElement;
if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) root.dataset.theme = 'dark';
function toggleTheme() { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; }
function getToken() { return document.getElementById('token').value.trim() || sessionStorage.getItem('wm_admin_token') || ''; }
async function api(path, opts = {}) {
  const tok = getToken();
  if (!tok) throw new Error('请输入管理员令牌');
  const res = await fetch(path, { ...opts, headers: { 'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json', ...(opts.headers || {}) } });
  const data = await res.json();
  if (!res.ok) throw new Error(data?.error?.message || ('HTTP ' + res.status));
  return data;
}
function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
async function connect() {
  const tok = document.getElementById('token').value.trim();
  if (tok) sessionStorage.setItem('wm_admin_token', tok);
  try {
    const [devs, runs, audits] = await Promise.all([api('/v1/admin/devices'), api('/v1/admin/sync-runs'), api('/v1/admin/audit')]);
    const active = (devs.devices || []).filter(d => !d.revoked_at);
    const runList = runs.runs || [];
    const failed = runList.filter(r => r.status === 'failed');
    document.getElementById('kpi-devices').textContent = active.length;
    document.getElementById('kpi-runs').textContent = runList.length;
    document.getElementById('kpi-failed').textContent = failed.length;
    document.getElementById('kpi-audit').textContent = (audits.events || []).length;
    document.getElementById('devices-body').innerHTML = (devs.devices || []).map(d =>
      '<tr><td><code>' + esc(d.id) + '</code></td><td>' + esc(d.name) + '</td><td>' + esc(d.last_seen_at || '-') + '</td><td><span class="badge ' + (d.revoked_at ? 'err' : 'ok') + '">' + (d.revoked_at ? '已吊销' : '正常') + '</span></td></tr>'
    ).join('') || '<tr><td colspan="4" class="muted">暂无设备</td></tr>';
    document.getElementById('runs-body').innerHTML = runList.slice(0, 20).map(r =>
      '<tr><td>' + esc(r.started_at) + '</td><td><code>' + esc(r.device_id) + '</code></td><td>' + esc(r.status) + '</td><td>' + esc(r.groups_count ?? '-') + '</td><td>' + esc(r.messages_count ?? '-') + '</td><td>' + esc(r.tasks_created ?? '-') + '</td><td class="err">' + esc(r.error_code || '') + '</td></tr>'
    ).join('') || '<tr><td colspan="7" class="muted">暂无同步记录</td></tr>';
    document.getElementById('audit-body').innerHTML = (audits.events || []).slice(0, 20).map(e =>
      '<tr><td>' + esc(e.created_at) + '</td><td>' + esc(e.actor_type) + '</td><td>' + esc(e.action) + '</td><td><code>' + esc(e.target_id) + '</code></td></tr>'
    ).join('') || '<tr><td colspan="4" class="muted">暂无审计记录</td></tr>';
  } catch (err) { alert(err.message); }
}
async function createPairCode() {
  try {
    const res = await api('/v1/admin/pairing-codes', { method: 'POST', body: JSON.stringify({ expiresInMinutes: 10 }) });
    document.getElementById('pair-out').textContent = '一次性配对码（10 分钟有效）：' + res.pairingCode;
  } catch (err) { alert(err.message); }
}
</script>
</body>
</html>`;
}
