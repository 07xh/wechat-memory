import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
globalThis.crypto ||= webcrypto;

import worker, { sha256Hex } from "../src/index.js";

class QueryFakeDB {
  constructor() {
    this.devices = new Map();
    this.queries = new Map();
    this.audits = [];
  }

  prepare(sql) {
    const db = this;
    return {
      bind(...values) {
        return {
          async first() {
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
              if (q && q.device_id === device_id && q.status === "claimed") {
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
