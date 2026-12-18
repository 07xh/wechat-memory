CREATE TABLE IF NOT EXISTS wm_console_auth (
  digest TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('ticket','session')),
  device_id TEXT,
  expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS wm_console_expiry ON wm_console_auth(expires);
