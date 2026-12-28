"""Regression for meeting preparation notes creating bogus midnight tasks."""
from datetime import datetime
import unittest

from dida_client import sync_candidates
from rules import CHINA, classify

STAMP = int(datetime(2026, 12, 28, 19, 50, tzinfo=CHINA).timestamp())

class MeetingFollowupTests(unittest.TestCase):
    def candidate(self, text):
        return dict(classify(text, STAMP), chat_id="demo@chatroom", local_id=2, sent=STAMP)

    def test_bring_pen_is_not_an_independent_task(self):
        cand = self.candidate("同学们今天晚上班会记得每人带根笔，有一份表需要大家填写@所有人")
        report = sync_candidates(None, [cand], [], "demo", None, dry_run=True, now=STAMP)
        self.assertEqual(report["items"][0]["decision"], "manual_review")
        self.assertEqual(cand["action"], "correct")
        self.assertEqual(cand["deadline"], {"precision": "unknown"})

    def test_before_meeting_separate_deadline_is_preserved(self):
        cand = self.candidate("今晚班会前请在18:30前在线提交表格")
        self.assertEqual(cand["action"], "create")

    def test_new_meeting_announcement_with_equipment_still_creates(self):
        cand = self.candidate("今晚9点在2201召开班会，请带笔")
        self.assertEqual(cand["action"], "create")
        self.assertEqual(cand["deadline"]["time"], "21:00")

    def test_exam_preparation_text_does_not_hide_meeting(self):
        cand = self.candidate("期末考试临近，今天晚上九点在2201召开诚信应考主题班会")
        self.assertEqual(cand["kind"], "activity")
        self.assertEqual(cand["deadline"]["time"], "21:00")

    def test_materials_reminder_with_explicit_meeting_time_still_needs_review(self):
        cand = self.candidate("今晚9点班会记得带笔，现场需要填表")
        self.assertEqual(cand["action"], "correct")

    def test_new_meeting_without_time_is_not_due_at_midnight(self):
        cand = self.candidate("通知，今晚召开班会，教室在2201")
        report = sync_candidates(None, [cand], [], "demo", None, dry_run=True, now=STAMP)
        self.assertEqual(report["items"][0]["decision"], "manual_review")
