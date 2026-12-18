import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { readFileSync, readdirSync } from "node:fs";
import { handleRequest } from "../src/index.js";

test("pairing and remote queries work with the migrated SQLite schema", async t => {
  const db = new DatabaseSync(":memory:");
  t.after(() => db.close());
  const dir = new URL("../migrations/", import.meta.url);
  for (const file of readdirSync(dir).filter(f => f.endsWith(".sql")).sort()) {
    db.exec(readFileSync(new URL(file, dir), "utf8"));
  }
  const origin = "https://example.test";
  const env = {
    ADMIN_API_TOKEN: "test-only-".repeat(5), CORS_ORIGINS: origin,
    DB: {
      prepare(sql) {
        const s = db.prepare(sql);
        return { bind: (...args) => ({
          first: () => s.get(...args),
          all: () => ({ results: s.all(...args) }),
          run: () => ({ meta: s.run(...args) }),
        }) };
      },
      batch: statements => Promise.all(statements.map(s => s.run())),
    },
  };
  async function post(path, body, token = env.ADMIN_API_TOKEN, method = "POST") {
    const res = await handleRequest(new Request(origin + path, {
      method, body: JSON.stringify(body),
      headers: { Origin: origin, Authorization: "Bearer " + token, "Content-Type": "application/json" },
    }), env);
    const data = await res.json();
    assert.ok(res.ok, JSON.stringify(data.error));
    return data;
  }
  async function call(name, args = {}) {
    const { result } = await post("/mcp", {
      jsonrpc: "2.0", method: "tools/call", id: 1, params: { name, arguments: args },
    });
    assert.ok(result.structuredContent, JSON.stringify(result.content));
    return result.structuredContent;
  }
  const { pairingCode } = await post("/v1/admin/pairing-codes", {});
  const { device, deviceToken } = await post("/v1/devices/pair", { pairingCode, deviceName: "demo" });
  assert.deepEqual((await call("memory_sync_overview")).runs, []);
  const runs = "/v1/devices/me/sync-runs";
  const { syncRun } = await post(runs, { clientVersion: "desktop-dev" }, deviceToken);
  await post(runs + "/" + syncRun.id, { status: "failed", errorCode: "local_partial" }, deviceToken, "PATCH");
  const [latest] = (await call("memory_sync_overview")).runs;
  assert.equal(latest.error_code, "local_partial");
  assert.equal(latest.client_version, "desktop-dev");
  const submit = () => call("memory_submit_query", {
    device_id: device.id, group_alias: "demo-group", tool: "group_stats",
  });
  const policy = "/v1/admin/query-policy?device=" + device.id;
  assert.deepEqual((await post(policy, {tools: []})).tools, []);
  await assert.rejects(submit);
  await assert.rejects(post(policy, {tools: ["list_resources"]}));
  await assert.rejects(post(policy, {tools: ["group_stats"]}, deviceToken));
  await post(policy, {tools: ["group_stats"]});
  const { query_id, expires_at } = await submit();
  assert.ok(Date.parse(expires_at) - Date.now() > 110000);
  const base = "/v1/devices/me/queries/";
  assert.equal((await post(base + "claim", {}, deviceToken)).query.id, query_id);
  assert.ok((await post(base + query_id + "/complete", { ok: true, result: { count: 2 } }, deviceToken)).ok);
  assert.equal((await call("memory_get_query_result", { query_id })).status, "completed");
  assert.ok((await call("memory_cancel_query", { query_id: (await submit()).query_id })).cancelled);
  const running = await submit();
  assert.equal((await post(base + "claim", {}, deviceToken)).query.id, running.query_id);
  const waiting = await submit();
  db.prepare("UPDATE remote_queries SET expires_at = ? WHERE id IN (?, ?)").run(
    "2001-01-01T00:00:00.000Z", running.query_id, waiting.query_id);
  assert.equal((await call("memory_cancel_query", { query_id: waiting.query_id })).cancelled, false);
  assert.equal((await post(base + "claim", {}, deviceToken)).query, null);
  for (const [query, reason] of [[running, "execution_timeout"], [waiting, "claim_timeout"]]) {
    const result = await call("memory_get_query_result", { query_id: query.query_id });
    assert.equal(result.status, "expired");
    assert.equal(result.error_code, reason);
    assert.equal(result.result, null);
  }
  const revoked = await submit();
  assert.equal((await post(base + "claim", {}, deviceToken)).query.id, revoked.query_id);
  await post(policy, {tools: []});
  await post(base + revoked.query_id + "/complete", {ok: true, result: {text: "discard"}}, deviceToken);
  assert.equal(db.prepare("SELECT result_json FROM remote_queries WHERE id=?").get(revoked.query_id).result_json, null);
  assert.equal(db.prepare("SELECT count(*) AS n FROM audit_events WHERE details_json LIKE '%demo-group%'").get().n, 0);
});
