from pathlib import Path
import tempfile
import unittest

from review import build_plan, write_report
from test_audit import run
import test_connect
from connect import execute


class Review(unittest.TestCase):
    def plan(self, rows, tasks=()):
        return build_plan({"g1": rows}, tasks, 1800000000)

    def test_distinct_sources(self):
        rows = run()
        other = dict(rows[0], source="different")
        result = self.plan(rows + rows + [other])
        self.assertEqual(result["counts"]["duplicate"], 2)

    def test_completed(self):
        item = self.plan(run(), [{"id":"a", "title":"实验报告", "completed":True}])["items"][0]
        self.assertEqual(item["decision"], "duplicate")
        self.assertIn("已完成", item["reasons"][0])

    def test_ambiguous(self):
        tasks = [{"id":("p", i), "title":"实验报告"} for i in (1, 2)]
        self.assertEqual(self.plan(run(), tasks)["counts"]["review"], 1)

    def test_action(self):
        rows = run("取消周五的期末考试")
        self.assertEqual(self.plan(rows)["items"][0]["decision"], "review")

    def test_due(self):
        self.assertEqual(self.plan(run())["counts"]["new"], 1)
        self.assertEqual(self.plan(run("请提交实验报告"))["counts"]["review"], 1)
        past = build_plan({"g1":run()}, [], 1900000000)
        self.assertEqual(past["counts"]["review"], 1)

    def test_local_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.html"
            plan = self.plan([dict(run()[0], title="<script>alert(1)</script>")])
            write_report(plan, path)
            html = path.read_text(encoding="utf-8")
            self.assertNotIn("<script>", html)
            self.assertNotIn(run()[0]["source"], html)
            with self.assertRaises(FileExistsError):
                write_report(plan, path)

    def test_both_providers(self):
        obj = test_connect.ConnectionTests()
        obj.setUp()
        obj.args.command = "plan"
        plan, code = execute(obj.config, obj.args)
        self.assertEqual(code, 0)
        self.assertEqual(plan["counts"]["duplicate"], 1)
