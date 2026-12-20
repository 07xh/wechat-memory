import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from connect import sanitized_env
from dedup_store import DedupStore, stable_source_key, stable_task_key
from dida_client import match_candidate, sync_candidates
from remote_worker import MAX_RESULT_BYTES, message_page, poll_once, validate_cloud_url
from scheduled import run


class SyncRegressionTests(unittest.TestCase):
    def test_preview_does_not_record_completion_or_queue_review(self):
        store = Mock()
        plans = [dict(source_key="s", task_key="t", decision=d, reason="fixture")
                 for d in ("skip_completed", "manual_review")]
        with patch("dida_client.match_candidate", side_effect=plans):
            sync_candidates(None, [{}, {}], [], "demo", store)
        self.assertEqual(store.mock_calls, [])

    def test_retry_only_failed_group_in_current_slot(self):
        now = 1797480000
        calls = []

        def fake(config, args):
            calls.append(list(config["groups"]))
            self.assertTrue(args.write)
            failed = len(calls) == 1
            groups = [{"status": "ok"}]
            if failed:
                groups.append({"status": "write_failed"})
            return {"sync": {"mode": "write", "failed": int(failed)},
                    "groups": groups}, 2 if failed else 0

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "demo.json"
            path.write_text(json.dumps({"groups": {"a": "a@chatroom", "b": "b@chatroom"},
                                        "syncMode": "sync_live", "confirmProductionWrite": True}))
            self.assertEqual(run(path, now, runner=fake)[1], 2)
            self.assertEqual(run(path, now, runner=fake, status=True)[0]["groups"][0]["through"], now)
            self.assertEqual(run(path, now, runner=fake)[1], 0)
            self.assertEqual(calls, [["a", "b"], ["b"]])

    def test_multibyte_result_fits_response(self):
        items = [str(i) + "测试" * 300 for i in range(12)]
        page = {"消息": items, "更早偏移": None, "total": len(items)}
        cursor = None
        collected = []
        with patch("remote_worker.timeline", return_value=page):
            for i in range(len(items)):
                result = message_page(None, "demo", "g1", 24, 1800000000, cursor, None)
                self.assertTrue(result["items"])
                self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()), MAX_RESULT_BYTES)
                collected.extend(result["items"])
                cursor = result["next_cursor"]
                if i == 0:
                    self.assertTrue(result["has_more"])
                    self.assertIsNotNone(cursor)
                if cursor is None:
                    break
        self.assertIsNone(cursor)
        self.assertEqual(collected, items)

    def test_sanitized_env_strips_sensitive_tokens(self):
        cleaned = sanitized_env({
            "PATH": "/usr/bin",
            "WECHAT_CLOUD_DEVICE_TOKEN": "secret-device",
            "DIDA365_MCP_TOKEN": "secret-dida",
            "ADMIN_API_TOKEN": "secret-admin",
            "MCP_TOKEN": "secret-mcp",
        })
        self.assertEqual(cleaned, {"PATH": "/usr/bin"})

    def test_remote_worker_url_and_payload_validation(self):
        self.assertEqual(validate_cloud_url("https://example.workers.dev/"), "https://example.workers.dev")
        self.assertEqual(validate_cloud_url("http://127.0.0.1:8787"), "http://127.0.0.1:8787")
        with self.assertRaises(ValueError):
            validate_cloud_url("http://evil.example.com")
        with self.assertRaises(ValueError):
            validate_cloud_url("file:///etc/passwd")

        # Malformed qid (path traversal) is rejected before hitting complete endpoint
        bad_q = {"id": "../admin/devices", "tool": "group_stats", "params": {"group_alias": "g1"}}
        with patch("remote_worker._http_json", return_value={"query": bad_q}) as http:
            res = poll_once("https://example.workers.dev", "tok", {"groups": {"g1": "g1@chatroom"}, "remoteTools": ["group_stats"]})
            self.assertEqual(res["error"], "invalid_query_id")
            self.assertEqual(http.call_count, 1)

        # Missing remoteTools fails closed without starting reader
        ok_q = {"id": "q_" + "a" * 32, "tool": "group_stats", "params": {"group_alias": "g1"}}
        with patch("remote_worker._http_json", return_value={"query": ok_q}), patch("remote_worker.start") as start:
            res = poll_once("https://example.workers.dev", "tok", {"groups": {"g1": "g1@chatroom"}})
            self.assertEqual(res["status"], "failed")
            start.assert_not_called()

        # Non-dict params never crashes polling
        bad_params_q = {"id": "q_" + "b" * 32, "tool": "group_stats", "params": ["not-a-dict"]}
        with patch("remote_worker._http_json", return_value={"query": bad_params_q}), patch("remote_worker.start") as start:
            res = poll_once("https://example.workers.dev", "tok", {"groups": {"g1": "g1@chatroom"}, "remoteTools": ["group_stats"]})
            self.assertEqual(res["status"], "failed")
            start.assert_not_called()

    def test_dida_auto_create_gates_and_review_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = DedupStore(Path(tmp) / "dedup.sqlite")
            now = 1797500000  # 2026-12-17 CST
            # Missing deadline -> manual_review
            c_no_due = {"chat_id": "g1@chatroom", "local_id": 1, "sent": now, "title": "提交实验报告", "kind": "homework", "action": "create"}
            self.assertEqual(match_candidate(c_no_due, [], store, now=now)["reason"], "missing_deadline")

            # Expired deadline -> manual_review
            c_expired = dict(c_no_due, local_id=2, deadline={"date": "2026-12-01"})
            self.assertEqual(match_candidate(c_expired, [], store, now=now)["reason"], "deadline_expired")

            # Short subject -> manual_review
            c_short = dict(c_no_due, local_id=3, title="交", deadline={"date": "2026-12-25"})
            self.assertEqual(match_candidate(c_short, [], store, now=now)["reason"], "subject_too_short")

            # Live sync persists manual_review items in review_queue
            class FakeDida:
                def create_task(self, *a, **k):
                    raise AssertionError("should not create")
                def load_tasks(self, *a, **k):
                    return []

            res = sync_candidates(FakeDida(), [c_no_due, c_expired], [], "p1", store, dry_run=False, now=now)
            self.assertEqual(res["created"], 0)
            self.assertEqual(res["manual_review"], 2)
            self.assertEqual(len(store.pending_reviews()), 2)

    def test_recurring_task_key_and_cross_group_batch_dedup(self):
        k1 = stable_task_key("g1@chatroom", "提交实验报告", "homework", due_date="2026-12-20")
        k2 = stable_task_key("g1@chatroom", "提交实验报告", "homework", due_date="2026-12-27")
        self.assertNotEqual(k1, k2)

        with tempfile.TemporaryDirectory() as tmp:
            store = DedupStore(Path(tmp) / "dedup.sqlite")
            now = 1797500000
            c1 = {"chat_id": "g1@chatroom", "local_id": 10, "sent": now, "title": "提交数据库作业", "kind": "homework", "action": "create", "deadline": {"date": "2026-12-25"}}
            c2 = {"chat_id": "g2@chatroom", "local_id": 20, "sent": now, "title": "提交数据库作业", "kind": "homework", "action": "create", "deadline": {"date": "2026-12-25"}}
            res = sync_candidates(None, [c1, c2], [], "p1", store, dry_run=True, now=now)
            self.assertEqual(res["items"][0]["decision"], "preview_create")
            self.assertEqual(res["items"][1]["decision"], "manual_review")
            self.assertEqual(res["items"][1]["reason"], "duplicate_subject_in_batch")

    def test_reschedule_idempotency_and_atomic_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = DedupStore(Path(tmp) / "dedup.sqlite")
            now = 1797500000
            sk = stable_source_key("g1@chatroom", 50, now)
            tk = stable_task_key("g1@chatroom", "班会", "activity", due_date="2026-12-28")
            # Atomic claim prevents concurrent second writer
            self.assertTrue(store.claim_source(sk, tk, "g1@chatroom", due_date="2026-12-28T23:59:00+08:00", now=now))
            self.assertFalse(store.claim_source(sk, tk, "g1@chatroom", due_date="2026-12-28T23:59:00+08:00", now=now))
            store.record_synced(sk, tk, "g1@chatroom", status="updated", dida_task_id="t1", now=now)

            # Re-running the same reschedule message is skipped (does not overwrite manual edits)
            cand_resched = {"chat_id": "g1@chatroom", "local_id": 50, "sent": now, "title": "班会", "kind": "activity", "action": "reschedule", "deadline": {"date": "2026-12-28"}}
            existing = [{"id": "t1", "projectId": "p1", "title": "班会", "completed": False, "markers": {tk}}]
            self.assertEqual(match_candidate(cand_resched, existing, store, now=now)["decision"], "skip_duplicate")

            # Reschedule hitting a completed task goes to manual_review
            cand_resched2 = {"chat_id": "g1@chatroom", "local_id": 51, "sent": now, "title": "班会", "kind": "activity", "action": "reschedule", "deadline": {"date": "2026-12-29"}}
            existing_done = [{"id": "t1", "projectId": "p1", "title": "班会", "completed": True, "markers": {tk}}]
            self.assertEqual(match_candidate(cand_resched2, existing_done, store, now=now)["decision"], "manual_review")
