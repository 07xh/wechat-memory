import unittest
from unittest.mock import Mock
from dida_client import DidaHttpClient


class DidaScheduleTest(unittest.TestCase):
    def test_remind_only_when_scheduled_and_preserve_on_update(self):
        client = DidaHttpClient("test" * 8)
        client.call = Mock()
        client.create_task("p", "title", "note")
        self.assertNotIn("reminders", client.call.call_args.args[1]["task"])
        due = "2027-03-01T10:00:00+08:00"
        client.create_task("p", "title", "note", due_date=due)
        self.assertEqual(client.call.call_args.args[1]["task"]["reminders"], ["TRIGGER:-PT30M"])
        client.update_task_due("p", "t", due)
        client.call.assert_called_with("update_task", {
            "task_id": "t", "task": {"id": "t", "projectId": "p", "dueDate": due}
        })
