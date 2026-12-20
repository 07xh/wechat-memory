import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import zipfile

from dedup_store import DedupStore
from install import switch, replace
from resources import resources
from test_audit import run
from test_resources import pack


class Extended(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_complex_notices(self):
        for text in ("周五下午三点开班会，四点交作业", "实验报告改为周六提交",
                     "已收齐，仍需周五补交实验报告", "周五提交作业，周日互评", "补充通知：明天查寝"):
            with self.subTest(text=text):
                self.assertEqual(run(text)[0]["status"], "review")
        self.assertEqual(run("明天下午4点宣讲会，全员参加")[0]["kind"], "activity")

    def test_extended_forward(self):
        parts = [{"text": "收到"}] * 55 + [{"text": "周五提交实验报告"}]
        row = run("转发", type="forward", forwarded_messages=parts)[0]
        self.assertEqual((row["kind"], row["status"]), ("homework", "review"))

    def test_extracted_media_never_auto_creates(self):
        for kind, field in [("file","file_text"), ("image","ocr_text"), ("voice","voice_text")]:
            row = run("附件", type=kind, **{field:"周五下午三点开班会"})[0]
            self.assertEqual((row["kind"], row["status"]), ("activity", "review"))

    def test_single_reservation_and_late_recovery(self):
        db = DedupStore(self.root / "db")
        with ThreadPoolExecutor(2) as pool:
            claims = list(pool.map(lambda key: db.claim_source(key, "task", "demo", now=0), ("x","y")))
        self.assertEqual(sum(claims), 1)
        key = ("x","y")[claims.index(True)]
        db.enqueue_review(key,"task","demo",action="create",title="demo",reason="unconfirmed_write")
        db.mark_uncertain(key, 1000)
        hit = dict(id="t", projectId="p", markers={key})
        for tasks, groups in [([hit,hit], {"demo"}), ([hit], {"other"})]:
            self.assertEqual(db.reconcile_markers(tasks, groups, "p", 1500), 0)
        self.assertEqual(db.reconcile_markers([hit], {"demo"}, "p", 1500), 1)
        self.assertEqual(db.pending_reviews(), [])
        self.assertEqual(db.is_seen(key)["status"], "synced")

    def test_failed_switch_restores_entrypoints(self):
        launcher, state = self.root / "memory.py", self.root / "current.json"
        launcher.write_bytes(b"old")
        def fail(path, content):
            if path == state:
                raise OSError("simulated locked file")
            replace(path, content)
        with patch("install.replace", side_effect=fail), self.assertRaises(OSError):
            switch([(launcher,b"new"),(state,b"new")])
        self.assertEqual(launcher.read_bytes(), b"old")
        self.assertFalse(state.exists())

    def read(self, cmd, kind, name):
        client = Mock(allowed={"demo@chatroom"}, tools={"wechat_get_voice"}, timeout=2, lock=threading.Lock())
        row = dict(timestamp=1, local_id=2, type=kind, text="demo", file_exists=True,
                   file_name=name, file_path=str(self.root / name))
        client._page.return_value = pack(dict(chat_id="demo@chatroom", messages=[row], has_more=False))
        client._rpc.return_value = pack(dict(ok=True, transcript="周五开会"))
        return resources(client,"demo@chatroom",0,5,cmd,"1-2",str(self.root),0)

    def test_zip_local_only(self):
        with zipfile.ZipFile(self.root / "a.zip","w") as archive:
            archive.writestr("demo.txt","example")
        self.assertEqual(self.read("zip-list","file","a.zip")["total_entries"],1)

    def test_ocr_selected_item(self):
        (self.root / "a.png").write_bytes(b"synthetic")
        with patch("multimedia.offline_ocr_image", return_value={"text":"开会"}) as ocr:
            self.assertEqual(self.read("ocr","image","a.png")["text"],"开会")
            ocr.assert_called_once_with(self.root / "a.png")

    def test_voice_selected_item(self):
        self.assertEqual(self.read("transcribe","voice","voice")["text"],"周五开会")

    def test_performance_sample(self):
        from background import ProcessSample
        sample = ProcessSample()
        values = sample.take()
        self.assertGreaterEqual(values["cpuMs"], 0)
        self.assertGreaterEqual(values["elapsedMs"], 0)
        if sys.platform == "win32":
            self.assertGreater(values["workingSetBytes"], 0)
            self.assertGreaterEqual(values["peakWorkingSetBytes"], values["workingSetBytes"])
            self.assertGreaterEqual(values["totalReadBytes"], 0)

    def test_inconsistent_dida_id_requires_recovery(self):
        from dida_client import match_candidate, sync_candidates
        db = DedupStore(self.root / "db")
        candidate = run("周五提交实验报告")[0]
        now = 1800000000
        key = match_candidate(candidate, [], now=now)["source_key"]
        client = Mock()
        client.create_task.return_value = {"id": "returned"}
        client.load_tasks.return_value = [{"projectId": "p", "id": "other", "markers": {key}}]
        result = sync_candidates(client, [candidate], [], "p", db, dry_run=False, now=now)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(db.is_seen(key)["status"], "in_progress")
        client.create_task.assert_called_once()
        hits = client.load_tasks.return_value
        self.assertEqual(db.reconcile_markers(hits, {"demo"}, "p", now+901), 0)
        self.assertEqual(match_candidate(candidate, hits, db, now=now+901)["reason"], "readback_identity_conflict")
