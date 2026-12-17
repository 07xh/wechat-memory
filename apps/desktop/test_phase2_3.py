"""Unit tests for service_manager, enhanced rules/audit, dedup_store, and dida_client."""
from pathlib import Path
import tempfile
import unittest

from audit import audit
from dedup_store import DedupStore, stable_source_key, stable_task_key
from dida_client import match_candidate, sync_candidates, DidaError, SOURCE_MARKER
from rules import classify
from service_manager import SingleInstanceGuard, expected_upstream_revision


class Phase2And3Tests(unittest.TestCase):
    def test_required_notice_types(self):
        ts = 1797500000
        # 查寝通知
        dorm = classify("今晚9点查寝，请各位同学在宿舍等候", ts)
        self.assertIsNotNone(dorm)
        self.assertEqual(dorm["kind"], "activity")
        # 年级大会 / 班会
        meeting = classify("明天下午2点在报告厅召开年级大会", ts)
        self.assertIsNotNone(meeting)
        self.assertEqual(meeting["kind"], "activity")
        # 短消息改期通知不被过滤
        short_resched = classify("改到周五", ts)
        self.assertIsNotNone(short_resched)
        self.assertEqual(short_resched["action"], "reschedule")
        self.assertTrue(short_resched.get("manualReview"))
        # 补充说明
        supp = classify("补充说明：地点改到A201", ts)
        self.assertIsNotNone(supp)
        self.assertTrue(supp.get("manualReview"))

    def test_merged_forward_and_file_audit(self):
        ts = 1797500000
        chat = "demo@chatroom"
        pages = [
            {
                "chat_id": chat,
                "offset": 0,
                "has_more": False,
                "messages": [
                    {
                        "local_id": 1,
                        "timestamp": ts,
                        "type": "merged_forward",
                        "text": "[聊天记录]",
                        "forwarded_messages": [
                            {"sender": "老师", "text": "本周五前提交物理实验报告"}
                        ],
                    },
                    {
                        "local_id": 2,
                        "timestamp": ts + 10,
                        "type": "file",
                        "text": "[文件]",
                        "file_name": "高数作业要求.pdf",
                    },
                ],
            }
        ]
        import json

        def fetch(c, offset, start, end):
            return {"content": [{"type": "text", "text": json.dumps({"data": pages[0]})}]}

        out = audit(fetch, chat, {chat}, ts - 60, ts + 60, [])
        self.assertEqual(len(out), 2)
        self.assertIn("实验报告", out[0]["title"])
        self.assertIn("高数作业要求.pdf", out[1]["title"])

    def test_dedup_store_and_compensation(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = DedupStore(Path(tmp) / "dedup.sqlite")
            sk = stable_source_key("g1@chatroom", 42, 1797500000)
            tk = stable_task_key("g1@chatroom", "提交实验报告", "homework")
            self.assertIsNone(store.is_seen(sk, tk))
            store.record_synced(sk, tk, "g1@chatroom", status="synced", dida_task_id="t1", now=100)
            seen = store.is_seen(sk)
            self.assertEqual(seen["dida_task_id"], "t1")
            # Compensation retry queue
            store.enqueue_retry("sk2", "g1@chatroom", "create", {"title": "测试"}, "timeout", now=100)
            self.assertEqual(len(store.due_retries(now=120)), 0)
            self.assertEqual(len(store.due_retries(now=200)), 1)

    def test_dida_match_and_write_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = DedupStore(Path(tmp) / "dedup.sqlite")
            cand_cancel = {"chat_id": "g1@chatroom", "local_id": 1, "sent": 100, "title": "取消周三班会", "kind": "activity", "action": "cancel"}
            self.assertEqual(match_candidate(cand_cancel, [], store)["decision"], "manual_review")

            sk = stable_source_key("g1@chatroom", 2, 200)
            cand_done = {"chat_id": "g1@chatroom", "local_id": 2, "sent": 200, "title": "提交实验报告", "kind": "homework", "action": "create"}
            existing_done = [{"id": "t99", "projectId": "p1", "title": "提交实验报告", "completed": True, "markers": {sk}}]
            self.assertEqual(match_candidate(cand_done, existing_done, store)["decision"], "skip_completed")

            # Dry run by default never calls client
            cand_new = {"chat_id": "g1@chatroom", "local_id": 3, "sent": 300, "title": "提交数据库作业", "kind": "homework", "action": "create", "deadline": {"date": "2026-12-20"}}
            res = sync_candidates(None, [cand_new], [], "p1", store, dry_run=True, now=300)
            self.assertEqual(res["mode"], "dry_run")
            self.assertEqual(res["created"], 0)
            self.assertEqual(res["items"][0]["decision"], "preview_create")

            # Fake live client with read-back verification
            class FakeDida:
                def __init__(self):
                    self.tasks = []

                def create_task(self, pid, title, content, due_date=None, tags=None):
                    t = {"id": "t_new", "projectId": pid, "title": title, "content": content, "completed": False, "markers": {stable_source_key("g1@chatroom", 3, 300)}}
                    self.tasks.append(t)
                    return t

                def load_tasks(self, pids, now=None):
                    return list(self.tasks)

            fake = FakeDida()
            res_live = sync_candidates(fake, [cand_new], [], "p1", store, dry_run=False, now=300)
            self.assertEqual(res_live["created"], 1)
            self.assertEqual(len(store.recent_ops()), 1)

    def test_single_instance_guard_and_lockfile(self):
        self.assertTrue(len(expected_upstream_revision()) >= 7)
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "app.lock"
            with SingleInstanceGuard(lock):
                g2 = SingleInstanceGuard(lock)
                self.assertFalse(g2.acquire())
            # Released after context exit
            with SingleInstanceGuard(lock):
                pass

    def test_scheduled_sync_mode_gating(self):
        import json
        from scheduled import run
        seen_cmds = []

        def fake_runner(cfg, args):
            seen_cmds.append((args.command, getattr(args, "write", False)))
            return {"sync":{"mode":"write" if args.write else "dry_run"}, "groups": [{"status": "ok", "candidates": 1, "review": 0}]}, 0

        now = 1797480000  # inside 07:00-23:00 CST window
        with tempfile.TemporaryDirectory() as tmp:
            for idx, (extra, expected) in enumerate([
                ({}, ("preview", False)),  # no Dida configured -> graceful preview fallback
                ({"useExistingDidaDpapi": True}, ("audit", False)),
                ({"syncMode": "sync_preview"}, ("sync", False)),
                ({"syncMode": "sync_live"}, ("sync", False)),  # missing confirmProductionWrite -> stays dry-run!
                ({"syncMode": "sync_live", "confirmProductionWrite": True}, ("sync", True)),
            ]):
                cfg = Path(tmp) / f"cfg{idx}.json"
                cfg.write_text(json.dumps({"groups": {"g1": "demo@chatroom"}, **extra}), encoding="utf-8")
                seen_cmds.clear()
                report, code = run(cfg, now, runner=fake_runner)
                self.assertEqual(code, 0)
                self.assertEqual(seen_cmds, [expected])


if __name__ == "__main__":
    unittest.main()
