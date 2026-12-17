import json
import threading
import unittest
from group_queries import members, stats, search_groups


class GroupTests(unittest.TestCase):
    allowed = {"one@chatroom","two@chatroom"}
    tools = {"wechat_search_messages","wechat_get_group_members","wechat_get_stats"}
    lock = threading.Lock()
    timeout = 2

    def _rpc(self, method, params):
        chat = params["arguments"]["chat"]
        data = {"chat_id":chat, "matches":[dict(chat_id=chat, timestamp=2 if chat=="two@chatroom" else 1,
                text="通知",local_id=12)], **self.data}
        return {"content":[{"type":"text","text":json.dumps({"data":data})}]}

    def test_members(self):
        self.data = dict(members=[dict(display_name="同学",username="secret")]*51,member_count=51)
        page = members(self,"one@chatroom","同学")
        self.assertEqual(page["下一页"],50)
        self.assertNotIn("secret",str(page))
        self.assertEqual(len(members(self,"one@chatroom","",50)["成员"]),1)
        self.data = dict(members=[])
        self.assertIn("状态",members(self,"one@chatroom"))

    def test_summary(self):
        self.data = dict(total_messages=3,type_breakdown={"text":3},top_senders=[])
        self.assertEqual(stats(self,"one@chatroom",0,3)["消息总数"],3)
        self.data["total_messages"] = 4
        with self.assertRaises(ValueError):
            stats(self,"one@chatroom",0,3)

    def test_wrong_chat(self):
        self.data = dict(chat_id="other@chatroom")
        with self.assertRaises(PermissionError):
            members(self,"one@chatroom")

    def test_search(self):
        self.data = {}
        groups = {"a":"one@chatroom","b":"two@chatroom","c":"unknown@chatroom"}
        report, code = search_groups(self,groups,0,3,"通知")
        self.assertEqual(code,2)
        self.assertEqual(report["失败群"],["c"])
        self.assertEqual([r["群"] for r in report["结果"]],["b","a"])
