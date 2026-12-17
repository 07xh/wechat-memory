import sys
import time
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows GUI")
class WindowSmoke(unittest.TestCase):
    def test_terminal(self):
        import tkinter as tk
        from window import Console, HIDDEN
        self.assertNotEqual(HIDDEN, 0)
        root = tk.Tk()
        root.withdraw()
        try:
            app = Console(root)
            from setup_ui import editor
            dialog = editor(app)
            root.update()
            self.assertTrue(dialog.winfo_exists())
            dialog.destroy()
            from reader_ui import open_reader
            import tempfile, json
            from pathlib import Path
            with tempfile.TemporaryDirectory() as tmp:
                app.config = Path(tmp)/"cfg.json"
                app.config.write_text(json.dumps({"groups":{"demo":"demo@chatroom"},
                    "reader":[sys.executable,"-I",str(Path(__file__).with_name("demo_provider.py"))]}))
                reader = open_reader(app)
                root.update()
                self.assertTrue(reader.winfo_exists())
                reader.tk.call(reader.protocol("WM_DELETE_WINDOW"))
            app.start("demo")
            deadline = time.monotonic() + 30
            while app.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(.03)
            self.assertFalse(app.busy)
            self.assertIn("实验报告", app.log.get("1.0", "end"))
            app.clear()
            self.assertFalse(app.log.get("1.0", "end").strip())
        finally:
            root.destroy()
