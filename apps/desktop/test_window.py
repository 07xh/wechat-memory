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
