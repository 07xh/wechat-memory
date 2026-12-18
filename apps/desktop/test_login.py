import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from binding import open_console
import cloud_link


class Login(unittest.TestCase):
    def test_unmanaged_uses_manual_login(self):
        with patch("webbrowser.open", return_value=True) as launch:
            open_console(Path("other.json"))
            launch.assert_called_once_with(cloud_link.BASE + "/ui")

    def test_handoff_does_not_pass_persistent_keys_to_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            key = home / ".wechat-memory/keys/admin-token.dpapi"
            key.parent.mkdir(parents=True)
            key.write_bytes(b"synthetic")
            with (
                patch("pathlib.Path.home", return_value=home),
                patch("cloud_link.managed", return_value=True),
                patch("cloud_link.token", return_value="device-test"),
                patch("dida_client._unprotect_dpapi_b64", return_value="admin-test"),
                patch("urllib.request.build_opener") as client,
                patch("webbrowser.open", return_value=True) as launch,
            ):
                ticket = "x" * 43
                client.return_value.open.return_value = io.BytesIO(
                    ('{"ticket":"' + ticket + '"}').encode()
                )
                self.assertTrue(open_console(home / "test.json"))
                launch.assert_called_once_with(cloud_link.BASE + "/ui#ticket=" + ticket)
                client.return_value.open.return_value = io.BytesIO(b'{"ticket":"bad"}')
                with self.assertRaises(ValueError):
                    open_console(home / "test.json")
                self.assertEqual(launch.call_count, 1)
