"""Persistent SQLite deduplication and operation audit store for auto-sync & Dida365."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from task_subject import normalize_task_subject


def stable_source_key(chat_id: str, local_id: int, timestamp: int) -> str:
    """Stable source identity anchored on immutable chat_id + local_id + timestamp."""
    raw = f"{chat_id}:{int(local_id)}:{int(timestamp)}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def stable_task_key(chat_id: str, title: str, kind: str) -> str:
    """Normalized task key resilient to group display-name renames."""
    subject = normalize_task_subject(title, strip_review_prefix=True)
    raw = f"{chat_id}|{kind}|{subject}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


class DedupStore:
    """Persists seen message sources, synced tasks, and failed sync compensation items."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=5)

    def _init_schema(self) -> None:
        with closing(self._connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS synced_tasks (
                    source_key TEXT PRIMARY KEY,
                    task_key TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    dida_task_id TEXT,
                    dida_project_id TEXT,
                    status TEXT NOT NULL,
                    due_date TEXT,
                    updated_at INTEGER NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_synced_task_key ON synced_tasks(task_key)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS compensation_queue (
                    source_key TEXT PRIMARY KEY,
                    chat_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    next_retry_at INTEGER NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS op_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    op TEXT NOT NULL,
                    chat_id TEXT,
                    source_key TEXT,
                    dida_task_id TEXT,
                    outcome TEXT NOT NULL,
                    detail TEXT
                )
            """)

    def is_seen(self, source_key: str, task_key: str | None = None) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT source_key, task_key, dida_task_id, dida_project_id, status, due_date, updated_at "
                "FROM synced_tasks WHERE source_key=?",
                (source_key,),
            ).fetchone()
            if row is None and task_key:
                row = db.execute(
                    "SELECT source_key, task_key, dida_task_id, dida_project_id, status, due_date, updated_at "
                    "FROM synced_tasks WHERE task_key=? ORDER BY updated_at DESC LIMIT 1",
                    (task_key,),
                ).fetchone()
            if row is None:
                return None
            return {
                "source_key": row[0],
                "task_key": row[1],
                "dida_task_id": row[2],
                "dida_project_id": row[3],
                "status": row[4],
                "due_date": row[5],
                "updated_at": row[6],
            }

    def record_synced(
        self,
        source_key: str,
        task_key: str,
        chat_id: str,
        *,
        status: str,
        dida_task_id: str | None = None,
        dida_project_id: str | None = None,
        due_date: str | None = None,
        now: int | None = None,
    ) -> None:
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db, db:
            db.execute(
                """INSERT OR REPLACE INTO synced_tasks
                   (source_key, task_key, chat_id, dida_task_id, dida_project_id, status, due_date, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (source_key, task_key, chat_id, dida_task_id, dida_project_id, status, due_date, ts),
            )
            db.execute("DELETE FROM compensation_queue WHERE source_key=?", (source_key,))

    def enqueue_retry(
        self,
        source_key: str,
        chat_id: str,
        action: str,
        payload: dict,
        error: str,
        *,
        now: int | None = None,
    ) -> None:
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db, db:
            existing = db.execute(
                "SELECT attempts FROM compensation_queue WHERE source_key=?",
                (source_key,),
            ).fetchone()
            attempts = (existing[0] + 1) if existing else 1
            backoff = min(3600, 60 * (2 ** min(attempts - 1, 6)))
            db.execute(
                """INSERT OR REPLACE INTO compensation_queue
                   (source_key, chat_id, action, payload_json, attempts, last_error, next_retry_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (source_key, chat_id, action, json.dumps(payload, ensure_ascii=False), attempts, error[:200], ts + backoff),
            )

    def due_retries(self, now: int | None = None, limit: int = 20) -> list[dict]:
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db:
            rows = db.execute(
                """SELECT source_key, chat_id, action, payload_json, attempts, last_error
                   FROM compensation_queue
                   WHERE next_retry_at <= ? AND attempts < 10
                   ORDER BY next_retry_at ASC LIMIT ?""",
                (ts, limit),
            ).fetchall()
        return [
            {
                "source_key": r[0],
                "chat_id": r[1],
                "action": r[2],
                "payload": json.loads(r[3]),
                "attempts": r[4],
                "last_error": r[5],
            }
            for r in rows
        ]

    def log_op(
        self,
        op: str,
        outcome: str,
        *,
        chat_id: str = "",
        source_key: str = "",
        dida_task_id: str = "",
        detail: str = "",
        now: int | None = None,
    ) -> None:
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO op_audit (ts, op, chat_id, source_key, dida_task_id, outcome, detail) VALUES (?,?,?,?,?,?,?)",
                (ts, op, chat_id, source_key, dida_task_id, outcome, detail[:240]),
            )

    def recent_ops(self, limit: int = 50) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT ts, op, chat_id, source_key, dida_task_id, outcome, detail "
                "FROM op_audit ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "ts": r[0],
                "op": r[1],
                "chat_id": r[2],
                "source_key": r[3],
                "dida_task_id": r[4],
                "outcome": r[5],
                "detail": r[6],
            }
            for r in rows
        ]
