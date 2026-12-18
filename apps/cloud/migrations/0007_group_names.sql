CREATE TABLE IF NOT EXISTS wm_group_names (
  device_id TEXT PRIMARY KEY REFERENCES devices(id),
  names_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS wm_sync_audit_target ON audit_events(target_id,action);
