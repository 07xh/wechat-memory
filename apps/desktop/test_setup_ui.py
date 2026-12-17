import contextlib
import io
from pathlib import Path
import sys
import unittest
from setup_ui import config_from, diagnose


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.values = dict(reader=sys.executable, groups="课程=demo@chatroom",
                           reader_args="-I\n"+str(Path(__file__).with_name("demo_provider.py")))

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
