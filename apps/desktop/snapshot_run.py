"""Repeatable local audit of user-supplied snapshots. Never advances sync cursors."""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from audit import offline

MAX_BYTES = 8_000_000
BASE = Path(__file__).resolve().parent
VERSION = hashlib.sha256(b"".join((BASE / name).read_bytes() for name in
    ("audit.py", "rules.py", "task_subject.py", "preview.py", "snapshot_run.py"))).digest()


def read(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("oversize")
    return raw


def check(db, root, alias, group, force):
    path = root / (alias + ".json")
    if path.is_symlink() or path.resolve().parent != root or not path.is_file():
        raise FileNotFoundError
    raw = read(path)
    data = json.loads(raw)
    if data["chat"] != group:
        raise PermissionError
    key = hashlib.sha256(VERSION + raw).digest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT digest, candidates, review FROM latest WHERE slot=?", (alias,)).fetchone()
        if not force and old and old[0] == key:
            return dict(status="cached", candidates=old[1], review=old[2])
        rows = offline(data, {group})
        counts = (len(rows), sum(r["status"] == "review" for r in rows))
        db.execute("INSERT OR REPLACE INTO latest VALUES (?, ?, ?, ?)", (alias, key, *counts))
        return dict(status="ok", candidates=counts[0], review=counts[1])


def run(root, force=False):
    root = Path(root).resolve(strict=True)
    policy = json.loads(read(root / "groups.json"))
    if (not isinstance(policy, dict) or not 1 <= len(policy) <= 100
            or any(not re.fullmatch("[a-z][a-z0-9_-]{0,30}", alias)
                   or alias == "groups" or not isinstance(group, str) or not group.strip()
                   for alias, group in policy.items())
            or len(set(policy.values())) != len(policy)):
        raise ValueError("invalid group mapping")
    state = root / "audit.sqlite"
    if state.is_symlink():
        raise ValueError("invalid state")
    results = {}
    with closing(sqlite3.connect(state, timeout=3)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS latest (
            slot TEXT PRIMARY KEY, digest BLOB NOT NULL,
            candidates INTEGER NOT NULL, review INTEGER NOT NULL)""")
        for alias, group in policy.items():
            try:
                results[alias] = check(db, root, alias, group, force)
            except PermissionError:
                results[alias] = dict(status="denied")
            except FileNotFoundError:
                results[alias] = dict(status="missing")
            except sqlite3.Error:
                results[alias] = dict(status="state_error")
            except (ValueError, KeyError, IndexError, AttributeError, TypeError,
                    OverflowError, OSError, RecursionError):
                results[alias] = dict(status="invalid")
    success = sum(item["status"] in ("ok", "cached") for item in results.values())
    status = "ok" if success == len(results) else "partial" if success else "failed"
    return dict(status=status, groups=results, exit_code={"ok": 0, "partial": 2, "failed": 1}[status])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="按群核对本地快照，仅保存最近成功统计")
    parser.add_argument("directory")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        report = run(args.directory, args.force)
    except (OSError, ValueError, sqlite3.Error, RecursionError):
        report = dict(status="configuration_or_storage_error", exit_code=1)
    print(json.dumps(report))
    sys.exit(report["exit_code"])
