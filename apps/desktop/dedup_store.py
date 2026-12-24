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


def stable_task_key(chat_id: str, title: str, kind: str, due_date: str | None = None) -> str:
    """Normalized task key resilient to group display-name renames and recurring deadlines."""
    subject = normalize_task_subject(title, strip_review_prefix=True)
    due_bucket = ""
    if isinstance(due_date, str):
        date_part = due_date.strip()[:10]
        if len(date_part) == 10 and date_part[4] == "-" and date_part[7] == "-":
            due_bucket = date_part
    raw_str = f"{chat_id}|{kind}|{subject}|{due_bucket}" if due_bucket else f"{chat_id}|{kind}|{subject}"
    return hashlib.sha256(raw_str.encode("utf-8")).hexdigest()[:24]


class DedupStore:
    """Persists seen message sources, synced tasks, and failed sync compensation items."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        if self.db_path.is_symlink():
            raise ValueError("去重库不能是符号链接")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=5)

    def _init_schema(self) -> None:
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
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
            db.execute("CREATE INDEX IF NOT EXISTS idx_recovery ON synced_tasks(source_key, chat_id) "
                       "WHERE status IN ('uncertain','in_progress')")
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
            db.execute("""
                CREATE TABLE IF NOT EXISTS review_queue (
                    source_key TEXT PRIMARY KEY,
                    task_key TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    title TEXT NOT NULL,
                    due_date TEXT,
                    reason TEXT NOT NULL,
                    excerpt TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_review_status ON review_queue(status, updated_at)")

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

    def remember_receipt(self, source, project, task_id):
        with closing(self._connect()) as db, db:
            db.execute("UPDATE synced_tasks SET dida_project_id=?, dida_task_id=? "
                       "WHERE source_key=? AND status='in_progress'", (project, task_id or None, source))

    def reconcile_markers(self, tasks, groups, project, now):
        """Resolve late read-backs even when the original message has aged out."""
        if not groups:
            return 0
        hits = {}
        for task in tasks:
            if task.get("projectId") == project and task.get("id"):
                for marker in task.get("markers", ()):
                    hits.setdefault(marker, []).append(task)
        if not hits:
            return 0
        recovered = 0
        with closing(self._connect()) as db, db:
            keys = db.execute("SELECT source_key, chat_id, dida_task_id, dida_project_id FROM synced_tasks "
                              "WHERE status IN ('uncertain','in_progress')").fetchall()
            for key, chat, expected, owner in keys:
                if chat not in groups or len(hits.get(key, ())) != 1:
                    continue
                task = hits[key][0]
                if (expected and task["id"] != expected) or (owner and owner != project):
                    continue
                cur = db.execute("UPDATE synced_tasks SET status=?, dida_task_id=?, dida_project_id=?, updated_at=? "
                                 "WHERE source_key=? AND status IN ('uncertain','in_progress')",
                                 ("completed" if task.get("completed") else "synced", task["id"], project, now, key))
                if cur.rowcount:
                    db.execute("DELETE FROM compensation_queue WHERE source_key=?", (key,))
                    db.execute("UPDATE review_queue SET status='resolved', updated_at=? "
                               "WHERE source_key=? AND status='pending' AND reason IN ('unconfirmed_write','readback_identity_conflict')", (now, key))
                    recovered += 1
        return recovered

    def claim_source(
        self,
        source_key: str,
        task_key: str,
        chat_id: str,
        *,
        due_date: str | None = None,
        now: int | None = None,
    ) -> bool:
        """Atomically reserve a source_key before live creation to prevent concurrent duplicates."""
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db, db:
            # Serialize check-and-reserve for two messages describing the same task.
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM synced_tasks WHERE task_key=? LIMIT 1", (task_key,)).fetchone():
                return False
            cur = db.execute(
                """INSERT OR IGNORE INTO synced_tasks
                   (source_key, task_key, chat_id, dida_task_id, dida_project_id, status, due_date, updated_at)
                   VALUES (?, ?, ?, NULL, NULL, 'in_progress', ?, ?)""",
                (source_key, task_key, chat_id, due_date, ts),
            )
            return cur.rowcount == 1

    def mark_uncertain(self, source_key: str, now: int) -> None:
        """Close a stalled reservation only after its review record is durable."""
        with closing(self._connect()) as db, db:
            changed = db.execute(
                "UPDATE synced_tasks SET status='uncertain', updated_at=? "
                "WHERE source_key=? AND status='in_progress' AND updated_at<=?",
                (now, source_key, now - 900),
            )
            if changed.rowcount:
                db.execute("DELETE FROM compensation_queue WHERE source_key=?", (source_key,))

    def enqueue_review(
        self,
        source_key: str,
        task_key: str,
        chat_id: str,
        *,
        action: str,
        title: str,
        due_date: str | None = None,
        reason: str = "",
        excerpt: str = "",
        now: int | None = None,
    ) -> None:
        """Persist a candidate requiring manual review so advancing cursors never drops it."""
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db, db:
            db.execute(
                """INSERT INTO review_queue
                   (source_key, task_key, chat_id, action, title, due_date, reason, excerpt, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                   ON CONFLICT(source_key) DO UPDATE SET
                       reason=excluded.reason,
                       due_date=excluded.due_date,
                       updated_at=excluded.updated_at""",
                (source_key, task_key, chat_id, action, title[:200], due_date, reason[:120], excerpt[:300], ts, ts),
            )

    def pending_reviews(self, limit: int = 50) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute(
                """SELECT source_key, task_key, chat_id, action, title, due_date, reason, excerpt, created_at, updated_at
                   FROM review_queue WHERE status='pending' ORDER BY updated_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [
            {
                "source_key": r[0],
                "task_key": r[1],
                "chat_id": r[2],
                "action": r[3],
                "title": r[4],
                "due_date": r[5],
                "reason": r[6],
                "excerpt": r[7],
                "created_at": r[8],
                "updated_at": r[9],
            }
            for r in rows
        ]

    def resolve_review(self, source_key: str, status: str = "resolved", *, now: int | None = None) -> bool:
        ts = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db, db:
            cur = db.execute(
                "UPDATE review_queue SET status=?, updated_at=? WHERE source_key=? AND status='pending'",
                (status, ts, source_key),
            )
            return cur.rowcount == 1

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
            db.execute("UPDATE review_queue SET status='resolved', updated_at=? "
                       "WHERE source_key=? AND status='pending' AND reason IN ('unconfirmed_write','readback_identity_conflict')", (ts, source_key))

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
