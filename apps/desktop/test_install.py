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
            old = change(source, root)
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
            self.assertNotEqual(old, change(source, root))
            self.assertEqual(old, change(source, root, True))
