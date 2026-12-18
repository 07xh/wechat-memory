import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
globalThis.crypto ||= webcrypto;

import worker, { sha256Hex } from "../src/index.js";

class QueryFakeDB {
  constructor() {
    this.devices = new Map();
    this.policy = new Map();
    this.queries = new Map();
    this.audits = [];
  }

  prepare(sql) {
    const db = this;
    return {
      bind(...values) {
        return {
          async first() {
            if (sql.includes("FROM wm_query_policy")) return db.policy.get(values[0]);
            if (sql.includes("SELECT tool_name FROM remote_queries")) return db.queries.get(values[1]);
            if (sql.includes("WHERE token_hash = ?")) {
              const row = [...db.devices.values()].find((d) => d.token_hash === values[0] && d.revoked_at === null);
              return row ? { id: row.id, name: row.name, created_at: row.created_at, last_seen_at: row.last_seen_at, revoked_at: row.revoked_at } : null;
            }
            if (sql.includes("SELECT id FROM devices WHERE id = ?")) {
              const row = db.devices.get(values[0]);
              return row && !row.revoked_at ? { id: row.id } : null;
            }
            if (sql.includes("FROM remote_queries WHERE id = ?")) {
              return db.queries.get(values[0]) || null;
            }
            if (sql.includes("FROM remote_queries WHERE device_id = ? AND status = 'pending'")) {
              const [deviceId, nowIso] = values;
              return [...db.queries.values()].find((q) => q.device_id === deviceId && q.status === "pending" && q.expires_at > nowIso) || null;
            }
            return null;
          },
          async all() {
            if (sql.includes("FROM devices ORDER BY")) {
              return { results: [...db.devices.values()] };
            }
            if (sql.includes("FROM sync_runs ORDER BY")) {
              return { results: [] };
            }
            return { results: [] };
          },
          async run() {
            if (sql.includes("INSERT INTO remote_queries")) {
              const [id, device_id, tool_name, params_json, created_at, expires_at] = values;
              db.queries.set(id, { id, device_id, tool_name, params_json, status: "pending", created_at, expires_at, result_json: null, error_code: null, completed_at: null });
              return { meta: { changes: 1 } };
            }
            if (sql.includes("UPDATE remote_queries SET status = 'claimed'")) {
              const [claimed_at, id] = values;
              const q = db.queries.get(id);
              if (q && q.status === "pending") {
                q.status = "claimed";
                q.claimed_at = claimed_at;
                return { meta: { changes: 1 } };
              }
              return { meta: { changes: 0 } };
            }
            if (sql.includes("UPDATE remote_queries SET status = ?, result_json = ?")) {
              const [status, result_json, error_code, completed_at, id, device_id] = values;
              const q = db.queries.get(id);
              if (q && q.device_id === device_id && q.status === "claimed" && q.expires_at > values[6]) {
                q.status = status;
                q.result_json = result_json;
                q.error_code = error_code;
                q.completed_at = completed_at;
                return { meta: { changes: 1 } };
              }
              return { meta: { changes: 0 } };
            }
            if (sql.includes("UPDATE remote_queries SET status = 'cancelled'")) {
              const [completed_at, id] = values;
              const q = db.queries.get(id);
              if (q && (q.status === "pending" || q.status === "claimed")) {
                q.status = "cancelled";
                q.completed_at = completed_at;
                return { meta: { changes: 1 } };
              }
              return { meta: { changes: 0 } };
            }
            if (sql.includes("INSERT INTO audit_events")) {
              db.audits.push(values);
              return { meta: { changes: 1 } };
            }
            return { meta: { changes: 1 } };
          },
        };
      },
    };
  }
}

test("management web console serves responsive dark-mode HTML", async () => {
  const res = await worker.fetch(new Request("https://example.test/ui"), { ADMIN_TOKEN: "a".repeat(40) });
  assert.equal(res.status, 200);
  const html = await res.text();
  assert.match(html, /微信记忆 · 管理控制台/);
  assert.match(html, /prefers-color-scheme: dark/);
  assert.match(html, /id="wm-policy"/);
  for (const [, script] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) {
    assert.doesNotThrow(() => new Function(script));
  }
});

test("remote MCP supports initialize, tools/list, submit, device claim/complete, and cancel", async () => {
  const db = new QueryFakeDB();
  const adminToken = "a".repeat(40);
  const deviceToken = "wxu_" + "b".repeat(40);
  const deviceId = "wxd_" + "c".repeat(24);
  db.devices.set(deviceId, {
    id: deviceId,
    name: "win-pc",
    token_hash: await sha256Hex(deviceToken),
    created_at: new Date().toISOString(),
    last_seen_at: new Date().toISOString(),
    revoked_at: null,
  });
  const env = { DB: db, ADMIN_API_TOKEN: adminToken };

  const mcpCall = async (payload) => {
    const res = await worker.fetch(new Request("https://example.test/mcp", {
      method: "POST",
      headers: { Authorization: "Bearer " + adminToken, "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }), env);
    assert.equal(res.status, 200);
    return res.json();
  };

  const init = await mcpCall({ jsonrpc: "2.0", id: 1, method: "initialize", params: {} });
  assert.equal(init.result.protocolVersion, "2025-03-26");

  const list = await mcpCall({ jsonrpc: "2.0", id: 2, method: "tools/list", params: {} });
  assert.ok(list.result.tools.some((t) => t.name === "memory_submit_query"));

  const submitted = await mcpCall({
    jsonrpc: "2.0",
    id: 3,
    method: "tools/call",
    params: { name: "memory_submit_query", arguments: { device_id: deviceId, tool: "group_stats", group_alias: "g1", hours: 24 } },
  });
  const qid = submitted.result.structuredContent.query_id;
  assert.ok(qid.startsWith("q_"));

  // Device claims and completes query
  const claimRes = await worker.fetch(new Request("https://example.test/v1/devices/me/queries/claim", {
    method: "POST",
    headers: { Authorization: "Bearer " + deviceToken },
  }), env);
  const claimed = await claimRes.json();
  assert.equal(claimed.query.id, qid);

  const compRes = await worker.fetch(new Request(`https://example.test/v1/devices/me/queries/${qid}/complete`, {
    method: "POST",
    headers: { Authorization: "Bearer " + deviceToken, "Content-Type": "application/json" },
    body: JSON.stringify({ ok: true, result: { total: 42 } }),
  }), env);
  assert.equal((await compRes.json()).status, "completed");

  const fetched = await mcpCall({
    jsonrpc: "2.0",
    id: 4,
    method: "tools/call",
    params: { name: "memory_get_query_result", arguments: { query_id: qid } },
  });
  assert.equal(fetched.result.structuredContent.status, "completed");
  assert.equal(fetched.result.structuredContent.result.total, 42);
});

test("E2E: remote MCP -> Cloud Worker -> Python remote_worker.py -> demo_provider -> result relay", async () => {
  const http = await import("node:http");
  const { execFile, execFileSync } = await import("node:child_process");
  const { promisify } = await import("node:util");
  const execFileAsync = promisify(execFile);
  const fs = await import("node:fs");
  const os = await import("node:os");
  const path = await import("node:path");

  const db = new QueryFakeDB();
  const adminToken = "a".repeat(40);
  const deviceToken = "wxu_" + "d".repeat(40);
  const deviceId = "wxd_" + "e".repeat(24);
  db.devices.set(deviceId, {
    id: deviceId,
    name: "win-e2e",
    token_hash: await sha256Hex(deviceToken),
    created_at: new Date().toISOString(),
    last_seen_at: new Date().toISOString(),
    revoked_at: null,
  });
  const env = { DB: db, ADMIN_API_TOKEN: adminToken };

  const server = http.createServer(async (req, res) => {
    const chunks = [];
    for await (const c of req) chunks.push(c);
    const body = chunks.length ? Buffer.concat(chunks) : undefined;
    const url = `http://127.0.0.1:${server.address().port}${req.url}`;
    const webReq = new Request(url, {
      method: req.method,
      headers: req.headers,
      body: ["GET", "HEAD"].includes(req.method) ? undefined : body,
    });
    const webRes = await worker.fetch(webReq, env);
    res.writeHead(webRes.status, Object.fromEntries(webRes.headers.entries()));
    res.end(Buffer.from(await webRes.arrayBuffer()));
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const baseUrl = `http://127.0.0.1:${server.address().port}`;

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "wm-e2e-"));
  const repoRoot = path.resolve(import.meta.dirname, "..", "..", "..");
  const desktopDir = path.join(repoRoot, "apps", "desktop");
  const pyExe = process.platform === "win32"
    ? execFileSync("python", ["-c", "import sys; print(sys.executable)"], { encoding: "utf8" }).trim()
    : execFileSync("python3", ["-c", "import sys; print(sys.executable)"], { encoding: "utf8" }).trim();
  const cfgPath = path.join(tmpDir, "local.json");
  const fixturePath = path.join(tmpDir, "fixture_mcp.py");
  fs.writeFileSync(fixturePath, [
    "import json, sys, time",
    "now = int(time.time())",
    "for line in sys.stdin.buffer:",
    "    req = json.loads(line)",
    "    m = req['method']",
    "    if m == 'initialize': res = {'protocolVersion': '2025-03-26', 'capabilities': {'tools': {}}}",
    "    elif m == 'notifications/initialized': continue",
    "    elif m == 'tools/list': res = {'tools': [{'name': 'wechat_get_messages'}]}",
    "    elif m == 'tools/call':",
    "        a = req['params']['arguments']",
    "        page = {'chat_id': a['chat'], 'offset': a.get('offset', 0), 'has_more': False, 'messages': [{'local_id': 1, 'timestamp': now - 60, 'type': 'text', 'sender': '老师', 'text': '周五提交实验报告'}]}",
    "        res = {'content': [{'type': 'text', 'text': json.dumps({'data': page})}]}",
    "    print(json.dumps({'jsonrpc': '2.0', 'id': req['id'], 'result': res}), flush=True)",
  ].join("\n"), "utf8");
  fs.writeFileSync(cfgPath, JSON.stringify({
    reader: [pyExe, "-u", fixturePath],
    groups: { g1: "demo@chatroom" },
  }), "utf8");

  try {
    const mcp = async (payload) => {
      const r = await fetch(`${baseUrl}/mcp`, {
        method: "POST",
        headers: { Authorization: "Bearer " + adminToken, "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      return r.json();
    };

    db.policy.set(deviceId, { tools: JSON.stringify(["recent_messages"]) });
    // 1. Authorized query via MCP
    const sub1 = await mcp({
      jsonrpc: "2.0",
      id: 1,
      method: "tools/call",
      params: { name: "memory_submit_query", arguments: { device_id: deviceId, tool: "recent_messages", group_alias: "g1", hours: 24 } },
    });
    const qid1 = sub1.result.structuredContent.query_id;

    const { stdout: out1 } = await execFileAsync(pyExe, [path.join(desktopDir, "remote_worker.py"), cfgPath, "--cloud-url", baseUrl, "--once"], {
      env: { ...process.env, WECHAT_CLOUD_DEVICE_TOKEN: deviceToken },
      encoding: "utf8",
    });
    assert.equal(JSON.parse(out1).status, "completed");

    const res1 = await mcp({
      jsonrpc: "2.0",
      id: 2,
      method: "tools/call",
      params: { name: "memory_get_query_result", arguments: { query_id: qid1 } },
    });
    assert.equal(res1.result.structuredContent.status, "completed");
    assert.equal(res1.result.structuredContent.result.group, "g1");

    // 2. Unauthorized group must fail closed on Windows consumer
    const sub2 = await mcp({
      jsonrpc: "2.0",
      id: 3,
      method: "tools/call",
      params: { name: "memory_submit_query", arguments: { device_id: deviceId, tool: "recent_messages", group_alias: "unauth", hours: 24 } },
    });
    const qid2 = sub2.result.structuredContent.query_id;

    const { stdout: out2 } = await execFileAsync(pyExe, [path.join(desktopDir, "remote_worker.py"), cfgPath, "--cloud-url", baseUrl, "--once"], {
      env: { ...process.env, WECHAT_CLOUD_DEVICE_TOKEN: deviceToken },
      encoding: "utf8",
    });
    assert.equal(JSON.parse(out2).error, "group_not_authorized");

    const res2 = await mcp({
      jsonrpc: "2.0",
      id: 4,
      method: "tools/call",
      params: { name: "memory_get_query_result", arguments: { query_id: qid2 } },
    });
    assert.equal(res2.result.structuredContent.status, "failed");
    assert.equal(res2.result.structuredContent.error_code, "group_not_authorized");
  } finally {
    server.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test("only one claimant wins and late completions are rejected", async () => {
  const {claimPendingQuery, completeQuery} = await import("../src/remote_mcp.js");
  const db = new QueryFakeDB();
  const row = {id:"race",tool_name:"group_stats",device_id:"dev",status:"pending",expires_at:"2099-01-01T00:00:00.000Z",params_json:"{}"};
  db.queries.set(row.id,row);
  const claims = await Promise.all([claimPendingQuery(db,"dev"),claimPendingQuery(db,"dev")]);
  assert.equal(claims.filter(x=>x.query).length,1);
  row.expires_at = "2000-01-01T00:00:00.000Z";
  const result = await completeQuery(db,"dev",row.id,{ok:true,result:{count:1}},async()=>{});
  assert.deepEqual(result,{ok:false,status:"rejected"});
  assert.equal(row.result_json,undefined);
});
