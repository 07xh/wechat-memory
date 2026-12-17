import json
import unittest
from audit import audit, decode
from preview import search


def run(text="周五提交实验报告", tasks=(), **extra):
    row = dict(local_id=1, timestamp=1800000000, text=text, **extra)
    page = dict(chat_id="demo", messages=[row, row], has_more=False)
    result = {"content": [{"type": "text", "text": json.dumps({"data": page})}]}
    return audit(lambda *_: result, "demo", {"demo"}, 1799990000, 1800010000, tasks)


class AuditTests(unittest.TestCase):
    def test_duplicate_and_deadline(self):
        rows = run()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "homework")
        self.assertEqual(rows[0]["deadline"]["date"], "2027-01-15")

    def test_no_automatic_merge(self):
        row = run(tasks=[{"id": k, "title": "周五提交实验报告"} for k in "aba"])[0]
        self.assertEqual((row["status"], row["matches"]), ("review", 2))

    def test_quote(self):
        self.assertEqual(run(quoted={"text": "旧通知"})[0]["status"], "review")

    def test_chat(self):
        self.assertEqual(run("谢谢大家"), [])

    def test_failure(self):
        for result in [{"isError": True}, {"content": []}]:
            with self.assertRaises(ValueError):
                decode(result)

    def test_redaction(self):
        self.assertNotIn("13800000000", search([{"text": "联系13800000000"}], "联系")[0])

    def test_cancel(self):
        self.assertEqual(run("取消周五的期末考试")[0]["status"], "review")
