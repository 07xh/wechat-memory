import json
import tempfile
import unittest
from pathlib import Path
from snapshot_run import run, BASE


class SnapshotRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = json.loads((BASE / "example.json").read_text(encoding="utf8"))
        self.save("groups", {"g1": "demo"})
        self.save("g1", self.data)

    def save(self, name, obj):
        (self.root / (name + ".json")).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf8")

    def status(self, force=False):
        return run(self.root, force)["groups"]["g1"]["status"]

    def test_cache_force_and_changed_tasks(self):
        self.assertEqual(self.status(), "ok")
        self.assertEqual(self.status(), "cached")
        self.assertEqual(self.status(True), "ok")
        self.data["tasks"] = []
        self.save("g1", self.data)
        self.assertEqual(run(self.root)["groups"]["g1"], dict(status="ok", review=0, candidates=1))

    def test_partial_retry(self):
        self.save("groups", {"g1": "demo", "g2": "other"})
        self.assertEqual(run(self.root)["exit_code"], 2)
        self.data["chat"] = "other"
        self.save("g2", self.data)
        self.assertEqual(run(self.root)["groups"]["g2"]["status"], "denied")
        block = self.data["pages"][0]["result"]["content"][0]
        block["text"] = block["text"].replace("demo", "other")
        self.save("g2", self.data)
        result = run(self.root)
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["groups"]["g1"]["status"], "cached")
        self.assertEqual(result["groups"]["g2"]["status"], "ok")

    def test_bad_input_preserves_last_success(self):
        self.status()
        self.save("g1", {"chat": "demo", "pages": []})
        self.assertEqual(run(self.root)["exit_code"], 1)
        self.save("g1", self.data)
        self.assertEqual(self.status(), "cached")

    def test_auth_before_cache(self):
        self.status()
        self.save("groups", {"g1": "other"})
        self.assertEqual(self.status(), "denied")

    def test_no_body_in_state(self):
        report = run(self.root)
        for forbidden in ["demo", "提交", "实验报告"]:
            self.assertNotIn(forbidden, str(report))
            self.assertNotIn(forbidden.encode(), (self.root / "audit.sqlite").read_bytes())

    def test_paths(self):
        self.save("groups", {"../escape": "demo"})
        with self.assertRaises(ValueError):
            run(self.root)

    def test_extra_invalid_page(self):
        self.data["pages"].append(False)
        self.save("g1", self.data)
        self.assertEqual(self.status(), "invalid")

    def test_process_exit_codes(self):
        import subprocess
        import sys
        def invoke(expected):
            result = subprocess.run([sys.executable, str(BASE / "snapshot_run.py"), str(self.root)],
                                    capture_output=True, timeout=15)
            self.assertEqual(result.returncode, expected)
            self.assertEqual(json.loads(result.stdout)["exit_code"], expected)
            self.assertEqual(result.stderr, b"")
        invoke(0)
        self.save("groups", {"g1": "demo", "g2": "other"})
        invoke(2)
        (self.root / "g1.json").unlink()
        invoke(1)
