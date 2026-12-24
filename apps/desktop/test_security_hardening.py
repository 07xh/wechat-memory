"""Regression tests for desktop security, sync timezone, locking, and web_console hardening."""
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import install
import scheduled
import service_manager
import sync_policy
import web_console
from dedup_store import DedupStore


class DesktopSecurityHardeningTests(unittest.TestCase):
    def test_empty_allowed_senders_fails_closed(self):
        cand = {
            "chat_id": "g1@chatroom",
            "local_id": 10,
            "sent": 1766563200,
            "title": "提交作业",
            "kind": "assignment",
            "action": "create",
            "sender": "班长",
            "deadline": {"date": "2026-12-25", "time": "23:59"},
        }
        decision = sync_policy.match_candidate(cand, [], None, allowed_senders=set())
        self.assertEqual(decision["decision"], "manual_review")
        self.assertEqual(decision["reason"], "sender_not_whitelisted")

    def test_date_prefix_converts_utc_to_tz(self):
        # 2026-12-24T16:30:00.000+0000 is 2026-12-25 00:30:00+08:00
        self.assertEqual(sync_policy._date_prefix("2026-12-24T16:30:00.000+0000"), "2026-12-25")
        self.assertEqual(sync_policy._date_prefix("2026-12-24T16:30:00Z"), "2026-12-25")
        self.assertEqual(sync_policy._date_prefix("2026-12-25"), "2026-12-25")

        cand = {
            "chat_id": "g1@chatroom",
            "local_id": 11,
            "sent": 1766563200,
            "title": "每周安全检查",
            "kind": "inspection",
            "action": "create",
            "deadline": {"date": "2026-12-25", "time": "00:30"},
        }
        existing = [{
            "id": "t1",
            "title": "每周安全检查",
            "completed": True,
            "dueDate": "2026-12-24T16:30:00.000+0000",
            "markers": set(),
        }]
        decision = sync_policy.match_candidate(cand, existing, None)
        self.assertEqual(decision["decision"], "skip_completed")
        self.assertEqual(decision["reason"], "completed_title_match")

    def test_install_safe_env_strips_secrets_and_python_vars(self):
        with patch.dict(os.environ, {
            "WECHAT_CLOUD_DEVICE_TOKEN": "secret-dev",
            "DIDA365_MCP_TOKEN": "secret-dida",
            "ADMIN_API_TOKEN": "secret-admin",
            "PYTHONPATH": "/tmp/evil",
            "SAFE_TEST_VAR": "keep-me",
        }, clear=False):
            env = install._safe_env()
            self.assertNotIn("WECHAT_CLOUD_DEVICE_TOKEN", env)
            self.assertNotIn("DIDA365_MCP_TOKEN", env)
            self.assertNotIn("ADMIN_API_TOKEN", env)
            self.assertNotIn("PYTHONPATH", env)
            self.assertEqual(env.get("SAFE_TEST_VAR"), "keep-me")
            self.assertEqual(env.get("PYTHONUTF8"), "1")

    def test_migrate_keys_refuses_dangling_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target_dir = root / "dest"
            target_dir.mkdir()
            victim = root / "victim.txt"
            dangling = target_dir / "all_keys.json"
            dangling.symlink_to(victim)
            fake_home = root / "home"
            src_dir = fake_home / ".wechat-readonly-mcp"
            src_dir.mkdir(parents=True)
            (src_dir / "all_keys.json").write_text('{"k":"v"}', encoding="utf-8")
            with patch.object(Path, "home", return_value=fake_home):
                migrated = service_manager.migrate_existing_keys_if_needed(target_dir)
            self.assertFalse(migrated)
            self.assertFalse(victim.exists())

    def test_dedup_store_rejects_symlink_and_enables_wal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "real.sqlite"
            link = root / "link.sqlite"
            link.symlink_to(real)
            with self.assertRaises(ValueError):
                DedupStore(link)

            store = DedupStore(real)
            with closing(sqlite3.connect(store.db_path)) as db:
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            self.assertEqual(mode.lower(), "wal")

    def test_scheduled_respects_dida_env_and_allows_concurrent_status_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "local.json"
            cfg.write_text(json.dumps({
                "reader": ["dummy"],
                "groups": {"g1": "g1@chatroom"},
                "projects": ["p1"],
            }), encoding="utf-8")
            seen_cmds = []
            concurrent_status = {}

            def runner(_cfg, args):
                seen_cmds.append(args.command)
                # While runner() is executing, --status must succeed without database lock error
                rep, code = scheduled.run(cfg, 1766545200, status=True)
                concurrent_status["report"] = rep
                concurrent_status["code"] = code
                return {"groups": [{"status": "ok", "candidates": 1, "review": 0}]}, 0

            with patch.dict(os.environ, {"DIDA365_MCP_TOKEN": "tok-123"}, clear=False):
                # 2026-12-24 11:00+08:00 (inside active window 07:00-23:15)
                report, code = scheduled.run(cfg, 1766545200, runner=runner)
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "ok")
            self.assertEqual(seen_cmds, ["audit"])
            self.assertEqual(concurrent_status.get("code"), 0)

    def test_web_console_host_content_length_and_command_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "local.json"
            cfg.write_text(json.dumps({"reader": ["dummy"], "groups": {"g1": "g1@chatroom"}}), encoding="utf-8")
            studio = web_console.StudioState(cfg)
            token = "test-studio-token-123456"
            server = web_console._StudioServer(("127.0.0.1", 0), web_console.make_handler(studio, token))
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                # 1. Forged Host header must be rejected with 403
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                conn.request("GET", "/", headers={"Host": "evil.example:80"})
                resp = conn.getresponse()
                resp.read()
                self.assertEqual(resp.status, 403)
                conn.close()

                # 2. Negative Content-Length must be rejected with 400
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                conn.request("POST", "/api/clear", body=b"", headers={
                    "Host": f"127.0.0.1:{port}",
                    "X-WM-Token": token,
                    "Content-Length": "-5",
                })
                resp = conn.getresponse()
                resp.read()
                self.assertEqual(resp.status, 400)
                conn.close()

                # 3. Unknown command in /api/run must be rejected
                payload = json.dumps({"cmd": "evil-subcommand"}).encode("utf-8")
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                conn.request("POST", "/api/run", body=payload, headers={
                    "Host": f"127.0.0.1:{port}",
                    "X-WM-Token": token,
                    "Content-Type": "application/json",
                    "Content-Length": str(len(payload)),
                })
                resp = conn.getresponse()
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(resp.status, 200)
                self.assertFalse(body["ok"])
                conn.close()

                # 4. Out-of-range days in reader_action must be rejected
                res = studio.reader_action({"op": "read", "group": "g1", "days": 9999})
                self.assertFalse(res["ok"])
            finally:
                studio.close()
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
