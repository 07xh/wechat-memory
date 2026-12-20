import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import cloud_poll
import cloud_link
from preview import read_pages
from remote_worker import MAX_RESULT_BYTES, message_page


class Pages(unittest.TestCase):
    allowed = {"demo@chatroom"}
    lock = threading.Lock()
    timeout = 5
    size = 301
    long = False

    def _page(self, chat, offset, start, end, limit):
        self.assertEqual(end, 1800000000)
        high = self.size - offset
        rows = [dict(timestamp=end, text=f"通知{i}" + ("课" * 580 if self.long else ""))
                for i in range(max(1, high-limit+1), high+1)]
        data = dict(chat_id=chat, messages=rows, has_more=high > limit, offset=offset,
                    total_matched=self.size, next_offset=offset+len(rows))
        return {"content":[{"type":"text","text":json.dumps({"data":data})}]}

    def collect(self, keyword=None):
        cursor = None
        output = []
        for i in range(150):
            result = message_page(self, "demo@chatroom", "g1", 168, 1800000000+i, cursor, keyword)
            self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()), MAX_RESULT_BYTES)
            output.extend(result["items"])
            cursor = result["next_cursor"]
            if cursor is None:
                return output
        self.fail("pagination loop")

    def test_complete(self):
        self.assertCountEqual([r["内容"] for r in self.collect()], [f"通知{i}" for i in range(1,302)])

    def test_byte_limit(self):
        self.long = True
        self.size = 65
        self.assertCountEqual([r["内容"].split("课")[0] for r in self.collect()],
                              [f"通知{i}" for i in range(1,66)])

    def test_sparse_search(self):
        self.assertCountEqual([r["text"] for r in self.collect("通知9")],
                         [f"通知{i}" for i in range(90,100)]+["通知9"])

    def test_bad_cursor(self):
        for cursor in ("bad", "1800000000.0.0.999", "1800000001.0.0.-1"):
            with self.assertRaises(ValueError):
                message_page(self, "demo@chatroom", "g1", 168, 1800000000, cursor, None)

    def test_partial_local_page(self):
        for extra in (dict(offset=30), dict(truncated=True)):
            with self.assertRaises(ValueError):
                read_pages(lambda *a: dict(chat_id="g", messages=[], has_more=False, **extra),
                           "g", {"g"}, 0, 1)

    def test_no_duplicate_worker(self):
        with patch.object(cloud_link,"managed",return_value=True), patch.object(threading,"Thread") as worker:
            cloud_link.start_remote(Path("demo"), lambda _: None)
            worker.assert_not_called()

    def test_independent_poll(self):
        folder = Path(cloud_poll.__file__).resolve().parent
        with tempfile.TemporaryDirectory() as d, patch.object(cloud_poll,"payload",side_effect=[folder,folder,None]), \
                patch.object(cloud_link,"scope",return_value={"groups":{}}), \
                patch.object(cloud_link,"token",return_value="demo"), \
                patch.object(cloud_link,"poll_once",side_effect=[OSError(),{"status":"idle"}]), \
                patch.object(cloud_poll.time,"sleep") as sleep:
            cloud_poll._poll(Path(d),Path("config"),[0])
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[12,6])
            self.assertEqual(json.loads((Path(d)/"poll.json").read_text())["status"],"idle")

    def test_shared_page_contract(self):
        from preview import validate_page
        page = dict(chat_id="g", messages=[{}], has_more=True, next_offset=1)
        self.assertEqual(validate_page(page, "g", 0, 30)[1], 1)
        for bad in (dict(next_offset=True), dict(offset=False), dict(total_matched=1),
                    dict(truncated=True), dict(has_more=1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_page(dict(page, **bad), "g", 0, 30)

    def test_partial_task_lists_cannot_be_used_for_dedup(self):
        from dida_client import DidaError, extract_complete_list
        for key in ("has_more", "hasMore", "nextCursor", "next_cursor", "truncated"):
            with self.subTest(key=key), self.assertRaises(DidaError):
                extract_complete_list({"tasks": [], key: True})
