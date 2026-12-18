import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4

import cloud_link
import remote_worker
from scheduled import run


class DesktopBridge(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "local.json"
        self.side = self.path.with_suffix(".json.cloud.json")
        self.groups = {"demo": "demo@chatroom"}
        self.config = dict(groups=self.groups, projects=["demo"], syncMode="sync_preview",
                           dedupDb=str(self.path.parent / "dedup.db"),
                           reader=[sys.executable, "-I", str(Path(__file__).with_name("demo_provider.py"))])
        self.path.write_text(json.dumps(self.config))
        self.options = dict(remoteQueries=True, groups=self.groups, tools=["group_stats"], reportSync=True)
        self.now = 1800000400
        env = patch.dict(os.environ, WECHAT_CLOUD_DEVICE_TOKEN="test-only")
        env.start()
        self.addCleanup(env.stop)

    def enable(self):
        self.side.write_text(json.dumps(self.options))

    def test_preview_real_reader_and_fake_dida(self):
        self.enable()
        with patch("dida_client.load_dida_token", return_value="test"), \
                patch("dida_client.DidaHttpClient") as dida, patch("cloud_link._http_json") as http:
            dida.return_value.load_tasks.return_value = []
            http.side_effect = [{"syncRun": {"id": str(uuid4())}}, {"ok": True}]
            report, code = run(self.path, self.now)
            self.assertEqual((report["cloud"], report["status"], code), ("reported", "ok", 0))
            dida.return_value.load_tasks.assert_called_once()
            dida.return_value.create_task.assert_not_called()
            dida.return_value.update_task_due.assert_not_called()
            self.assertEqual(run(self.path, self.now, status=True)[0]["groups"][0]["candidates"], 1)
            self.assertEqual(run(self.path, self.now)[0]["status"], "cached")
            self.assertEqual([c.args[2] for c in http.call_args_list],
                             [{"clientVersion": "desktop-dev"}, {"status": "success"}])
            self.assertEqual(http.call_args.kwargs["method"], "PATCH")

    def test_voice_is_opt_in_and_never_enables_write(self):
        for enabled in (False, True):
            self.config["transcribeVoice"] = enabled
            self.path.write_text(json.dumps(self.config))
            observed = []
            def reader(config, args):
                observed.append((args.voice, args.write))
                return {"groups": [{"status": "ok"}]}, 0
            run(self.path, self.now, reader)
            self.assertEqual(observed, [(enabled, False)])

    def test_stats_do_not_include_names(self):
        with patch("remote_worker.start"), patch("remote_worker.LocalClient"), \
                patch("remote_worker.stats", return_value={"消息总数": 1, "活跃发送人参考": ["demo"]}):
            result = remote_worker.execute_remote_query(self.config, {
                "tool": "group_stats", "params": {"group_alias": "demo"}})
            self.assertEqual(result, {"消息总数": 1})

    def test_disabled_and_offline(self):
        def runner(config, args):
            return {"groups": [{"status": "ok"}]}, 0
        with patch("cloud_link._http_json", side_effect=TimeoutError) as http:
            run(self.path, self.now, runner)
            http.assert_not_called()
            self.enable()
            self.assertEqual(run(self.path, self.now, runner)[0]["status"], "cached")
            http.assert_not_called()
            report, code = run(self.path, self.now + 900, runner)
            self.assertEqual((report["cloud"], code), ("unavailable", 0))

    def test_failure_not_reported_as_success(self):
        self.enable()
        with patch("cloud_link._http_json", side_effect=[{"syncRun": {"id": str(uuid4())}}, {"ok": True}]) as http:
            report, code = run(self.path, self.now, lambda *_: ({"groups": [{"status": "failed"}]}, 1))
            self.assertEqual(code, 1)
            self.assertEqual(http.call_args.args[2], {"status": "failed", "errorCode": "local_failed"})

    def test_device_key_requires_managed_default_profile(self):
        with patch.dict(os.environ, WECHAT_CLOUD_DEVICE_TOKEN=""), \
                patch("dida_client._unprotect_dpapi_b64") as decrypt:
            self.assertEqual(cloud_link.token(self.path), "")
            decrypt.assert_not_called()

    def test_attachment_scope_is_not_enabled(self):
        self.options["tools"].append("list_resources")
        self.enable()
        self.assertIsNone(cloud_link.scope(self.path))

    def test_private_names_and_counts_only_for_authorized_groups(self):
        import group_names
        self.enable()
        with patch("cloud_link.managed",return_value=True), patch("messages.discover",return_value=[
                ("demo@chatroom","测试通知群"),("unrelated@chatroom","未授权")]), \
                patch("connect.LocalClient"), patch("connect.start"), patch("cloud_link._http_json") as http:
            http.return_value = {"ok":True,"count":1}
            self.assertEqual(group_names.publish(self.path),1)
            self.assertEqual(http.call_args.args[2],{"groups":[{"alias":"demo","name":"测试通知群"}]})
            self.assertEqual(group_names.display_names(self.path,self.groups),["测试通知群"])
            self.assertEqual(group_names.display_names(self.path,{"demo":"different@chatroom"}),["demo"])
            http.side_effect=[{"syncRun":{"id":str(uuid4())}},{"ok":True}]
            def runner(*args):
                return {"groups":[{"status":"ok","candidates":2,"review":1,"text":"not sent"}]},0
            run(self.path,self.now,runner)
            self.assertEqual(http.call_args.args[2]["groups"],[
                {"alias":"demo","status":"ok","candidates":2,"review":1}])

    def test_stop_and_revoke(self):
        self.assertIsNone(cloud_link.scope(self.path))
        self.enable()
        ready = threading.Event()
        with patch("cloud_link.poll_once", return_value={"claimed": False}) as poll:
            stop = cloud_link.start_remote(self.path, lambda _: ready.set())
            self.addCleanup(stop.set)
            self.assertTrue(ready.wait(3))
            active = poll.call_args.kwargs["active"]
            self.assertTrue(active())
            self.options["groups"] = {"demo": "other@chatroom"}
            self.enable()
            self.assertFalse(active())
            self.assertIsNone(cloud_link.scope(self.path))
            stop.set()

    def test_no_return_after_revocation(self):
        self.enable()
        query = {"id": "q_" + "1"*32, "tool": "group_stats", "params": {"group_alias": "demo"}}
        with patch("remote_worker._http_json", return_value={"query": query}) as http, \
                patch("remote_worker.execute_remote_query", return_value={"total": 1}):
            result = remote_worker.poll_once(cloud_link.BASE, "test", cloud_link.scope(self.path),
                                             active=iter([True, False]).__next__)
            self.assertEqual(result["status"], "stopped")
            self.assertEqual(http.call_count, 1)

    def test_disallowed_tool_never_starts_reader(self):
        self.enable()
        query = {"id": "q_" + "1"*32, "tool": "recent_messages", "params": {"group_alias": "demo"}}
        with patch("remote_worker._http_json", return_value={"query": query}), patch("remote_worker.start") as start:
            result = remote_worker.poll_once(cloud_link.BASE, "test", cloud_link.scope(self.path))
            self.assertEqual(result["status"], "failed")
            start.assert_not_called()
