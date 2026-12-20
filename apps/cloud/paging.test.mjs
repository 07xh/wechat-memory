import test from "node:test";
import assert from "node:assert/strict";
import {handleMcpRpc, mcpToolDefinitions} from "./src/remote_mcp.js";

test("continuation reaches device and invalid cursors are rejected", async () => {
  const schema = mcpToolDefinitions().find(t => t.name === "memory_submit_query").inputSchema;
  assert.equal(schema.properties.cursor.type,"string");
  const inserts = [];
  const db = {prepare: sql => ({bind: (...args) => ({
    first: async () => sql.includes("wm_query_policy") ?
      {tools: JSON.stringify(["recent_messages","group_stats"])} : {id:"demo"},
    run: async () => inserts.push(JSON.parse(args[3]))
  })})};
  const call = async (cursor, tool="recent_messages") => (await handleMcpRpc(db,
    {jsonrpc:"2.0",id:1,method:"tools/call",params:{name:"memory_submit_query",
      arguments:{device_id:"demo",group_alias:"g1",tool,cursor}}}, async () => {})).payload.result;
  const cursor = "1800000000.30.5.90";
  assert.equal((await call(cursor)).structuredContent.status,"pending");
  assert.equal(inserts[0].cursor,cursor);
  assert.ok((await call("bad")).isError);
  assert.ok((await call(cursor,"group_stats")).isError);
  assert.equal(inserts.length,1);
});
