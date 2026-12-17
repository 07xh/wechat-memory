# CHANGELOG

## 2026-12-17 — Packaging Fix, Dida Sync Wiring, Remote Query Consumer & Real Multimedia Acceptance

### Fixed
- **Windows Packaging (`apps/desktop/package_windows.py`)**: added `service_manager.py`, `dida_client.py`, `dedup_store.py`, `multimedia.py`, and `remote_worker.py` to `FILES` so packaged builds never miss runtime imports.
- **Packaged GUI Smoke Test (`apps/desktop/test_install.py`)**: added `test_packaged_gui_and_core_modules_isolated` using `python -I` strictly against `bundle/payload` to guarantee packaged GUI startup in CI.

### Added
- **Dida365 Sync Wiring (`apps/desktop/connect.py`, `apps/desktop/scheduled.py`, `apps/desktop/audit.py`)**: added `connect.py sync` (default `dry_run=True`) and `scheduled.py` `syncMode` (`audit` / `sync_preview` / double-gated `sync_live` requiring `confirmProductionWrite: true`). Preserves old system as sole production writer by default.
- **Windows Remote Query Consumer (`apps/desktop/remote_worker.py`)**: polls `/v1/devices/me/queries/claim`, enforces local `groups` allowlist, runs bounded read-only queries (`search_messages`, `recent_messages`, `group_stats`, `list_resources`), trims payloads to `<= 12 KiB`, and posts results to `/complete` without touching sync cursors or Dida365.
- **Cross-Language Remote MCP E2E Test (`apps/cloud/tests/remote_mcp_and_ui.test.js`)**: validates full chain `MCP /mcp -> Cloud Queue -> Python remote_worker.py -> LocalClient -> Result Relay` including unauthorized-group fail-closed behavior.
- **Real Windows Multimedia Acceptance**: verified 7 real local WeChat file formats (`.pdf`, `.docx`, `.xlsx`, `.pptx`, `.txt`, `.csv`, `.zip`) plus 48-entry safe ZIP preview; documented real-machine status for V2 image key, optional ASR model, and optional OCR engine in `docs/ACCEPTANCE.md`.

## 2026-12-17 — V3 Takeover & Real Environment Integration

### Added
- **Upstream Service Manager** (`apps/desktop/service_manager.py`): auto-discovers `Sereneoned/wechat-readonly-mcp` and dedicated Python 3.12 runtime, checks core/multimedia dependencies, safely migrates existing local `all_keys.json` (read-only, never logged), probes `wechat_status`, and provides `SingleInstanceGuard`.
- **Persistent Dedup & Compensation Store** (`apps/desktop/dedup_store.py`): SQLite store keyed by immutable `chat_id` + `local_id` + `timestamp`, with exponential backoff compensation queue and local operation audit log.
- **Dida365 Direct HTTP MCP Client & Write-Safe Sync Engine** (`apps/desktop/dida_client.py`): supports `https://mcp.dida365.com` PAT MCP alongside stdio MCP, completed-task protection, reschedule due-date matching, cancel-to-manual-review gating, read-back verification, and default `dry_run=True`.
- **Multimedia Module** (`apps/desktop/multimedia.py`): wraps upstream `wechat_get_image`, `wechat_get_voice`, safe CP437-aware ZIP directory preview (blocks zip-slip), and optional local offline OCR hook.
- **Cloud Remote MCP & Query Relay** (`apps/cloud/src/remote_mcp.js`, `apps/cloud/migrations/0004_remote_queries.sql`): JSON-RPC 2.0 `/mcp` endpoint + `/v1/devices/me/queries/claim` & `/complete` endpoints, strictly isolated from sync cursors and task writes.
- **Unified Management Web Console** (`apps/cloud/src/web_ui.js`): responsive dark-mode admin console served directly at `GET /ui` and `GET /` on the existing Worker.
- **Desktop UI Enhancements** (`apps/desktop/setup_ui.py`, `apps/desktop/window.py`): one-click "自动检测" upstream service setup, single-instance lock on launch, and built-in terminal log search.

### Fixed
- **Notification Rules** (`apps/desktop/rules.py`): added 查寝/晚点名/宿舍检查, 年级大会/班会, short reschedule/cancel messages, and 补充说明 so short follow-ups are no longer dropped.
- **Audit Pipeline** (`apps/desktop/audit.py`): expanded `forwarded_messages` child items for merged forwards and included `file_name` for file-only messages.
- **Message Queries** (`apps/desktop/messages.py`): added optional `sender` filter to `browse()`.
- **Resources** (`apps/desktop/resources.py`): added `.zip` to supported local preview extensions.
- **Real Windows Compatibility**: identified and fixed upstream `tasklist` GBK decode crash on Chinese Windows when `Weixin.exe` is not running (`errors="replace"` in local upstream `crypto_engine.py`).
