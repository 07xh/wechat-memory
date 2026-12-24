"""One local scheduled audit. Stores only read coverage and aggregate counts."""
import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from types import SimpleNamespace

from connect import execute, TZ
from service_manager import SingleInstanceGuard

DAY = 86400
SLOT = 900


def run(path, now, runner=execute, status=False):
    from cloud_link import SyncReport
    path = Path(path).resolve(strict=True)
    cloud = SyncReport(path)
    outcome = "error"
    try:
        report, code = _run(path, now, runner, status, cloud)
        outcome = report.get("status")
    finally:
        cloud.finish(outcome)
    if cloud.state:
        report["cloud"] = cloud.state
    return report, code


def _run(path, now, runner, status, cloud):
    raw = path.read_bytes()
    config = json.loads(raw.decode("utf-8-sig"))
    groups = config["groups"]
    if not isinstance(groups, dict) or not 1 <= len(groups) <= 100:
        raise ValueError
    state = path.with_suffix(path.suffix + ".audit.sqlite")
    if state.is_symlink():
        raise ValueError
    clock = datetime.fromtimestamp(now, TZ)
    minute = clock.hour * 60 + clock.minute
    if not status and not 420 <= minute < 1395:
        return {"status": "quiet"}, 0
    if status and not state.exists():
        return {"status": "never"}, 0
    # Keep preview and production coverage independent. An optional account
    # namespace distinguishes profiles sharing the same config path.
    mode = config.get("syncMode") or "audit"
    def coverage_key(chat):
        scope = ["v2", config.get("accountId"), chat, mode,
                 config.get("confirmProductionWrite") is True, config.get("projects")]
        return hashlib.sha256(json.dumps(scope, separators=(",", ":")).encode()).hexdigest()

    keys = [coverage_key(chat) for chat in groups.values()]
    legacy = [hashlib.sha256(raw + b"\0" + name.encode()).hexdigest() for name in groups]
    if status:
        source = state.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(source, timeout=2, uri=True)) as db, db:
            db.execute("BEGIN")
            sql = "SELECT until_ts, attempted, result, candidates, review FROM coverage WHERE key=?"
            previous = [
                db.execute(sql, (k,)).fetchone() or db.execute(sql, (old,)).fetchone()
                for k, old in zip(keys, legacy)
            ]
            fields = ("through", "attempted", "result", "candidates", "review")
            history = []
            has_summary = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='outcomes'").fetchone()
            for key, row in zip(keys, previous):
                entry = dict(zip(fields, row)) if row else {"result": "never"}
                if entry["result"] == "failed":
                    entry["retry_anchor"] = entry.pop("through")
                if has_summary:
                    detail = db.execute("SELECT summary FROM outcomes WHERE key=?", (key,)).fetchone()
                    if detail:
                        entry.update(json.loads(detail[0]))
                history.append(entry)
            return {"groups": history}, 0

    lock_path = path.with_suffix(path.suffix + ".audit.lock")
    if lock_path.is_symlink():
        raise ValueError
    voice = int(config.get("transcribeVoice") is True)
    with SingleInstanceGuard(lock_path):
        # Short initial transaction: initialize WAL/schema, migrate legacy keys, compute jobs.
        with closing(sqlite3.connect(state, timeout=5)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE IF NOT EXISTS coverage (
                key TEXT PRIMARY KEY, until_ts INTEGER, attempted INTEGER,
                result TEXT, candidates INTEGER, review INTEGER)""")
                db.execute("CREATE TABLE IF NOT EXISTS slot_options (key TEXT PRIMARY KEY, voice INTEGER)")
                db.execute("CREATE TABLE IF NOT EXISTS outcomes (key TEXT PRIMARY KEY, summary TEXT)")

                def previous_row(key, old):
                    sql = "SELECT until_ts, attempted, result, candidates, review FROM coverage WHERE key=?"
                    row = db.execute(sql, (key,)).fetchone()
                    if row is None:
                        row = db.execute(sql, (old,)).fetchone()
                        if row:
                            db.execute("INSERT OR IGNORE INTO coverage VALUES (?,?,?,?,?,?)", (key, *row))
                    return row
                previous = [previous_row(k, old) for k, old in zip(keys, legacy)]
                jobs = {}
                for i, row in enumerate(previous):
                    if row and row[0] > now:
                        raise ValueError("clock moved backwards")
                    if row and row[2] == "ok" and row[1] // SLOT == now // SLOT:
                        options = db.execute("SELECT voice FROM slot_options WHERE key=?", (keys[i],)).fetchone()
                        if options == (voice,):
                            continue
                    last = row[0] if row else now - 3 * DAY + 3600
                    end = min(now, last + 6 * DAY)
                    hours = min(168, (end - last + 3600 + 3599) // 3600)
                    # Recheck delayed desktop deliveries once after an overnight gap.
                    if row and row[2] == "ok" and end == now and now - last >= 6 * 3600 and not voice:
                        hours = max(hours, 24)
                    jobs.setdefault((end, hours), []).append(i)

        outcomes = []
        candidates = review = 0
        names = list(groups)
        sync_mode = str(config.get("syncMode") or "audit")
        cmd_name = "sync" if sync_mode in ("sync_preview", "sync_live") else "audit"
        if (cmd_name == "audit" and not config.get("ticktick") and not config.get("didaTokenFile")
                and not config.get("useExistingDidaDpapi") and not os.environ.get("DIDA365_MCP_TOKEN", "").strip()):
            cmd_name = "preview"
        allow_write = sync_mode == "sync_live" and config.get("confirmProductionWrite") is True
        from group_names import labels
        from cloud_link import scope
        named = labels(path, groups) if (scope(path) or {}).get("groups") == groups else {}
        if jobs:
            cloud.begin()
        for (end, hours), indexes in jobs.items():
            subset = {names[i]: groups[names[i]] for i in indexes}
            args = SimpleNamespace(command=cmd_name, end=end, hours=hours, voice=config.get("transcribeVoice") is True, write=allow_write)
            try:
                report, exit_code = runner(dict(config, groups=subset), args)
                results = report["groups"]
                if not isinstance(results, list) or len(results) != len(indexes):
                    raise ValueError("无法将结果对应到各群")
                results = [r if isinstance(r, dict) and isinstance(r.get("status"), str)
                           and all(type(r.get(k, 0)) is int and r.get(k, 0) >= 0
                                   for k in ("candidates", "review"))
                           else {"status": "unavailable"} for r in results]
                if allow_write and report.get("sync", {}).get("mode") != "write":
                    raise ValueError("未执行写入")
                if (exit_code or report.get("sync", {}).get("failed")) and all(
                        r.get("status") == "ok" for r in results):
                    raise ValueError("未定位失败群，保留全部进度")
            except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
                results = [{"status": "unavailable"} for _ in indexes]
            # Short per-batch write transaction so readers are never blocked across network/MCP I/O.
            with closing(sqlite3.connect(state, timeout=5)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                for i, result in zip(indexes, results):
                    ok = result["status"] == "ok"
                    last = previous[i][0] if previous[i] else now - 3 * DAY + 3600
                    label = ("catching_up" if end < now else "ok") if ok else "failed"
                    db.execute("INSERT OR REPLACE INTO coverage VALUES (?,?,?,?,?,?)",
                               (keys[i], end if ok else last, now, label,
                                result.get("candidates") if ok else None, result.get("review") if ok else None))
                    db.execute("INSERT OR REPLACE INTO slot_options VALUES (?,?)", (keys[i], voice))
                    if ok:
                        candidates += result.get("candidates", 0)
                        review += result.get("review", 0)
                    summary = {"lastAttempt": result["status"], "reviewReasons": result.get("reviewReasons", {})}
                    db.execute("INSERT OR REPLACE INTO outcomes VALUES (?,?)", (keys[i], json.dumps(summary)))
                    if names[i] in named:
                        cloud.groups.append({"alias": names[i], "status": label,
                            "candidates": result.get("candidates", 0) if ok else 0,
                            "review": result.get("review", 0) if ok else 0})
                    outcomes.append(label)
        failed = outcomes.count("failed")
        skipped = len(keys) - len(outcomes)
        label = ("failed" if failed == len(keys) else "partial" if failed else
                 "catching_up" if "catching_up" in outcomes else "cached" if not outcomes else "ok")
        return {"status": label, "checked": len(outcomes), "failed": failed, "skipped": skipped,
                "candidates": candidates, "review": review}, (
            1 if label == "failed" else 2 if failed else 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--dashboard", action="store_true")
    args = parser.parse_args()
    try:
        now = int(time.time())
        report, code = run(args.config, now, status=args.status or args.dashboard)
        if args.dashboard:
            from dashboard import render
            path = args.config.resolve(strict=True)
            names = list(json.loads(path.read_bytes().decode("utf-8-sig"))["groups"])
            history = report.get("groups", [{"result":"never"} for _ in names])
            target = path.with_suffix(path.suffix + ".audit.html")
            if target.is_symlink() or (target.exists() and target.stat().st_nlink != 1):
                raise ValueError
            if target.exists() and "<title>微信记忆 · 本地对账</title>" not in target.read_text(encoding="utf-8")[:1024]:
                raise ValueError
            target.write_text(render(names, history, now), encoding="utf-8")
            report = {"status": "dashboard_generated"}
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, OverflowError):
        sys.exit("配置、时钟或本地对账状态异常，可能已有对账进程运行")
    print(json.dumps(report))
    sys.exit(code)
