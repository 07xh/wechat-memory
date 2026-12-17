import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from dida_client import sync_candidates
from remote_worker import MAX_RESULT_BYTES, _trim_result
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
        result = _trim_result({"items": ["测试" * 300] * 12})
        self.assertTrue(result["truncated"])
        self.assertTrue(result["items"])
        self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()), MAX_RESULT_BYTES)
