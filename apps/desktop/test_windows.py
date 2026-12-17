import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from local_client import LocalClient
from dashboard import render


class WindowTests(unittest.TestCase):
    def test_split(self):
        client = LocalClient(None, {"demo"})
        calls = []
        def page(chat, offset, start, end):
            calls.append((start, end))
            data = dict(chat_id=chat, total_matched=30001 if end-start>1 else 1,
                        has_more=end-start>1, messages=[dict(local_id=start, timestamp=start,
                        text="请提交实验报告")])
            return {"content":[{"type":"text","text":json.dumps({"data":data})}]}
        client._page = page
        rows = client.reconcile("demo", 100, 103, [])
        self.assertEqual(len(rows), 2)
        self.assertEqual(calls, [(100,103),(100,101),(102,103)])

    def test_single_second(self):
        client = LocalClient(None, {"demo"})
        data = dict(chat_id="demo", total_matched=30001, has_more=True, messages=[])
        client._page = lambda *_: {"content":[{"type":"text","text":json.dumps({"data":data})}]}
        with self.assertRaises(ValueError):
            client.reconcile("demo", 1, 1, [])

    def test_dashboard(self):
        html = render(["<script>"], [{"result":"failed", "attempted":100}], 101)
        self.assertNotIn("<script>", html)
        self.assertIn("待重试", html)

    def test_empty_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "my config.json"
            config.write_text(json.dumps({"groups":{"g1":"private@chatroom"}}))
            subprocess.run([sys.executable, str(Path(__file__).with_name("scheduled.py")),
                            str(config), "--dashboard"], check=True, capture_output=True)
            html = Path(str(config)+".audit.html").read_text(encoding="utf8")
            self.assertNotIn("private@chatroom", html)
            self.assertIn("未运行", html)
