-- Isolated remote query queue: strictly read-only, never advances sync cursors or mutates tasks.
CREATE TABLE IF NOT EXISTS remote_queries (
  id TEXT PRIMARY KEY,
  device_id TEXT NOT NULL,
  tool_name TEXT NOT NULL,
  params_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', -- pending | claimed | completed | failed | cancelled | expired
  result_json TEXT,
  error_code TEXT,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  claimed_at TEXT,
  completed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_remote_queries_device_status
  ON remote_queries(device_id, status, expires_at);
