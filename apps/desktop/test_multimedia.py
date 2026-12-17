"""Unit tests for multimedia helpers (ZIP preview, image/voice delegation, OCR fallback)."""
from pathlib import Path
import tempfile
import unittest
import zipfile

from multimedia import safe_zip_preview, offline_ocr_available


class MultimediaTests(unittest.TestCase):
    def test_safe_zip_preview_blocks_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            zp = Path(tmp) / "sample.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("report/summary.txt", "hello")
                zf.writestr("../evil.txt", "blocked")
            res = safe_zip_preview(zp)
            self.assertEqual(res["total_entries"], 2)
            names = [e["name"] for e in res["entries"]]
            self.assertIn("report/summary.txt", names)
            self.assertNotIn("../evil.txt", names)

    def test_ocr_probe_returns_none_or_known_engine(self):
        self.assertIn(offline_ocr_available(), (None, "rapidocr", "tesseract"))


if __name__ == "__main__":
    unittest.main()
