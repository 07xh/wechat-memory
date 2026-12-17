import json
from pathlib import Path
import tempfile
import threading
import unittest
from resources import resources


def pack(data):
    return {"content": [{"type": "text", "text": json.dumps({"data": data})}]}


class Resources(unittest.TestCase):
    allowed = {"demo"}
    tools = {"wechat_read_file"}
    timeout = 5
    lock = threading.Lock()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.file = self.root / "report.txt"
        self.file.write_bytes(b"abc")
        self.rows = [dict(type="file", file_name=self.file.name, timestamp=1, local_id=2,
                          text="file", file_path=str(self.file), file_exists=True)]
        self.calls = 0

    def _page(self, *args, media):
        return pack(dict(chat_id="demo", messages=self.rows, has_more=False))

    def _rpc(self, method, params):
        self.calls += 1
        self.assertEqual(params["name"], "wechat_read_file")
        self.assertEqual(params["arguments"]["path_or_name"], str(self.file))
        return pack(dict(ok=True, kind="text", text="abc", offset_chars=0, has_more=False,
                         meta=dict(path=str(self.file), size_bytes=3)))

    def get(self, cmd="file", item="1-2"):
        return resources(self, "demo", 0, 10, cmd, item, str(self.root), 0)

    def test_listing(self):
        self.rows.append(dict(type="image", timestamp=2, local_id=3, text="[图片]"))
        result = self.get("resources")
        self.assertEqual(result["total"], 2)
        self.assertNotIn(str(self.root), str(result))
        self.assertEqual(self.calls, 0)

    def test_file(self):
        self.assertEqual(self.get()["text"], "abc")

    def test_duplicate(self):
        self.rows.append(dict(self.rows[0], local_id=4))
        with self.assertRaises(PermissionError):
            self.get()
        self.assertEqual(self.calls, 0)

    def test_outside(self):
        self.root = self.root / "other"
        self.root.mkdir()
        with self.assertRaises(PermissionError):
            self.get()
        self.assertEqual(self.calls, 0)
