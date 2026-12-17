import json
import threading
import unittest
from messages import discover, timeline


class Messages(unittest.TestCase):
    allowed = {"demo@chatroom"}
    lock = threading.Lock()
    timeout = 10
    tools = {"wechat_list_sessions"}

    def _rpc(self, method, args):
        self.assertTrue(args["arguments"]["groups_only"])
        return self.pack({"sessions":[{"is_group":True,"name":"班群","chat_id":"demo@chatroom",
                                     "last_message":"secret"},{"is_group":False,"chat_id":"private"}]})

    def pack(self, data):
        return {"content":[{"type":"text","text":json.dumps({"data":data})}]}

    def _page(self, chat, offset, start, end, limit):
        self.assertEqual(limit,30)
        return self.pack(dict(chat_id=chat, offset=offset, messages=[dict(timestamp=10,
            type="quote", sender="老师", text="改到周五", quoted={"text":"提交实验报告"},
            file_path="secret")],has_more=True,next_offset=offset+1))

    def test_discovery(self):
        self.assertEqual(discover(self),[("demo@chatroom","班群")])

    def test_page(self):
        page = timeline(self,"demo@chatroom",0,20,30)
        self.assertEqual(page["更早偏移"],31)
        self.assertEqual(page["消息"][0]["引用"],"提交实验报告")
        self.assertNotIn("secret",str(page))

    def test_denied(self):
        with self.assertRaises(PermissionError):
            timeline(self,"other",0,20,0)

class BrowseTests(unittest.TestCase):
    tools = {"wechat_get_messages","wechat_search_messages","wechat_get_context"}
    allowed = {"test@chatroom"}
    lock = threading.Lock()
    timeout = 10

    def _rpc(self, method, params):
        self.last = params
        chat = params["arguments"]["chat"]
        row = dict(local_id=12,timestamp=50,text="合并转发",sender="张老师",
                   forwarded_messages=[{"sender":"老师","text":"周五交作业"}],chat_id=chat)
        data = dict(chat_id=chat, matches=[row],messages=[row],anchor_local_id=12)
        return {"content":[{"type":"text","text":json.dumps({"data":data})}]}

    def test_native_tools(self):
        from messages import browse
        args = (self,"test@chatroom",1,99)
        rows,_ = browse(*args,query="作业")
        self.assertEqual(self.last["name"],"wechat_search_messages")
        self.assertIn("周五交作业",rows[0][-1])
        browse(*args,anchor=(12,50))
        self.assertEqual(self.last["name"],"wechat_get_context")
        with self.assertRaises(ValueError):
            browse(*args,anchor=(12,51))
        browse(*args,kind="voice",voice=True)
        self.assertTrue(self.last["arguments"]["transcribe_voice"])
        with self.assertRaises(PermissionError):
            browse(self,"other@chatroom",1,99)
