import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

if __name__ == "__main__" and sys.argv[1:] == ["fixture"]:
    import json
    names = ["filter_tasks", "list_completed_tasks_by_date"]
    for line in sys.stdin:
        req = json.loads(line)
        if "id" not in req:
            continue
        if req["method"] == "initialize":
            result = {"protocolVersion": "2025-03-26"}
        elif req["method"] == "tools/list":
            result = {"tools": [{"name": name} for name in names]}
        else:
            assert req["params"]["name"] == names.pop(0)
            tasks = [] if names else [{"projectId":"test", "id":"sample", "title":"周五提交实验报告"}]
            result = {"structuredContent":{"tasks": tasks}}
        print(json.dumps({"jsonrpc":"2.0", "id":req["id"], "result":result}), flush=True)
    sys.exit(0)

from connect import execute
from test_audit import run


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.config = {"reader": [sys.executable, "-I", str(Path(__file__).with_name("demo_provider.py"))],
                       "groups": {"g1": "demo@chatroom"}, "projects": ["test"],
                       "ticktick": [sys.executable, "-I", str(Path(__file__).resolve()), "fixture"]}
        self.args = SimpleNamespace(command="audit", end=1800000400, group="g1",
                                    keyword="报告", hours=1, voice=False)

    def test_two_processes(self):
        output, code = execute(self.config, self.args)
        self.assertEqual(code, 0)
        self.assertEqual(output["summary"]["review"], 1)
        self.assertNotIn("实验报告", str(output))
        group = output["groups"][0]
        self.assertEqual(group["counts"]["messages"], 301)
        self.assertEqual(group["matched"], 1)
        self.assertEqual(group["reviewReasons"], {"title_match": 1})
        self.assertNotIn("counts", output["summary"])
        self.assertNotIn("demo@chatroom", str(output))

    def test_query_without_tasks(self):
        del self.config["ticktick"]
        self.args.command = "search"
        self.assertEqual(execute(self.config, self.args)[0]["results"], ["周五提交实验报告"])

    def test_short_reply(self):
        row = run("改到周五", quoted={"text":"请提交实验报告"})[0]
        self.assertEqual((row["action"], row["status"]), ("reschedule", "review"))
        self.assertEqual(run("收到", quoted={"text":"请提交实验报告"}), [])

    def test_resources(self):
        for kind in ("file", "link", "merged_forward"):
            self.assertEqual(run("课件", type=kind)[0]["status"], "review")
        self.assertEqual(run("语音", type="voice", voice_text="请提交实验报告")[0]["status"], "review")
