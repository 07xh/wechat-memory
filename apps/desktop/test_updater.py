from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from install import change
from package_windows import build
import updater as u


class Updates(unittest.TestCase):
    def test_release_channel(self):
        tag = "v1.10.0"
        url = f"https://github.com/{u.REPO}/releases/download/{tag}/{u.ASSET}"
        asset = dict(name=u.ASSET, browser_download_url=url, digest="sha256:"+"a"*64, size=900)
        release = dict(tag_name=tag, draft=False, prerelease=False, assets=[asset])
        with patch.object(u, "fetch", side_effect=lambda *_: json.dumps(release).encode()):
            self.assertEqual(u.latest("v1.9.1"), (tag, url, "a"*64))
            with self.assertRaises(u.UpdateError):
                u.latest(tag)
            release["prerelease"] = True
            with self.assertRaises(u.UpdateError):
                u.latest("")
            release["prerelease"] = False
            asset["browser_download_url"] = "https://example.org/update.zip"
            with self.assertRaises(u.UpdateError):
                u.latest("")
            asset["browser_download_url"] = url
            del asset["digest"]
            with self.assertRaises(u.UpdateError):
                u.latest("")

    def test_bad_paths_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("../evil", "payload/../evil", "C:/evil", "payload\\evil"):
                buf = BytesIO()
                with ZipFile(buf, "w") as z:
                    z.writestr(name.replace(chr(92), "/"), "bad")
                # Preserve raw backslashes even when Windows ZipFile normalizes paths.
                data = buf.getvalue().replace(name.replace(chr(92), "/").encode(), name.encode())
                with self.assertRaisesRegex(u.UpdateError, "路径"):
                    u.stage(data, folder)
            buf = BytesIO()
            with ZipFile(buf, "w") as z:
                z.writestr("README.md", "no manifest")
            with self.assertRaisesRegex(u.UpdateError, "缺少更新清单"):
                u.stage(buf.getvalue(), folder)
            with self.assertRaises(u.UpdateError):
                u.stage(b"broken", folder, "a"*64)
            self.assertEqual(list(folder.iterdir()), [])

    def test_zip_upgrade_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "installed"
            source = base / "bundle"
            with patch.dict("os.environ", GITHUB_REF="refs/tags/v1.0.0"):
                build(source)
            old = change(source, root)
            marker = root / "managed-cloud"
            marker.write_text("preserve")
            with patch.dict("os.environ", GITHUB_REF="refs/tags/v1.1.0"):
                build(base / "update")
            data = Path(shutil.make_archive(str(base / "release"), "zip", base / "update")).read_bytes()
            stage = base / "staging"
            stage.mkdir()
            key = u.stage(data, stage, sha256(data).hexdigest(), "v1.1.0")
            self.assertNotEqual(key, old.parent.name)
            new = change(stage, root)
            self.assertEqual(new.parent.name, key)
            self.assertTrue((new / "updater.py").is_file())
            self.assertEqual(change(stage, root, rollback=True), old)
            self.assertEqual(marker.read_text(), "preserve")
            (base / "update" / "payload" / "demo.py").write_bytes(b"broken")
            corrupt = Path(shutil.make_archive(str(base / "bad"), "zip", base / "update")).read_bytes()
            dest = base / "bad-stage"
            dest.mkdir()
            with self.assertRaises(ValueError):
                u.stage(corrupt, dest)
            self.assertEqual(json.loads((root / "current.json").read_bytes())[0], old.parent.name)
