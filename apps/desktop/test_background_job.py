"""Offline checks for the standalone scheduled poller."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import cloud_link
import cloud_poll
import dispatch
import package_windows


class BackgroundJob(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.root / "profile.json"

    def loop(self, outcomes, enabled=True):
        folder = Path(cloud_poll.__file__).resolve().parent
        with patch("cloud_poll.payload", side_effect=[folder]*len(outcomes)+[self.root]), \
                patch("cloud_link.scope", return_value={"groups": {}} if enabled else None), \
                patch("cloud_link.token", return_value="synthetic"), \
                patch("cloud_link.poll_once", side_effect=outcomes) as poll, \
                patch("cloud_poll.time.sleep") as wait:
            cloud_poll.run(self.root, self.cfg)
            return poll.call_count, [call.args[0] for call in wait.call_args_list]

    def test_offline_resume_without_gui(self):
        calls, delays = self.loop([TimeoutError()] * 4 + [{}])
        self.assertEqual(calls, 5)
        self.assertEqual(delays, [12, 24, 30, 30, 6])
        self.assertEqual(json.loads((self.root/"poll.json").read_text())["status"], "idle")

    def test_disabled_never_polls(self):
        self.assertEqual(self.loop([{}], False)[0], 0)

    def test_busy_status_file_is_nonfatal(self):
        with patch.object(Path, "replace", side_effect=PermissionError()):
            self.assertEqual(self.loop([{}, {}])[0], 2)

    def test_denied_is_distinct(self):
        self.loop([HTTPError("test", 401, "denied", {}, None)])
        self.assertEqual(json.loads((self.root/"poll.json").read_text())["status"], "unauthorized")

    def test_dispatch_does_not_launch_gui_or_second_process(self):
        with patch.object(dispatch, "payload", return_value=Path(dispatch.__file__).resolve().parent), \
                patch.object(cloud_poll, "run") as runner, patch("subprocess.run") as child, \
                patch.object(sys, "path", list(sys.path)):
            self.assertEqual(dispatch.main(self.root, "poll", self.cfg), 4)
            runner.assert_called_once_with(self.root, self.cfg)
            child.assert_not_called()

    def test_legacy_finish_once(self):
        report = cloud_link.SyncReport(self.cfg)
        report.url, report.key = "test", "synthetic"
        report.groups = [{"alias": "demo"}]
        with patch("cloud_link._http_json", side_effect=[HTTPError("test", 400, "bad", {}, None), {"ok":True}]) as send:
            report.finish("ok")
            self.assertEqual(send.call_args.args[2], {"status":"success"})
            self.assertEqual(report.state, "reported")

    def test_package_and_triggers(self):
        dest = self.root / "bundle"
        package_windows.build(dest)
        self.assertIn("repair", (dest/"Repair-Background.cmd").read_text())
        script = (dest/"payload"/"cloud_job.ps1").read_text()
        for option in ["-AtLogOn", "-StartWhenAvailable", "IgnoreNew", "-RestartCount", "-AllowStartIfOnBatteries"]:
            self.assertIn(option, script)

    @unittest.skipUnless(sys.platform=="win32", "Windows task parser")
    def test_windows_task_script_parses(self):
        import subprocess
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                        "$null=[scriptblock]::Create((Get-Content -Raw ./cloud_job.ps1)); if (!$?) {exit 1}"],
                       cwd=Path(__file__).parent, check=True)
