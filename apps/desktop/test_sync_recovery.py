"""Offline regressions. No real account, cloud or Dida requests."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from dedup_store import DedupStore
from dida_client import DidaError, match_candidate, sync_candidates
from remote_worker import poll_once
from cloud_link import BASE
from scheduled import run, DAY
from test_audit import run as classify_message


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = DedupStore(self.root / "state.sqlite")
        self.now = 1800000000
        self.c = classify_message(sender="A")[0]
        self.client = Mock()
        self.plan = match_candidate(self.c, [], now=self.now)

    def sync(self, tasks=(), delay=0, preview=False):
        return sync_candidates(self.client, [self.c], list(tasks), "demo", self.db,
                               now=self.now + delay, dry_run=preview)

    def reserve(self):
        self.db.claim_source(self.plan["source_key"], self.plan["task_key"], "demo", now=self.now)

    def test_sender(self):
        for sender, decision in [("A", "create"), ("B", "manual_review")]:
            plan = match_candidate(self.c, [], now=self.now, allowed_senders={sender})
            self.assertEqual(plan["decision"], decision)

    def test_review_wins_over_markers_and_titles(self):
        self.c = classify_message("年级大会改到周五下午三点")[0]
        self.assertEqual(self.c["action"], "reschedule")
        key = match_candidate(self.c, [])["source_key"]
        for markers in [set(), {key}]:
            report = self.sync([dict(id="t", projectId="demo", title=self.c["title"], markers=markers)])
            self.assertEqual(report["manual_review"], 1)
        self.assertEqual(len(self.db.pending_reviews()), 1)
        self.assertFalse(self.client.mock_calls)

    def test_pending_blocks_progress(self):
        self.reserve()
        self.assertEqual(self.sync(delay=899)["failed"], 1)
        self.assertFalse(self.client.mock_calls)

    def test_unconfirmed_goes_to_review_once(self):
        self.reserve()
        self.sync(delay=901, preview=True)
        self.assertEqual(self.db.pending_reviews(), [])
        self.assertEqual(self.sync(delay=901)["manual_review"], 1)
        self.sync(delay=902)
        self.assertEqual(len(self.db.pending_reviews()), 1)
        self.assertFalse(self.client.mock_calls)

    def test_timeout_then_readback(self):
        self.client.create_task.side_effect = DidaError("timeout")
        self.assertEqual(self.sync()["failed"], 1)
        key = self.plan["source_key"]
        hit = dict(id="t", projectId="demo", markers={key}, title=self.c["title"])
        self.c.update(status="review", reviewReason="title_match")
        self.assertEqual(self.sync([hit], 901)["failed"], 0)
        self.assertEqual(self.db.is_seen(key)["status"], "synced")
        self.assertEqual(self.db.due_retries(self.now + DAY), [])
        self.client.create_task.assert_called_once()

    def test_forward_overflow_is_visible(self):
        row = classify_message(type="forward", forwarded_messages=[{"text": "x"}] * 51)[0]
        self.assertEqual(row["reviewReason"], "truncated_forward")

    def test_format_and_alias_preserve_coverage(self):
        path = self.root / "local.json"
        now = 1800000400
        reader = Mock(return_value=({"groups": [{"status": "ok"}]}, 0))
        for i, alias in enumerate(["before", "after"]):
            path.write_text(json.dumps({"groups": {alias: "demo@chatroom"}}, indent=i))
            run(path, now + 8 * DAY * i, reader)
        self.assertEqual(reader.call_args.args[1].end, now + 6 * DAY)

    def test_final_review_counts_and_health(self):
        import sys
        path = self.root / "local.json"
        config = dict(groups={"a": "demo@chatroom"}, projects=["demo"], syncMode="sync_preview",
                      reader=[sys.executable, "-I", str(Path(__file__).with_name("demo_provider.py"))],
                      allowedSenders=["other"], dedupDb=str(self.root / "state.sqlite"))
        path.write_text(json.dumps(config))
        with patch("dida_client.load_dida_token", return_value="test"), patch("dida_client.DidaHttpClient") as dida:
            dida.return_value.load_tasks.return_value = []
            run(path, 1800000400)
            row = run(path, 1800000400, status=True)[0]["groups"][0]
            self.assertEqual(row["review"], 1)
            self.assertEqual(row["reviewReasons"], {"sender_not_whitelisted": 1})
            self.assertEqual(row["lastAttempt"], "ok")

    def test_content_requires_separate_permission(self):
        for tool in ("search_messages", "recent_messages"):
            query = {"id": "q_" + "1"*32, "tool": tool}
            with patch("remote_worker._http_json", return_value={"query": query}), patch(
                    "remote_worker.execute_remote_query") as read:
                result = poll_once(BASE, "test", {"remoteTools": [tool]})
                self.assertEqual(result["status"], "failed")
                read.assert_not_called()
