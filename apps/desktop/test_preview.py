import unittest
from preview import read_pages, search, preview


def page(chat, offset, start, end):
    high = 1801 - offset
    return dict(chat_id=chat, has_more=high > 300, next_offset=offset+300,
                messages=[dict(timestamp=i, local_id=i, text="提交报告" if i == 1 else "闲聊")
                          for i in range(max(1, high-299), high+1)])


class TestPreview(unittest.TestCase):
    def read(self, fn=page, **kw):
        return read_pages(fn, "demo", {"demo"}, 0, 1801, **kw)

    def test_busy(self):
        rows = self.read()
        self.assertEqual([r["timestamp"] for r in rows], list(range(1, 1802)))
        self.assertEqual(search(rows, "报告"), ["提交报告"])
        self.assertEqual(len(preview(rows)), 1)

    def test_denied(self):
        with self.assertRaises(PermissionError):
            read_pages(self.fail, "x", set(), 0, 1)

    def test_wrong_group(self):
        with self.assertRaises(PermissionError):
            self.read(lambda *a: dict(page(*a), chat_id="other"))

    def test_budget(self):
        with self.assertRaises(ValueError):
            self.read(max_pages=1)

    def test_bad_offset(self):
        with self.assertRaises(ValueError):
            self.read(lambda *a: dict(page(*a), next_offset=0))

    def test_collision(self):
        def conflict(*a):
            p = page(*a)
            p["messages"][1] = dict(p["messages"][0], text="冲突")
            return p
        with self.assertRaises(ValueError):
            self.read(conflict)
