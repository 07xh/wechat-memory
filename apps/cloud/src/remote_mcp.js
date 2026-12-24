/**
 * Remote MCP (JSON-RPC 2.0, 2025-03-26) & isolated read-only query relay.
 * Compatible with ChatGPT, Gemini, Claude, Antigravity and standard MCP clients.
 * Remote queries NEVER advance sync cursors, mutate Dida365 tasks, or widen local group authorization.
 */

const PROTOCOL = "2025-03-26";
export const ALLOWED_REMOTE_TOOLS = new Set(["search_messages", "group_stats", "recent_messages"]);
const MAX_QUERY_TTL_SECONDS = 120;
const MAX_RESULT_BYTES = 7 * 1024;
const RETENTION_MS = 60 * 60 * 1000;

function remoteError(status, code, message) {
  const err = new Error(message);
  err.status = status;
  err.code = code;
  return err;
}

export function mcpToolDefinitions() {
  const ro = { readOnlyHint: true, destructiveHint: false, idempotentHint: true };
  return [
    {
      name: "memory_list_devices",
      description: "List enrolled local WeChat Memory devices and their online/sync status.",
      annotations: ro,
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
    },
    {
      name: "memory_list_groups",
      description: "List synced authorized group aliases and display names (no chatroom IDs or messages). Call this before memory_submit_query when the user names a group.",
      annotations: ro,
      inputSchema: {
        type: "object",
        properties: { device_id: { type: "string", description: "Optional device ID filter." } },
        additionalProperties: false,
      },
    },
    {
      name: "memory_sync_overview",
      description: "Inspect recent sync runs and per-group names, status, candidates and review counts. Counts are not confirmed Dida writes. Null groups means no report.",
      annotations: ro,
      inputSchema: {
        type: "object",
        properties: { device_id: { type: "string", minLength: 1 }, limit: { type: "integer", minimum: 1, maximum: 50, default: 10 } },
        additionalProperties: false,
      },
    },
    {
      name: "memory_submit_query",
      description: "Read one page. Repeat with identical arguments and cursor=result.next_cursor until null, even on empty pages. Restart if the window changes.",
      annotations: { readOnlyHint: true, destructiveHint: false },
      inputSchema: {
        type: "object",
        required: ["device_id", "tool", "group_alias"],
        properties: {
          device_id: { type: "string" },
          tool: { type: "string", enum: ["search_messages", "group_stats", "recent_messages"] },
          group_alias: { type: "string", minLength: 1, maxLength: 64, description: "Authorized group alias (e.g. g1, g2). Call memory_list_groups first to map a group name to its alias." },
          keyword: { type: "string", maxLength: 128 },
          cursor: { type: "string", maxLength: 64, description: "Continuation from previous result" },
          hours: { type: "integer", minimum: 1, maximum: 168, default: 24 },
          ttl_seconds: { type: "integer", minimum: 10, maximum: MAX_QUERY_TTL_SECONDS, description: "Defaults to 120 seconds for group_stats and 45 for other tools." },
        },
        additionalProperties: false,
      },
    },
    {
      name: "memory_get_query_result",
      description: "Poll status and minimal result of a previously submitted remote query.",
      annotations: ro,
      inputSchema: {
        type: "object",
        required: ["query_id"],
        properties: { query_id: { type: "string" } },
        additionalProperties: false,
      },
    },
    {
      name: "memory_cancel_query",
      description: "Cancel a pending remote query before the device fulfills it.",
      annotations: { readOnlyHint: false, destructiveHint: false },
      inputSchema: {
        type: "object",
        required: ["query_id"],
        properties: { query_id: { type: "string" } },
        additionalProperties: false,
      },
    },
  ];
}

export async function handleMcpRpc(db, body, auditFn) {
  if (!body || body.jsonrpc !== "2.0" || typeof body.method !== "string") {
    return { status: 400, payload: { jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid JSON-RPC request" } } };
  }
  const id = body.id ?? null;
  const ok = (result) => ({ status: 200, payload: { jsonrpc: "2.0", id, result } });
  const err = (code, message) => ({ status: 200, payload: { jsonrpc: "2.0", id, error: { code, message } } });

  if (body.method === "initialize") {
    return ok({
      protocolVersion: PROTOCOL,
      capabilities: { tools: {} },
      serverInfo: { name: "wechat-memory-cloud", version: "0.4.0" },
    });
  }
  if (body.method === "notifications/initialized" || (body.method.startsWith("notifications/") && body.id === undefined)) {
    return { status: 202, payload: null };
  }
  if (body.method === "ping") {
    return ok({});
  }
  if (body.method === "tools/list") {
    return ok({ tools: mcpToolDefinitions() });
  }
  if (body.method !== "tools/call") {
    return err(-32601, `Method not found: ${body.method}`);
  }

  const name = body.params?.name;
  const args = body.params?.arguments || {};
  const nowIso = new Date().toISOString();

  try {
    let data;
    if (name === "memory_list_devices") {
      const { results } = await db.prepare(
        "SELECT id, name, created_at, last_seen_at, revoked_at FROM devices WHERE revoked_at IS NULL ORDER BY created_at DESC LIMIT 50"
      ).bind().all();
      data = { devices: results || [] };
    } else if (name === "memory_list_groups") {
      const deviceId = typeof args.device_id === "string" ? args.device_id.trim() : "";
      const query = deviceId
        ? db.prepare(
            "SELECT wm_group_names.device_id, wm_group_names.names_json, wm_group_names.updated_at " +
            "FROM wm_group_names JOIN devices ON devices.id = wm_group_names.device_id " +
            "WHERE devices.revoked_at IS NULL AND wm_group_names.device_id = ? LIMIT 1"
          ).bind(deviceId)
        : db.prepare(
            "SELECT wm_group_names.device_id, wm_group_names.names_json, wm_group_names.updated_at " +
            "FROM wm_group_names JOIN devices ON devices.id = wm_group_names.device_id " +
            "WHERE devices.revoked_at IS NULL LIMIT 100"
          ).bind();
      const { results } = await query.all();
      const directory = Object.fromEntries(
        (results || []).map((r) => {
          let groups = [];
          try {
            const parsed = JSON.parse(r.names_json);
            if (Array.isArray(parsed)) {
              groups = parsed
                .filter((g) => g && typeof g.alias === "string" && typeof g.name === "string")
                .map((g) => ({ alias: g.alias, name: g.name }));
            }
          } catch {}
          return [r.device_id, groups];
        })
      );
      data = deviceId ? { device_id: deviceId, groups: directory[deviceId] || [] } : { groups_by_device: directory };
    } else if (name === "memory_sync_overview") {
      const limit = args.limit === undefined ? 10 : args.limit;
      if (!Number.isInteger(limit) || limit < 1 || limit > 50) throw new Error("Invalid limit");
      const device = args.device_id;
      if (device !== undefined && (typeof device !== "string" || !device.trim())) throw new Error("Invalid device_id");
      const { results } = await db.prepare(
        "SELECT r.id,r.device_id,r.status,r.started_at,r.finished_at,r.client_version,r.error_code,n.names_json," +
        "(SELECT details_json FROM audit_events WHERE target_id=r.id AND action='sync.finished' LIMIT 1) AS report " +
        "FROM sync_runs r JOIN devices d ON d.id=r.device_id LEFT JOIN wm_group_names n ON n.device_id=r.device_id " +
        "WHERE d.revoked_at IS NULL AND (? IS NULL OR r.device_id=?) ORDER BY r.started_at DESC LIMIT ?"
      ).bind(device ?? null, device ?? null, limit).all();
      data = { runs: (results || []).map(({ names_json, report, ...run }) => {
        const names = new Map();
        try {
          for (const g of JSON.parse(names_json || "[]")) names.set(g.alias, g.name);
        } catch {}
        let groups = null;
        try {
          groups = JSON.parse(report).groups.map(({ alias, status, candidates, review }) =>
            ({ alias, name: names.get(alias) ?? null, status, candidates, review }));
        } catch {}
        return { ...run, groups };
      }) };
    } else if (name === "memory_submit_query") {
      if (!ALLOWED_REMOTE_TOOLS.has(args.tool)) {
        throw new Error("Unsupported remote query tool");
      }
      const groupAlias = String(args.group_alias || "").trim();
      const deviceId = String(args.device_id || "").trim();
      if (!deviceId || !/^[a-zA-Z0-9_-]{1,64}$/.test(groupAlias)) {
        throw new Error("Invalid device_id or group_alias");
      }
      const dev = await db.prepare("SELECT id FROM devices WHERE id = ? AND revoked_at IS NULL").bind(deviceId).first();
      if (!dev) throw new Error("Device not found or revoked");

      if (!(await remotePolicy(db,deviceId)).includes(args.tool)) throw new Error("该工具已关闭，请先在远程查询页开启");
      const activeRow = await db.prepare(
        "SELECT COUNT(*) AS cnt FROM remote_queries WHERE device_id = ? AND status IN ('pending', 'claimed') AND expires_at > ?"
      ).bind(deviceId, nowIso).first();
      if ((activeRow?.cnt ?? 0) >= 20) {
        throw new Error("Too many pending queries for this device");
      }
      if (args.hours !== undefined && (!Number.isInteger(args.hours) || args.hours < 1 || args.hours > 168)) {
        throw new Error("Invalid hours");
      }
      if (args.tool === "search_messages" && (typeof args.keyword !== "string" || !args.keyword.trim() || args.keyword.length > 128)) {
        throw new Error("Invalid keyword");
      }
      const ttl = args.ttl_seconds ?? (args.tool === "group_stats" ? MAX_QUERY_TTL_SECONDS : 45);
      if (!Number.isInteger(ttl) || ttl < 10 || ttl > MAX_QUERY_TTL_SECONDS) {
        throw new Error("Invalid ttl_seconds");
      }
      const qid = "q_" + crypto.randomUUID().replace(/-/g, "");
      const expiresAt = new Date(Date.now() + ttl * 1000).toISOString();
      if (args.cursor !== undefined && (args.tool === "group_stats" || typeof args.cursor !== "string" ||
          !/^\d{1,12}\.\d{1,10}\.\d{1,2}\.(-1|\d{1,10})$/.test(args.cursor))) {
        throw new Error("Invalid cursor");
      }
      const params = {
        ...(args.cursor === undefined ? {} : {cursor: args.cursor}),
        group_alias: groupAlias,
        keyword: args.tool === "search_messages" ? args.keyword.trim() : "",
        hours: Math.min(168, Math.max(1, Number(args.hours || 24))),
      };
      await db.prepare(
        "INSERT INTO remote_queries (id, device_id, tool_name, params_json, status, created_at, expires_at) VALUES (?, ?, ?, ?, 'pending', ?, ?)"
      ).bind(qid, deviceId, args.tool, JSON.stringify(params), nowIso, expiresAt).run();
      await auditFn(db, "admin", "remote_client", "remote_query.submitted", "query", qid, {
        deviceId, tool: args.tool,
      });
      data = { query_id: qid, status: "pending", expires_at: expiresAt };
    } else if (name === "memory_get_query_result") {
      const qid = String(args.query_id || "").trim();
      const row = await db.prepare(
        "SELECT q.id, q.device_id, q.tool_name, q.status, q.result_json, q.error_code, q.created_at, q.expires_at, q.completed_at, d.revoked_at " +
        "FROM remote_queries q LEFT JOIN devices d ON d.id = q.device_id WHERE q.id = ?"
      ).bind(qid).first();
      if (!row || row.revoked_at) throw new Error("Query not found");
      let status = row.status;
      if (row.expires_at <= nowIso) {
        if (status === "pending" || status === "claimed") {
          status = "expired";
        }
        await db.prepare(
          "UPDATE remote_queries SET status = CASE WHEN status IN ('pending', 'claimed') THEN 'expired' ELSE status END, params_json = '{}', result_json = NULL WHERE id = ?"
        ).bind(qid).run();
      }
      let parsedResult = null;
      if (status === "completed" && row.result_json && row.expires_at > nowIso) {
        // Concurrent pollers must not both consume a single-use result.
        const consumed = await db.prepare(
          "UPDATE remote_queries SET params_json = '{}', result_json = NULL " +
          "WHERE id = ? AND status = 'completed' AND result_json IS NOT NULL AND expires_at > ? " +
          "AND EXISTS (SELECT 1 FROM devices WHERE devices.id = remote_queries.device_id AND revoked_at IS NULL)"
        ).bind(qid, new Date().toISOString()).run();
        if (consumed?.meta?.changes === 1) parsedResult = JSON.parse(row.result_json);
      }
      data = {
        query_id: row.id,
        status,
        tool: row.tool_name,
        error_code: row.error_code || null,
        result: parsedResult,
        completed_at: row.completed_at || null,
      };
    } else if (name === "memory_cancel_query") {
      const qid = String(args.query_id || "").trim();
      if (!/^q_[0-9a-f]{32}$/.test(qid)) throw new Error("Invalid query_id");
      const res = await db.prepare(
        "UPDATE remote_queries SET status = 'cancelled', params_json = '{}', result_json = NULL, completed_at = ? WHERE id = ? AND status IN ('pending', 'claimed') AND expires_at > ?"
      ).bind(nowIso, qid, nowIso).run();
      const cancelled = (res?.meta?.changes ?? 0) === 1;
      if (cancelled) {
        await auditFn(db, "admin", "remote_client", "remote_query.cancelled", "query", qid, { cancelled });
      }
      data = { query_id: qid, cancelled };
    } else {
      throw new Error(`Unknown tool: ${name}`);
    }
    return ok({
      content: [{ type: "text", text: JSON.stringify(data) }],
      structuredContent: data,
    });
  } catch (e) {
    return ok({
      isError: true,
      content: [{ type: "text", text: String(e.message || e) }],
    });
  }
}

export async function claimPendingQuery(db, deviceId) {
  const nowIso = new Date().toISOString();
  // Avoid a write statement on every idle poll. Check both unfinished states
  // so expiry still clears abandoned claimed queries when no work is queued.
  const first = await db.prepare(
    "SELECT pending.*, expiry.stale FROM " +
    "(SELECT EXISTS(SELECT 1 FROM remote_queries WHERE device_id=? AND status IN ('pending','claimed') AND expires_at<=?) AS stale) AS expiry " +
    "LEFT JOIN (SELECT id, tool_name, params_json, expires_at FROM remote_queries WHERE device_id=? AND status='pending' AND expires_at>? ORDER BY created_at, id LIMIT 1) AS pending ON 1=1"
  ).bind(deviceId, nowIso, deviceId, nowIso).first();
  if (first?.stale) {
    await db.prepare(
      "UPDATE remote_queries SET status = 'expired', params_json = '{}', result_json = NULL, error_code = CASE WHEN status = 'pending' THEN 'claim_timeout' ELSE 'execution_timeout' END WHERE device_id = ? AND status IN ('pending', 'claimed') AND expires_at <= ?"
    ).bind(deviceId, nowIso).run();
  }
  let row = first?.id ? first : null;
  const allowedTools = row ? await remotePolicy(db, deviceId) : [];
  for (let attempts = 0; row && attempts < 10; attempts += 1) {
    if (!allowedTools.includes(row.tool_name)) {
      await db.prepare(
        "UPDATE remote_queries SET status = 'cancelled', params_json = '{}', result_json = NULL, error_code = 'disabled', completed_at = ? WHERE id = ? AND status = 'pending'"
      ).bind(nowIso, row.id).run();
      row = await db.prepare(
        "SELECT id, tool_name, params_json, expires_at FROM remote_queries WHERE device_id = ? AND status = 'pending' AND expires_at > ? ORDER BY created_at, id LIMIT 1"
      ).bind(deviceId, nowIso).first();
      continue;
    }
    const claim = await db.prepare(
      "UPDATE remote_queries SET status = 'claimed', claimed_at = ? WHERE id = ? AND status = 'pending' AND expires_at > ?"
    ).bind(nowIso, row.id, new Date().toISOString()).run();
    if (claim?.meta?.changes !== 1) return { query: null };
    return {
      query: {
        id: row.id,
        tool: row.tool_name,
        params: JSON.parse(row.params_json),
        expires_at: row.expires_at,
      },
    };
  }
  return { query: null };
}

export async function completeQuery(db, deviceId, queryId, body, auditFn) {
  const nowIso = new Date().toISOString();
  if (!body || typeof body !== "object" || Array.isArray(body) || typeof body.ok !== "boolean") {
    throw remoteError(400, "invalid_completion_payload", "Completion payload must include boolean ok.");
  }
  const allowedKeys = new Set(["ok", "result", "errorCode"]);
  if (Object.keys(body).some((k) => !allowedKeys.has(k))) {
    throw remoteError(400, "invalid_completion_payload", "Completion payload contains unexpected fields.");
  }
  const pending = await db.prepare("SELECT tool_name FROM remote_queries WHERE device_id=? AND id=?").bind(deviceId, queryId).first();
  if (!pending) {
    return { ok: false, status: "rejected" };
  }
  if (!(await remotePolicy(db, deviceId)).includes(pending.tool_name)) {
    body = { ok: false, errorCode: "disabled" };
  }
  const status = body.ok ? "completed" : "failed";
  const serialized = body.ok && body.result !== undefined ? JSON.stringify(body.result) : null;
  if (serialized && new TextEncoder().encode(serialized).byteLength > MAX_RESULT_BYTES) {
    throw remoteError(413, "result_too_large", "The remote query result exceeds the allowed size.");
  }
  let errCode = null;
  if (!body.ok && body.errorCode !== undefined && body.errorCode !== null) {
    if (typeof body.errorCode !== "string" || !/^[a-z0-9][a-z0-9_-]{0,63}$/i.test(body.errorCode)) {
      throw remoteError(400, "invalid_error_code", "errorCode must be a short machine-readable code.");
    }
    errCode = body.errorCode.slice(0, 64);
  }
  const res = await db.prepare(
    "UPDATE remote_queries SET status = ?, params_json = '{}', result_json = ?, error_code = ?, completed_at = ? WHERE id = ? AND device_id = ? AND status = 'claimed' AND expires_at > ?"
  ).bind(status, serialized, errCode, nowIso, queryId, deviceId, nowIso).run();
  const updated = (res?.meta?.changes ?? 0) === 1;
  if (updated) {
    await auditFn(db, "device", deviceId, "remote_query.completed", "query", queryId, { status, updated });
  }
  return { ok: updated, status: updated ? status : "rejected" };
}

export async function remotePolicy(db, id) {
  const row = await db.prepare("SELECT tools FROM wm_query_policy WHERE device_id=?").bind(id).first();
  if (!row) return ["group_stats"];
  try {
    const parsed = JSON.parse(row.tools);
    return Array.isArray(parsed) ? parsed.filter((t) => ALLOWED_REMOTE_TOOLS.has(t)) : ["group_stats"];
  } catch {
    return ["group_stats"];
  }
}

export async function purgeExpiredQueries(db, nowMs = Date.now()) {
  const nowIso = new Date(nowMs).toISOString();
  const cutoffIso = new Date(nowMs - RETENTION_MS).toISOString();
  await db.prepare(
    "UPDATE remote_queries SET status = CASE WHEN status IN ('pending', 'claimed') THEN 'expired' ELSE status END, params_json = '{}', result_json = NULL WHERE expires_at <= ?"
  ).bind(nowIso).run();
  await db.prepare(
    "DELETE FROM remote_queries WHERE expires_at <= ? AND (completed_at IS NULL OR completed_at <= ?)"
  ).bind(cutoffIso, cutoffIso).run();
}
