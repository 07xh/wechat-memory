"""No live accounts, tasks or network."""
from datetime import datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from audit import audit
from preview import read_pages
import cloud_poll
from cloud_link import poll_health
from scheduled import run, TZ


class RecoveryTests(unittest.TestCase):
    def test_burst_with_transient_empty_page(self):
        ts = int(datetime(2026, 12, 16, 11, 33, tzinfo=TZ).timestamp())
        rows = [dict(timestamp=ts+i-150, local_id=i,
                     text="通知：周三16:00第一报告厅召开年级大会，全体到场，15:50集合" if i == 150 else "收到")
                for i in range(300)]
        calls = []

        def fetch(chat, offset, *_):
            calls.append(offset)
            batch = [] if calls == [0, 73] else rows[offset:offset+73]
            end = offset + len(batch)
            data = dict(chat_id=chat, messages=batch, offset=offset, next_offset=end,
                        total_matched=300, has_more=end < 300)
            return {"content": [{"type": "text", "text": json.dumps({"data": data})}]}

        result = audit(fetch, "demo", {"demo"}, ts-200, ts+200, [])
        self.assertEqual(calls, [0, 73, 73, 146, 219, 292])
        self.assertEqual([item["sent"] for item in result], [ts])

    def test_gap_never_skipped(self):
        calls = []
        def fetch(chat, offset, *_):
            calls.append(offset)
            return dict(chat_id=chat, messages=[], has_more=True, next_offset=12)
        with self.assertRaises(ValueError):
            read_pages(fetch, "demo", {"demo"}, 0, 1)
        self.assertEqual(calls, [0, 0])

    def test_retry_only_failed_group(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / "demo.json"
            cfg.write_text(json.dumps({"groups": {"g1": "a", "g2": "b"}}))
            now = int(datetime(2026,12,16,11,33,tzinfo=TZ).timestamp())
            calls = []
            def runner(config, args):
                calls.append(list(config["groups"]))
                ok = dict(status="ok", candidates=1, review=1)
                if len(calls) == 1:
                    return {"groups": [ok, {"status": "unavailable"}]}, 2
                return {"groups": [ok]}, 0
            first, code = run(cfg, now, runner)
            self.assertEqual((code, first["candidates"], first["review"]), (2, 1, 1))
            self.assertEqual(run(cfg, now+120, runner)[1], 0)
            self.assertEqual(calls, [["g1","g2"], ["g2"]])

    def test_background_reconnect_and_backoff_without_window(self):
        folder = Path(cloud_poll.__file__).resolve().parent
        states = [OSError(), OSError()] + [{}]*10 + [{"status": "completed"}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                cloud_poll, "payload", side_effect=[PermissionError()] + [folder]*len(states) + [None]), patch.object(
                cloud_poll.cloud_link, "scope", return_value={"groups": {}}), patch.object(
                cloud_poll.cloud_link, "token", return_value="demo"), patch.object(
                cloud_poll.cloud_link, "poll_once", side_effect=states), patch.object(
                cloud_poll.time, "sleep") as sleep:
            root = Path(tmp)
            cloud_poll._poll(root, root/"demo", [0])
            delays = [c.args[0] for c in sleep.call_args_list]
            self.assertEqual(delays[:3], [5, 12, 24])
            self.assertEqual(delays[-2:], [10, .5])
            stamp = json.loads((root/"poll.json").read_bytes())["ts"]
            self.assertEqual(poll_health(root, stamp), "已连接")
            self.assertEqual(poll_health(root, stamp+151), "心跳过期")
