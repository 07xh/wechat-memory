# API contract (P1.2)

Protected endpoints require \`Authorization: Bearer <token>\`. JSON responses include a \`requestId\` and use \`Cache-Control: no-store\`.

## Public

- \`GET /healthz\`: service identity and version; no secret or database details.
- \`GET /v1/meta\`: API version and implemented feature list.
- \`POST /v1/devices/pair\`: exchange a one-time pairing code for an independent device token.

## Device pairing

### POST /v1/admin/pairing-codes

Requires \`ADMIN_API_TOKEN\`.

Request:

\`\`\`json
{ "expiresInMinutes": 10 }
\`\`\`

Expiry must be an integer from 5 to 30 minutes. The response includes a cryptographically random 256-bit pairing code. It is shown once; D1 stores only its SHA-256 digest. Each code can enroll exactly one device.

### POST /v1/devices/pair

Request:

\`\`\`json
{
  "pairingCode": "<one-time-code>",
  "deviceName": "My Windows PC"
}
\`\`\`

Returns a \`wxd_...\` device ID and a \`wxu_...\` device token once. The token is compatible with the existing Windows bridge format and should be stored using Windows DPAPI. Pairing uses a transactional D1 batch so concurrent attempts cannot both consume one code.

### GET /v1/admin/pairing-codes

Requires \`ADMIN_API_TOKEN\`. Returns pairing metadata and status, never the code or its digest.

### POST /v1/admin/pairing-codes/{pairingId}/revoke

Requires \`ADMIN_API_TOKEN\`. Revokes an unused, unexpired code.

## Device

- \`GET /v1/devices/me\`: authenticated device metadata.
- \`POST /v1/devices/me/ping\`: update last-seen timestamp.
- \`DELETE /v1/devices/me\`: revoke the current device token.
- \`POST /v1/devices/me/sync-runs\`: start a sync-status record; optional \`clientVersion\`.
- \`PATCH /v1/devices/me/sync-runs/{runId}\`: finish the device's own run with \`success\`, \`failed\`, or \`cancelled\`; optional machine-readable \`errorCode\`.
- \`GET /v1/devices/me/sync-runs\`: list recent sync metadata for this device.

### POST /v1/devices/me/control

Requires a device token. The same endpoint supports two strict request shapes.

Poll:

\`\`\`json
{
  "op": "poll",
  "groups": [
    { "key": "<43-character-local-HMAC>", "label": "用户选择的群显示名" }
  ]
}
\`\`\`

The Worker creates the initial default policy if this device has not polled before, updates the group roster and contact timestamp, then returns \`revision\`, \`policy\`, and a pending one-time run request number (or zero). Group keys must be opaque 43-character HMAC values; group labels are user-selected display labels.

Report:

\`\`\`json
{
  "op": "report",
  "revision": 1,
  "state": "running",
  "request": 0,
  "counts": {}
}
\`\`\`

Allowed states: \`paused\`, \`local_off\`, \`waiting\`, \`running\`, \`complete\`, \`read_error\`, \`upload_error\`. Counts are accepted only for \`complete\`, and each key must belong to the current device roster. No extra fields are accepted.

## Owner administration

All owner routes require \`ADMIN_API_TOKEN\`. If the secret is absent, they fail closed with HTTP 503.

- \`GET /v1/admin/devices\`: list device metadata, never token digests.
- \`POST /v1/admin/devices/{deviceId}/revoke\`: revoke a device.
- \`GET /v1/admin/controls\`: list devices with a control record, including current policy, group roster, last contact, run history and per-group counters.
- \`PATCH /v1/admin/devices/{deviceId}/control\`: update a policy or request one run.
- \`GET /v1/admin/sync-runs\`: list sync metadata across devices.
- \`GET /v1/admin/audit\`: list audit metadata.

Update policy:

\`\`\`json
{ "revision": 1, "policy": { "...": "full validated policy object" } }
\`\`\`

Request one run:

\`\`\`json
{ "revision": 1, "run": true }
\`\`\`

Updates use optimistic revision checks. A one-time run request is not duplicated while a previous request remains pending.

## Remote MCP query relay

- `POST /mcp`: JSON-RPC 2.0 Streamable HTTP endpoint (`initialize`, `notifications/initialized` -> `202 Accepted`, `tools/list`, `tools/call`) for `memory_list_devices`, `memory_list_groups`, `memory_sync_overview`, `memory_submit_query`, `memory_get_query_result`, and `memory_cancel_query`. Non-POST methods return `405 Method Not Allowed`.
- Authentication: `POST /mcp` uses dedicated `MCP_API_TOKEN` when configured (strictly separated from `ADMIN_API_TOKEN`); falls back to `ADMIN_API_TOKEN` only when `MCP_API_TOKEN` is unset. The management web console uses `POST /v1/admin/mcp` with `ADMIN_API_TOKEN`.
- Device relay endpoints (require device token): `POST /v1/devices/me/queries/claim` and `POST /v1/devices/me/queries/{queryId}/complete` (result capped at 7 KiB within the 8 KiB JSON request limit).

## Data boundary

The control plane stores device metadata, user-selected group labels, opaque local HMAC group keys, schedule/rule policy, run state, timestamps and per-group counts. Sync metadata and control endpoints do not accept message bodies, contact lists, message identifiers, attachment contents, raw WeChat databases or TickTick task content.

When opt-in remote queries (`/mcp`) are enabled by the desktop sidecar, `remote_queries` temporarily relays bounded query parameters (`group_alias`, optional `keyword`, `hours`) and redacted result snippets (<= 7 KiB, TTL <= 120s). Both `params_json` and `result_json` are scrubbed immediately once read, cancelled, or expired, and expired rows are purged by the Worker `scheduled` handler.

### Snapshot audit summaries

POST /v1/devices/me/control with device authentication and exactly these fields:

```json
{"op":"audit_summary","groups":2,"failed":1,"cached":1,"candidates":2,"review":1}
```

The Worker computes ok, partial or failed and appends snapshot.reviewed to the admin audit log. It never acknowledges a pending sync request, updates sync metrics or stores group labels in this event. Each accepted POST appends one event. No automatic retries. Offline generator: python apps/desktop/receipt.py DIRECTORY from repository root. This prints counts only and does not send them. Cloud tests also require Python 3.12 for the cross-runtime fixture.

`memory_sync_overview` accepts optional `device_id` and `limit` (1–50). Active devices only. Each run includes `groups` (null when unreported), with alias, current name, status, candidates and review. These counts do not verify Dida writes.
