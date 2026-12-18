from pathlib import Path
import tempfile
import unittest
from install import change
from package_windows import build


class Packaging(unittest.TestCase):
    def test_install_update_rollback(self):
        from hashlib import sha256
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "user space"
            source = Path(tmp) / "bundle"
            build(source)
            from dispatch import payload as current
            root.mkdir()
            state = [root/"managed-cloud", root/"poll.json", root.parent/"wechat-memory-local.json",
                     root.parent/"wechat-memory-local.json.cloud.json", root.parent/".wechat-memory"/"keys"/"device-token.dpapi",
                     root.parent/".wechat-memory"/"dedup.sqlite", root.parent/"wechat-memory-local.json.audit.sqlite"]
            for item in state:
                item.parent.mkdir(parents=True, exist_ok=True)
                item.write_bytes(b"synthetic-only")
            old = change(source, root)
            self.assertEqual(current(root), old)
            self.assertTrue((root / "dispatch.py").is_file())
            self.assertTrue((old / "cloud_poll.py").is_file())
            import subprocess, sys
            subprocess.run([sys.executable, str(root / "memory.py"), "demo"], check=True, capture_output=True)
            self.assertTrue((old / "connect.py").is_file())
            self.assertFalse((old / "test_connect.py").exists())
            payload = source / "payload" / "rules.py"
            payload.write_bytes(payload.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                change(source, root)
            manifest = source / "manifest.json"
            data = json.loads(manifest.read_bytes())
            data["rules.py"] = sha256(payload.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(data), encoding="utf8")
            new = change(source, root)
            self.assertNotEqual(old, new)
            self.assertEqual(current(root), new)
            self.assertTrue(all(item.read_bytes() == b"synthetic-only" for item in state))
            self.assertEqual(old, change(source, root, True))
            self.assertEqual(current(root), old)
            self.assertTrue(all(item.read_bytes() == b"synthetic-only" for item in state))

    def test_packaged_gui_and_core_modules_isolated(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            build(bundle)
            payload = bundle / "payload"
            for required in (
                "service_manager.py", "dida_client.py", "dedup_store.py",
                "multimedia.py", "remote_worker.py", "window.py",
            ):
                self.assertTrue((payload / required).is_file(), f"Missing {required} in package")
            self.assertTrue((payload / "upstream.lock").is_file())
            # Run an isolated Python process with ONLY payload/ on sys.path (no apps/desktop!)
            script = (
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "import service_manager, dida_client, dedup_store, multimedia, remote_worker, connect, scheduled, setup_ui, window; "
                "assert service_manager.expected_upstream_revision(); "
                "import tkinter as tk; "
                "root = tk.Tk(); root.withdraw(); app = window.Console(root); root.update(); root.destroy(); "
                "print('PACKAGED_GUI_OK')"
            )
            import os
            if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
                script = script.split("root = tk.Tk()")[0] + "print('PACKAGED_GUI_OK')"
            proc = subprocess.run(
                [sys.executable, "-I", "-c", script, str(payload)],
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("PACKAGED_GUI_OK", proc.stdout)
