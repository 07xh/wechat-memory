from concurrent.futures import ThreadPoolExecutor
import unittest

from demo import demo, WINDOW
from local_client import ProviderError
from preview import read_pages


class ClientTests(unittest.TestCase):
    def test_two_consumers(self):
        with demo() as client, ThreadPoolExecutor(2) as pool:
            lookup = pool.submit(client.lookup, *WINDOW, "报告")
            audit = pool.submit(client.reconcile, *WINDOW, [{"id": "a", "title": "周五提交实验报告"}])
            self.assertEqual(lookup.result(), ["周五提交实验报告"])
            self.assertEqual(audit.result()[0]["status"], "review")
        self.assertIsNotNone(client.proc.poll())

    def test_unapproved(self):
        with demo() as client:
            before = client.sequence
            with self.assertRaises(PermissionError):
                client.lookup("other@chatroom", *WINDOW[1:], "报告")
            self.assertEqual(client.sequence, before)

    def test_protocol(self):
        for mode in ("missing", "wrong"):
            client = demo(mode)
            with self.assertRaises(ProviderError), client:
                self.fail()
            self.assertIsNotNone(client.proc.poll())

    def test_timeout_then_restart(self):
        with demo("slow") as client:
            client.timeout = 0.1
            with self.assertRaises(ProviderError):
                client.lookup(*WINDOW, "报告")
            self.assertTrue(client.closed)
        with demo() as client:
            self.assertEqual(client.lookup(*WINDOW, "不存在"), [])

    def test_drift(self):
        with demo("drift") as client:
            with self.assertRaises(ValueError):
                client.reconcile(*WINDOW, [])

    def test_overlap(self):
        def fetch(chat, offset, *_):
            return dict(chat_id=chat, messages=[dict(timestamp=1, local_id=1)],
                        has_more=not offset, next_offset=1, total_matched=2)
        with self.assertRaises(ValueError):
            read_pages(fetch, "a", {"a"}, 0, 2)

class BatchTests(unittest.TestCase):
    def test_partial(self):
        from batch import check_groups
        with demo() as client:
            result = check_groups(client, ["bad", WINDOW[0]], *WINDOW[1:], [])
            self.assertEqual(result["exit_code"], 2)
            self.assertEqual(result["groups"][1]["candidates"], 1)
            self.assertNotIn("报告", str(result))
            self.assertNotIn("chatroom", str(result))

    def test_failed(self):
        from batch import check_groups
        with demo("drift") as client:
            self.assertEqual(check_groups(client, [WINDOW[0]], *WINDOW[1:], [])["exit_code"], 1)

    def test_ok(self):
        from batch import check_groups
        with demo() as client:
            self.assertEqual(check_groups(client, [WINDOW[0]], *WINDOW[1:], [])["exit_code"], 0)
