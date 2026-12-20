import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from scheduled import run, DAY, TZ


class Scheduled(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "config.json"
        self.path.write_text(json.dumps({"groups":{"a":"alpha@chatroom","b":"beta@chatroom"}}))
        self.now = int(datetime(2026,12,17,7,tzinfo=TZ).timestamp())
        self.calls = []
        self.failed = set()

    def runner(self, config, args):
        self.calls.append((list(config["groups"]), args.hours, args.end))
        return {"groups":[{"status":"read_error" if k in self.failed else "ok",
                           "candidates":1,"review":0} for k in config["groups"]]}, 0

    def check(self, delta=0):
        return run(self.path, self.now + delta, self.runner)

    def test_window(self):
        self.assertEqual(self.check(-1)[0]["status"], "quiet")
        self.assertEqual(self.check(16*3600)[0]["status"], "ok")
        self.assertEqual(self.check(16*3600+900)[0]["status"], "quiet")
        self.assertEqual(len(self.calls), 1)

    def test_first_and_repeat(self):
        self.check()
        self.assertEqual(self.calls[0][1], 72)
        self.assertEqual(self.check(120)[0]["status"], "cached")
        self.check(900)
        self.assertEqual(self.calls[-1][1], 2)

    def test_partial(self):
        self.failed.add("b")
        self.assertEqual(self.check()[1], 2)
        self.failed.clear()
        self.assertEqual(self.check(5)[1], 0)
        self.assertEqual(self.calls[-1][0], ["b"])

    def test_long_gap(self):
        self.check()
        self.assertEqual(self.check(10*DAY)[0]["status"], "catching_up")
        self.assertEqual(self.calls[-1][2], self.now + 6*DAY)
        self.assertEqual(self.check(10*DAY+900)[0]["status"], "ok")
        self.assertLessEqual(max(c[1] for c in self.calls), 168)

    def test_provider_failure(self):
        def fail(*args):
            raise RuntimeError
        self.assertEqual(run(self.path,self.now,fail)[1],1)
        result = run(self.path,self.now,status=True)[0]
        self.assertNotIn("through", result["groups"][0])
        self.assertNotIn("chatroom", str(result))
        self.assertEqual(self.check(DAY)[1],0)
        self.assertEqual(self.calls[-1][1],96)

    def test_overnight_late_arrival(self):
        self.check(16*3600)
        self.check(DAY)
        self.assertEqual(self.calls[-1][1], 24)

    def test_malformed_group_does_not_block_healthy_group(self):
        def partial(config, args):
            return {"groups": [{"status":"ok"}, {"status":"ok","candidates":-1}]}, 0
        self.assertEqual(run(self.path, self.now, partial)[1], 2)
        self.assertEqual(self.check(4)[1], 0)
        self.assertEqual(self.calls[-1][0], ["b"])
