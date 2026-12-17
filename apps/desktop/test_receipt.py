import unittest
from receipt import receipt


class ReceiptTests(unittest.TestCase):
    def test_mixed_without_identifiers(self):
        report = dict(status="partial", exit_code=2, groups={
            "private": dict(status="cached", candidates=3, review=2, body="private"),
            "group": dict(status="denied")})
        self.assertEqual(receipt(report), dict(op="audit_summary", groups=2, failed=1,
                                               cached=1, candidates=3, review=2))

    def test_failure(self):
        result = receipt(dict(status="failed", exit_code=1, groups=[dict(status="read_error")]))
        self.assertEqual((result["failed"], result["candidates"]), (1, 0))

    def test_reject_invalid(self):
        for number in (True, 30001, 0, -1, "4"):
            with self.assertRaises(ValueError):
                receipt(dict(status="ok", exit_code=0, groups=[
                    dict(status="ok", candidates=number, review=1)]))

    def test_inconsistent(self):
        with self.assertRaises(ValueError):
            receipt(dict(status="ok", exit_code=0, groups=[dict(status="missing")]))
