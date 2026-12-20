import assert from "node:assert/strict";
import test from "node:test";
import { DatabaseSync } from "node:sqlite";
import worker, { sha256Hex } from "../src/index.js";
import { handleMcpRpc, claimPendingQuery, completeQuery } from "../src/remote_mcp.js";

function fixture(t) {
  const sql = new DatabaseSync(":memory:");
  t.after(() => sql.close());
  sql.exec(`
    CREATE TABLE devices(id TEXT PRIMARY KEY, token_hash TEXT, name TEXT, created_at TEXT, last_seen_at TEXT, revoked_at TEXT);
    CREATE TABLE wm_query_policy(device_id TEXT PRIMARY KEY, tools TEXT);
    CREATE TABLE audit_events(id,actor_type,actor_id,action,target_type,target_id,details_json,created_at);
    CREATE TABLE wm_group_names(device_id TEXT, names_json TEXT, updated_at TEXT);
    CREATE TABLE remote_queries(id TEXT PRIMARY KEY, device_id TEXT, tool_name TEXT, params_json TEXT,
      status TEXT, created_at TEXT, expires_at TEXT, claimed_at TEXT, result_json TEXT, error_code TEXT, completed_at TEXT);
    INSERT INTO devices(id) VALUES ('demo');
    INSERT INTO wm_group_names VALUES ('demo','[{"alias":"g1","name":"Example"}]',NULL);
  `);
  return {
    sql, writes: 0,
    prepare(query) {
      const statement = sql.prepare(query);
      return { bind: (...args) => ({
        first: () => statement.get(...args),
        all: () => ({ results: statement.all(...args) }),
        run: () => {
          this.writes++;
          return { meta: statement.run(...args) };
        },
      }) };
    },
  };
}

test("fresh heartbeat avoids idle writes and still checks enrollment", async t => {
  const db = fixture(t);
  const token = "synthetic".repeat(6);
  db.sql.prepare("UPDATE devices SET token_hash=?").run(await sha256Hex(token));
  const claim = () => worker.fetch(new Request("https://memory.example/v1/devices/me/queries/claim", {
    method: "POST", headers: {Authorization: "Bearer " + token, "Content-Type":"application/json"}, body: "{}",
  }), { DB: db });
  for (let i=0; i<10; i++) {
    const response = await claim();
    assert.equal(response.status, 200);
    assert.equal((await response.json()).query, null);
  }
  assert.equal(db.writes, 1);
  db.sql.exec("UPDATE devices SET revoked_at='revoked'");
  assert.equal((await claim()).status, 401);
});

test("expire abandoned jobs without touching another device", async t => {
  const db = fixture(t);
  db.sql.exec("INSERT INTO remote_queries(id,device_id,status,expires_at,params_json) VALUES ('a','demo','claimed','2000','{}'),('b','other','pending','2000','{}')");
  assert.equal((await claimPendingQuery(db,"demo")).query,null);
  assert.deepEqual(db.sql.prepare("SELECT status FROM remote_queries ORDER BY id").all().map(r=>r.status),["expired","pending"]);
  assert.equal(db.writes,1);
});

test("MCP handshake, directory and single-consumer statistics round trip", async t => {
  const db = fixture(t);
  const audit = async () => {};
  const rpc = async (method, params={}) => (await handleMcpRpc(db,{id:1,jsonrpc:"2.0",method,params},audit)).payload.result;
  const call = async (name,args={}) => (await rpc("tools/call",{name,arguments:args})).structuredContent;
  assert.ok((await rpc("initialize")).capabilities.tools);
  assert.equal((await rpc("tools/list")).tools.length,6);
  assert.equal((await call("memory_list_groups")).groups_by_device.demo[0].alias,"g1");
  const {query_id} = await call("memory_submit_query",{tool:"group_stats",device_id:"demo",group_alias:"g1",hours:1});
  const claims = await Promise.all([claimPendingQuery(db,"demo"),claimPendingQuery(db,"demo")]);
  assert.deepEqual(claims.filter(r=>r.query).map(r=>r.query.id),[query_id]);
  await completeQuery(db,"demo",query_id,{ok:true,result:{count:3}},audit);
  const results = await Promise.all([call("memory_get_query_result",{query_id}), call("memory_get_query_result",{query_id})]);
  assert.deepEqual(results.filter(r=>r.result).map(r=>r.result.count),[3]);
  assert.equal(db.sql.prepare("SELECT result_json FROM remote_queries").get().result_json,null);
});

test("policy change purges disabled queries and preserves permitted statistics", async t => {
  const db = fixture(t);
  db.sql.exec(`INSERT INTO remote_queries(id,device_id,tool_name,status,params_json,result_json) VALUES
    ('a','demo','recent_messages','completed','{}','{"items":[]}'),
    ('b','demo','search_messages','claimed','{"keyword":"test"}',NULL),
    ('c','demo','group_stats','pending','{}',NULL)`);
  const token = "synthetic".repeat(6);
  const response = await worker.fetch(new Request("https://memory.example/v1/admin/query-policy?device=demo", {
    method: "POST", headers: {Authorization: "Bearer " + token, "Content-Type":"application/json"},
    body: JSON.stringify({tools:["group_stats"]}),
  }), { DB: db, ADMIN_API_TOKEN: token });
  assert.equal(response.status,200);
  const rows = db.sql.prepare("SELECT * FROM remote_queries ORDER BY id").all();
  assert.deepEqual(rows.map(r=>r.status),["cancelled","cancelled","pending"]);
  assert.equal(rows[0].result_json,null);
  assert.equal(rows[1].params_json,"{}");
});

test("invalid query arguments never queue work", async t => {
  const db = fixture(t);
  for (const hours of [0,169,1.5,"24"]) {
    const reply = await handleMcpRpc(db,{jsonrpc:"2.0",id:1,method:"tools/call",
      params:{name:"memory_submit_query",arguments:{device_id:"demo",group_alias:"g1",tool:"group_stats",hours}}}, async()=>{});
    assert.equal(reply.payload.result.isError,true);
  }
  assert.equal(db.writes,0);
});
