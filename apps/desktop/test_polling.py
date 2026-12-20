import sys
import threading
import unittest
from pathlib import Path

from connect import start
from local_client import LocalClient
from remote_worker import poll_delay
from web_console import StudioState


class PollingTests(unittest.TestCase):
    def test_idle_and_burst(self):
        delay = 6
        for status, expected in zip(["completed", "idle", "idle", "idle", "idle", "offline", "idle"],
                                    [0.5, 1, 2, 4, 6, 12, 6]):
            delay = poll_delay(status, delay)
            self.assertEqual(delay, expected)
        self.assertEqual(poll_delay("offline", 90), 90)

    def test_session_reuses_and_stops_worker(self):
        cmd = [sys.executable, "-I", str(Path(__file__).with_name("demo_provider.py"))]
        with LocalClient(start(cmd), set()) as client:
            worker = client._io
            for _ in range(30):
                self.assertIn("tools", client._rpc("tools/list", {}))
                self.assertIs(client._io, worker)
        self.assertFalse(worker.is_alive())

    def test_delta_after_trim_and_clear(self):
        studio = StudioState.__new__(StudioState)
        studio.lock = threading.RLock()
        studio.config = Path("demo")
        studio.groups = []
        studio.state = studio.binding = studio.dida = ""
        studio.more = studio.page = None
        studio.busy = False
        studio.logs = [{"seq": i} for i in range(501, 2001)]
        studio.log_seq = 2000
        self.assertEqual(studio.snapshot(2000)["logs"], [])
        self.assertEqual(studio.snapshot(1999)["logs"], [{"seq": 2000}])
        self.assertEqual(len(studio.snapshot(5)["logs"]), 1500)
        studio.clear_logs()
        studio.write("demo")
        self.assertEqual(studio.snapshot(0)["logs"][0]["seq"], 2001)
