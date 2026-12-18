import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from setup_ui import config_from, diagnose


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.values = dict(reader=sys.executable, groups="课程=demo@chatroom",
                           reader_args="-I\n"+str(Path(__file__).with_name("demo_provider.py")))

    @patch.dict("os.environ", {"DIDA365_MCP_TOKEN": ""})
    def test_read_only(self):
        data = config_from(self.values)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(diagnose(data),0)
        self.assertIn("未配置",out.getvalue())
        self.assertNotIn("demo@chatroom",out.getvalue())

    def test_independent(self):
        data = config_from(dict(self.values, ticktick=sys.executable, projects="p",
            ticktick_args="-I\n"+str(Path(__file__).with_name("test_connect.py"))+"\nfixture"))
        data["reader"].append("missing")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(diagnose(data),1)
        self.assertIn("滴答：握手成功",out.getvalue())

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            config_from(dict(self.values,groups="a=a@chatroom\nb=a@chatroom"))

    @patch("dida_client.load_dida_token", return_value="synthetic-token")
    @patch("dida_client.DidaHttpClient")
    def test_http_readiness(self, client, load):
        cfg = dict(config_from(self.values), useExistingDidaDpapi=True, projects=["demo"])
        client.return_value.initialize.return_value = {"filter_tasks", "list_completed_tasks_by_date"}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(diagnose(cfg), 0)
            self.assertIn("只读对账工具齐全", out.getvalue())
            load.assert_called_once_with(cfg)
            client.return_value.initialize.return_value = {"filter_tasks"}
            self.assertEqual(diagnose(cfg), 1)
            load.return_value = ""
            self.assertEqual(diagnose(cfg), 1)
            load.side_effect = RuntimeError("synthetic-token")
            self.assertEqual(diagnose(cfg), 1)
        self.assertNotIn("synthetic-token", out.getvalue())
        client.return_value.load_tasks.assert_not_called()
        client.return_value.call.assert_not_called()
