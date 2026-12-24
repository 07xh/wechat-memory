import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { readFileSync, readdirSync } from "node:fs";
import { handleRequest, handleScheduled, sha256Hex } from "../src/index.js";

async function loadSharedOAuth() {
  try {
    return await import("../src/shared-oauth/entry.mjs");
  } catch (err) {
    if (err?.code !== "ERR_MODULE_NOT_FOUND") throw err;
    const src = readFileSync(new URL("../src/shared-oauth/entry.mjs", import.meta.url), "utf8")
      .replace(/^import OAuthProvider from "@cloudflare\/workers-oauth-provider";\n/, "class OAuthProvider {}\n");
    return await import("data:text/javascript;base64," + Buffer.from(src, "utf8").toString("base64"));
  }
}
const { validRedirect, createUnifiedEntry } = await loadSharedOAuth();

function makeSqliteEnv(extra = {}) {
  const sqlite = new DatabaseSync(":memory:");
  const dir = new URL("../migrations/", import.meta.url);
  for (const file of readdirSync(dir).filter(f => f.endsWith(".sql")).sort()) {
    sqlite.exec(readFileSync(new URL(file, dir), "utf8"));
  }
  const db = {
    prepare(sql) {
      const s = sqlite.prepare(sql);
      return {
        bind: (...args) => ({
          first: () => s.get(...args),
          all: () => ({ results: s.all(...args) }),
          run: () => ({ meta: s.run(...args) }),
        }),
      };
    },
    batch: statements => Promise.all(statements.map(s => s.run())),
  };
  return {
    sqlite,
    env: {
      DB: db,
      ADMIN_API_TOKEN: "admin-secret-".repeat(4),
      MCP_API_TOKEN: "mcp-secret-".repeat(4),
      CORS_ORIGINS: "https://example.test",
      ...extra,
    },
  };
}

test("POST /mcp fails closed with 503 when MCP_API_TOKEN is unset even if ADMIN_API_TOKEN is set", async (t) => {
  const { sqlite, env } = makeSqliteEnv({ MCP_API_TOKEN: undefined });
  t.after(() => sqlite.close());
  const res = await handleRequest(new Request("https://example.test/mcp", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + env.ADMIN_API_TOKEN,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize" }),
  }), env);
  assert.equal(res.status, 503);
  const body = await res.json();
  assert.equal(body.error.code, "mcp_not_configured");
});

test("memory_list_devices filters revoked devices in SQL before LIMIT 50", async (t) => {
  const { sqlite, env } = makeSqliteEnv();
  t.after(() => sqlite.close());
  const now = Date.now();
  // Insert 1 older active device and 55 newer revoked devices
  sqlite.prepare(
    "INSERT INTO devices (id, name, token_hash, created_at, last_seen_at, revoked_at) VALUES (?, ?, ?, ?, ?, NULL)"
  ).run("wxd_active_oldest", "active-pc", "hash_active", new Date(now - 100_000).toISOString(), new Date(now).toISOString());
  for (let i = 0; i < 55; i += 1) {
    const ts = new Date(now - 50_000 + i * 100).toISOString();
    sqlite.prepare(
      "INSERT INTO devices (id, name, token_hash, created_at, last_seen_at, revoked_at) VALUES (?, ?, ?, ?, ?, ?)"
    ).run(`wxd_rev_${i}`, `rev-${i}`, `hash_rev_${i}`, ts, ts, ts);
  }
  const res = await handleRequest(new Request("https://example.test/mcp", {
    method: "POST",
    headers: { Authorization: "Bearer " + env.MCP_API_TOKEN, "Content-Type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0", id: 1, method: "tools/call",
      params: { name: "memory_list_devices", arguments: {} },
    }),
  }), env);
  assert.equal(res.status, 200);
  const data = (await res.json()).result.structuredContent;
  assert.equal(data.devices.length, 1);
  assert.equal(data.devices[0].id, "wxd_active_oldest");
});

test("memory_submit_query enforces group_alias regex and 20-query pending queue cap", async (t) => {
  const { sqlite, env } = makeSqliteEnv();
  t.after(() => sqlite.close());
  const now = new Date().toISOString();
  sqlite.prepare(
    "INSERT INTO devices (id, name, token_hash, created_at, last_seen_at, revoked_at) VALUES (?, ?, ?, ?, ?, NULL)"
  ).run("wxd_dev1", "pc1", "hash1", now, now);

  const callTool = async (name, args) => {
    const res = await handleRequest(new Request("https://example.test/mcp", {
      method: "POST",
      headers: { Authorization: "Bearer " + env.MCP_API_TOKEN, "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } }),
    }), env);
    return (await res.json()).result;
  };

  const badAlias = await callTool("memory_submit_query", {
    device_id: "wxd_dev1", tool: "group_stats", group_alias: "bad alias/with spaces",
  });
  assert.equal(badAlias.isError, true);

  for (let i = 0; i < 20; i += 1) {
    const ok = await callTool("memory_submit_query", {
      device_id: "wxd_dev1", tool: "group_stats", group_alias: "g1",
    });
    assert.ok(ok.structuredContent.query_id);
  }
  const overflow = await callTool("memory_submit_query", {
    device_id: "wxd_dev1", tool: "group_stats", group_alias: "g1",
  });
  assert.equal(overflow.isError, true);
  assert.match(overflow.content[0].text, /Too many pending queries/);
});

test("memory_get_query_result preserves terminal completed status after expiry and hides revoked devices", async (t) => {
  const { sqlite, env } = makeSqliteEnv();
  t.after(() => sqlite.close());
  const past = new Date(Date.now() - 60_000).toISOString();
  sqlite.prepare(
    "INSERT INTO devices (id, name, token_hash, created_at, last_seen_at, revoked_at) VALUES (?, ?, ?, ?, ?, NULL)"
  ).run("wxd_dev2", "pc2", "hash2", past, past);
  sqlite.prepare(
    "INSERT INTO remote_queries (id, device_id, tool_name, params_json, status, result_json, created_at, expires_at, completed_at) " +
    "VALUES (?, ?, 'group_stats', '{}', 'completed', '{\"total\":5}', ?, ?, ?)"
  ).run("q_00000000000000000000000000000001", "wxd_dev2", past, past, past);

  const callGet = async () => {
    const res = await handleRequest(new Request("https://example.test/mcp", {
      method: "POST",
      headers: { Authorization: "Bearer " + env.MCP_API_TOKEN, "Content-Type": "application/json" },
      body: JSON.stringify({
        jsonrpc: "2.0", id: 1, method: "tools/call",
        params: { name: "memory_get_query_result", arguments: { query_id: "q_00000000000000000000000000000001" } },
      }),
    }), env);
    return (await res.json()).result;
  };

  const expiredCompleted = await callGet();
  assert.equal(expiredCompleted.structuredContent.status, "completed");
  assert.equal(expiredCompleted.structuredContent.result, null);

  // Revoke device: query should now be hidden
  sqlite.prepare("UPDATE devices SET revoked_at = ? WHERE id = 'wxd_dev2'").run(new Date().toISOString());
  const hidden = await callGet();
  assert.equal(hidden.isError, true);
  assert.match(hidden.content[0].text, /Query not found/);
});

test("readJson rejects oversized chunked stream without Content-Length with 413", async (t) => {
  const { sqlite, env } = makeSqliteEnv();
  t.after(() => sqlite.close());
  const bigChunk = new TextEncoder().encode("a".repeat(10_000));
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(bigChunk);
      controller.close();
    },
  });
  const res = await handleRequest(new Request("https://example.test/v1/admin/pairing-codes", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + env.ADMIN_API_TOKEN,
      "Content-Type": "application/json",
    },
    body: stream,
    duplex: "half",
  }), env);
  assert.equal(res.status, 413);
});

test("handleScheduled prunes expired console sessions and old pairing codes", async (t) => {
  const { sqlite, env } = makeSqliteEnv();
  t.after(() => sqlite.close());
  sqlite.prepare("INSERT INTO wm_console_auth VALUES ('old_digest', 'session', NULL, 1)").run();
  const oldIso = new Date(Date.now() - 10 * 86400 * 1000).toISOString();
  sqlite.prepare("INSERT INTO pairing_codes (id, code_hash, created_at, expires_at, created_by) VALUES ('pc1', 'h1', ?, ?, 'owner')").run(oldIso, oldIso);
  await handleScheduled({}, env);
  assert.equal(sqlite.prepare("SELECT COUNT(*) AS c FROM wm_console_auth").get().c, 0);
  assert.equal(sqlite.prepare("SELECT COUNT(*) AS c FROM pairing_codes").get().c, 0);
});

test("shared-oauth validRedirect enforces strict HTTPS and loopback rules", () => {
  assert.equal(validRedirect("https://claude.ai/api/mcp/auth_callback"), true);
  assert.equal(validRedirect("http://127.0.0.1:8787/callback"), true);
  assert.equal(validRedirect("http://localhost:3000/cb"), true);
  assert.equal(validRedirect("http://[::1]:3000/cb"), true);

  assert.equal(validRedirect("http://example.com/cb"), false);
  assert.equal(validRedirect("https://1.2.3.4/cb"), false);
  assert.equal(validRedirect("https://app.local/cb"), false);
  assert.equal(validRedirect("https://example.com:8443/cb"), false);
  assert.equal(validRedirect("https://user:pass@example.com/cb"), false);
  assert.equal(validRedirect("https://example.com/cb#frag"), false);
  assert.equal(validRedirect("javascript:alert(1)"), false);
});

test("shared-oauth createUnifiedEntry enforces pairing window, direct token bypass, and consent flow", async () => {
  const origin = "https://wechat.0701000.xyz";
  const pairingCode = "A".repeat(40);
  const pairingHash = await sha256Hex(pairingCode);
  const futureUntil = String(Math.floor(Date.now() / 1000) + 600);
  const legacyCalls = [];
  const apiCalls = [];

  class MockProvider {
    constructor(opts) {
      this.opts = opts;
    }
    async fetch(request, env, ctx) {
      const url = new URL(request.url);
      if (url.pathname === "/authorize") {
        const fakeAuthReq = {
          clientId: "client-1",
          redirectUri: "https://claude.ai/api/mcp/auth_callback",
          responseType: "code",
          codeChallengeMethod: "S256",
          codeChallenge: "B".repeat(43),
          state: "xyz",
          scope: ["wechat:read"],
        };
        const helpers = {
          parseAuthRequest: async () => fakeAuthReq,
          describeConsent: async () => ({ clientName: "Claude", clientDomain: "claude.ai", redirectIsLoopback: false }),
          beginConsent: async () => ({ handle: "h123", headers: {} }),
          approveConsent: async (_req, handle) => {
            if (handle !== "h123") throw new Error("bad handle");
            return { request: fakeAuthReq, headers: {} };
          },
          completeAuthorization: async () => ({ redirectTo: "https://claude.ai/api/mcp/auth_callback?code=ok&state=xyz" }),
        };
        return this.opts.defaultHandler.fetch(request, { ...env, OAUTH_PROVIDER: helpers }, ctx);
      }
      return this.opts.apiHandler.fetch(request, env, {
        props: { owner: true, callbackOrigin: "https://claude.ai" },
        auth: { scope: ["wechat:read"] },
      });
    }
  }

  const entry = createUnifiedEntry({
    cfg: {
      origin, scope: "wechat:read", title: "WeChat Memory", description: "Read-only",
      owner: "owner", kv: "UNIFIED_OAUTH_KV", hash: "MCP_PAIR_SHA256", until: "MCP_PAIR_UNTIL", token: "MCP_API_TOKEN",
    },
    legacy: {
      async fetch(req) {
        legacyCalls.push(new URL(req.url).pathname);
        return new Response("legacy-ok", { status: 200 });
      },
    },
    api: async (req) => {
      apiCalls.push(new URL(req.url).pathname);
      return new Response("api-ok", { status: 200 });
    },
    Provider: MockProvider,
  });

  const baseEnv = {
    UNIFIED_OAUTH_KV: {},
    MCP_API_TOKEN: "direct-mcp-token-123456",
    MCP_PAIR_SHA256: pairingHash,
    MCP_PAIR_UNTIL: futureUntil,
  };

  // 1. Direct MCP_API_TOKEN bypasses OAuth to legacy
  const direct = await entry.fetch(new Request(origin + "/mcp", {
    method: "POST",
    headers: { Authorization: "Bearer " + baseEnv.MCP_API_TOKEN },
  }), baseEnv, {});
  assert.equal(direct.status, 200);
  assert.equal(await direct.text(), "legacy-ok");

  // 2. Closed pairing window blocks /authorize and /register with 403
  const closed = await entry.fetch(new Request(origin + "/authorize"), { ...baseEnv, MCP_PAIR_UNTIL: "1" }, {});
  assert.equal(closed.status, 403);

  // 3. Missing KV fails closed with 503
  const noKv = await entry.fetch(new Request(origin + "/authorize"), { ...baseEnv, UNIFIED_OAUTH_KV: undefined }, {});
  assert.equal(noKv.status, 503);

  // 4. GET /authorize renders consent page with strict CSP
  const consent = await entry.fetch(new Request(origin + "/authorize"), baseEnv, {});
  assert.equal(consent.status, 200);
  assert.match(consent.headers.get("content-security-policy"), /default-src 'none'/);
  assert.match(await consent.text(), /WeChat Memory/);

  // 5. POST /authorize rejects wrong Origin and wrong pairing code
  const badOrigin = await entry.fetch(new Request(origin + "/authorize", {
    method: "POST",
    headers: { Origin: "https://evil.example", "Content-Type": "application/x-www-form-urlencoded" },
    body: `handle=h123&code=${pairingCode}`,
  }), baseEnv, {});
  assert.equal(badOrigin.status, 403);

  const badCode = await entry.fetch(new Request(origin + "/authorize", {
    method: "POST",
    headers: { Origin: origin, "Content-Type": "application/x-www-form-urlencoded" },
    body: `handle=h123&code=${"Z".repeat(40)}`,
  }), baseEnv, {});
  assert.equal(badCode.status, 403);

  // 6. Valid POST /authorize returns 303 redirect to approved callback
  const okPost = await entry.fetch(new Request(origin + "/authorize", {
    method: "POST",
    headers: { Origin: origin, "Content-Type": "application/x-www-form-urlencoded" },
    body: `handle=h123&code=${pairingCode}`,
  }), baseEnv, {});
  assert.equal(okPost.status, 303);
  assert.equal(okPost.headers.get("location"), "https://claude.ai/api/mcp/auth_callback?code=ok&state=xyz");

  // 7. OAuth API handler enforces callbackOrigin / gemini.google.com CORS allowlist
  const badApiOrigin = await entry.fetch(new Request(origin + "/mcp", {
    method: "POST",
    headers: { Origin: "https://evil.example" },
  }), baseEnv, {});
  assert.equal(badApiOrigin.status, 403);

  const okApiOrigin = await entry.fetch(new Request(origin + "/mcp", {
    method: "POST",
    headers: { Origin: "https://claude.ai" },
  }), baseEnv, {});
  assert.equal(okApiOrigin.status, 200);
  assert.equal(okApiOrigin.headers.get("access-control-allow-origin"), "https://claude.ai");
});
